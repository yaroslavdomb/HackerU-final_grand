import time
from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from src.core.config import settings


class ErrorRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.errors_per_ip: dict[str, list[float]] = {}
        self.blocked_until: dict[str, float] = {}

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def dispatch(self, request: Request, call_next):
        now = time.monotonic()
        ip = self._get_client_ip(request)

        # check if the IP still is blocked
        blocked_exp = self.blocked_until.get(ip)
        if blocked_exp is not None:
            if now < blocked_exp:
                retry_after = int(blocked_exp - now)
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "You are still blocked, try again later."},
                    headers={"Retry-After": str(retry_after)},
                )
            del self.blocked_until[ip]

        # real call
        response = await call_next(request)

        # call post process
        if response.status_code >= status.HTTP_400_BAD_REQUEST:
            window_start = now - settings.ACCESS_BLOCK_DURATION_SECONDS
            ip_actual_errors = [error_time for error_time in self.errors_per_ip.get(ip, []) if error_time >= window_start]
            ip_actual_errors.append(now)
            
            if len(ip_actual_errors) >= settings.ACCESS_FAILED_ATTEMPTS_LIMIT:
                self.blocked_until[ip] = now + settings.ACCESS_BLOCK_DURATION_SECONDS
                self.errors_per_ip.pop(ip, None)
            else:
                self.errors_per_ip[ip] = ip_actual_errors

        return response