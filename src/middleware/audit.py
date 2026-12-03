import logging
from datetime import datetime, timezone
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
import json
from starlette.responses import Response
from typing import Any

from src.db.mongo import client, settings
from src.core.security import decode_auth_token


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

def get_curr_user_data (request) -> object:
    auth_header = request.headers.get("Authorization")
    if auth_header is None:
        return None
    
    token = None
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        return decode_auth_token(token)
    return None


async def get_response_error_detail( response: Response) -> tuple[Response, Any]:
    
    error_detail = None
    if response.status_code >= 400:

        # recreate response
        raw_body = b""
        async for chunk in response.body_iterator:
            raw_body += chunk if isinstance(chunk, bytes) else chunk.encode("utf-8")

        response = Response(content=raw_body, status_code=response.status_code,
                            headers=dict(response.headers), media_type=response.media_type)

        # extract error details
        if raw_body:
            try:
                payload = json.loads(raw_body.decode("utf-8"))
                if isinstance(payload, dict):
                    error_detail = payload.get("detail")
            except Exception:
                error_detail = raw_body.decode("utf-8", errors="replace")

    return response, error_detail


class ActionsLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        collection_name = detect_collection_name(path)

        if collection_name is None:
            logger.debug("Skip the path: %s", path)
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
        copy_request = request
        response = await call_next(request)

        response, error_detail = await get_response_error_detail(response)

        # extract additional data 
        token_payload = get_curr_user_data(copy_request)
        user_name = token_payload["username"] if token_payload is not None else "Unregistered"
        user_level = token_payload["lvl"] if token_payload is not None else "Unregistered"
        
        try:
            db = client[settings.MONGO_DB_NAME]
            db[collection_name].insert_one({
                    "method": request.method,
                    "path": path,
                    "query_params": dict(request.query_params),
                    "input": safe_body,
                    "err_details": error_detail,
                    "status_code": response.status_code,
                    "executed_at": datetime.now(timezone.utc),
                    "user_name" : user_name,
                    "user_level": user_level
                })
        except Exception:
            pass

        return response