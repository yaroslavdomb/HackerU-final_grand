import json
import logging
from datetime import UTC, datetime
from typing import Any

from bson.errors import BSONError
from fastapi import Request
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from src.db.mongo import mongo_manager

logger = logging.getLogger(__name__)

SKIPPED_PATHES = ("/docs", "/openapi.json", "/static")
SENSITIVE_INFO = ("/login", "/register")


def detect_collection_name(path: str) -> str | None:
    if any(curr_path in path for curr_path in SKIPPED_PATHES):
        return None
    if path.startswith("/api/v1/admin"):
        return "admin_actions_logs"
    return "user_actions_logs"

def has_sensitive_info (path: str) -> bool:
    return any(curr_path in path for curr_path in SENSITIVE_INFO)

def mask_sensitive_info(body: object) -> object:
    if not isinstance(body, dict):
        return body

    cleaned_data = dict(body)
    if "password" in cleaned_data:
        cleaned_data["password"] = "*****"
    return cleaned_data

async def get_response_error_detail( response: Response) -> tuple[Response, Any]:
    
    error_detail = None
    if response.status_code >= 400:

        # recreate response
        raw_body = b""

        # mypy see it as Response, but actually it's StreamingResponse that has body_iterator
        async for chunk in response.body_iterator:  # type: ignore[attr-defined]
            raw_body += chunk if isinstance(chunk, bytes) else chunk.encode("utf-8")

        response = Response(content=raw_body, status_code=response.status_code,
                            headers=dict(response.headers), media_type=response.media_type)

        # extract error details
        if raw_body:
            try:
                payload = json.loads(raw_body.decode("utf-8"))
                if isinstance(payload, dict):
                    error_detail = payload.get("detail")
            except (ValueError, RecursionError):
                error_detail = raw_body.decode("utf-8", errors="replace")

    return response, error_detail


class ActionsLogMiddleware(BaseHTTPMiddleware):
    """Writes every API request into the MongoDB audit log.

    Requests to /docs, /openapi.json and /static are skipped. 
    Requests with prefix /api/v1/admin go to the `admin_actions_logs` collection, all others - to `user_actions_logs`.

    Each record keeps the method, path, query parameters, JSON body of
    POST/PUT/PATCH requests (password masked for login and registration),
    status code, error detail of responses with status >= 400, UTC time,
    and the user name and level from the token payload that get_current_user stores in request.state ("Unregistered" when there is no valid token).
    Login and registration records also keep clients_metadata: client IP, User-Agent, OS and browser.

    The record is written in a thread pool so the event loop is not blocked;
    a failed write is logged and never changes the response.
    """
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        collection_name = detect_collection_name(path)

        if collection_name is None:
            logger.debug(f"Skip the path: {path}")
            return await call_next(request)

        body = None
        if request.method in {"POST", "PUT", "PATCH"} and \
          request.headers.get("content-type", "").startswith("application/json"):
            try:
                body = await request.json()
            except ValueError:
                body = None

        # wrapper over real call         
        safe_body = mask_sensitive_info(body) if has_sensitive_info(path) else body
        response = await call_next(request)

        response, error_detail = await get_response_error_detail(response)

        # set by get_current_user only when the token is valid
        token_payload = getattr(request.state, "token_payload", None)
        user_name = token_payload["username"] if token_payload is not None else "Unregistered"
        user_level = token_payload["lvl"] if token_payload is not None else "Unregistered"

        # set by extract_and_store_client_metadata on login and registration only
        client_meta = getattr(request.state, "client_meta", None)

        try:
            db = mongo_manager.get_database()
            await run_in_threadpool(db[collection_name].insert_one, {
                    "method": request.method,
                    "path": path,
                    "query_params": dict(request.query_params),
                    "input": safe_body,
                    "err_details": error_detail,
                    "status_code": response.status_code,
                    "executed_at": datetime.now(UTC),
                    "user_name" : user_name,
                    "user_level": user_level,
                    "clients_metadata": client_meta
                })
        except (PyMongoError, BSONError, OverflowError) as exc:
            logger.error(f"Failed to write audit log: {request.method} | {path} | {exc}")

        return response