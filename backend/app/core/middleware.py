import time
import uuid
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import settings
from app.core.logging import request_id_ctx


class SlidingWindowRateLimiter:
    """In-memory bounded sliding-window rate limiter keyed by client identifier and bucket."""

    def __init__(self, max_keys: int = 10000) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._max_keys = max_keys

    def check(self, key: str, bucket: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        composite = (bucket, key)
        q = self._hits[composite]
        while q and q[0] <= cutoff:
            q.popleft()

        if len(q) >= limit:
            retry_after = max(1, int(window_seconds - (now - q[0])) + 1)
            return False, retry_after

        q.append(now)

        # Prevent unbounded memory growth from ephemeral client IPs
        if len(self._hits) > self._max_keys:
            oldest_key = next(iter(self._hits))
            if oldest_key != composite:
                self._hits.pop(oldest_key, None)

        return True, 0


rate_limiter = SlidingWindowRateLimiter()


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


class RequestContextAndSecurityMiddleware(BaseHTTPMiddleware):
    """Attaches request IDs, enforces security headers, and rate-limits sensitive routes."""

    async def dispatch(self, request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())[:12]
        token = request_id_ctx.set(req_id)

        try:
            # Skip rate limiting in unit test client unless explicitly tested
            client_ip = get_client_ip(request)
            path = request.url.path

            if path.startswith(f"{settings.API_V1_STR}/auth/") and request.method == "POST":
                allowed, retry_after = rate_limiter.check(
                    client_ip, "auth", settings.RATE_LIMIT_AUTH_PER_MINUTE, 60
                )
                if not allowed:
                    return JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        content={"detail": "Too many authentication requests. Please retry later."},
                        headers={"Retry-After": str(retry_after), "X-Request-ID": req_id},
                    )
            elif path.startswith(settings.API_V1_STR):
                allowed, retry_after = rate_limiter.check(
                    client_ip, "api", settings.RATE_LIMIT_API_PER_MINUTE, 60
                )
                if not allowed:
                    return JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        content={"detail": "API rate limit exceeded. Please slow down."},
                        headers={"Retry-After": str(retry_after), "X-Request-ID": req_id},
                    )

            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Cache-Control"] = "no-store" if path.startswith(settings.API_V1_STR) else "public, max-age=60"
            return response
        finally:
            request_id_ctx.reset(token)


async def enforce_manual_check_rate_limit(request: Request) -> None:
    """Stricter per-IP rate limit on manual endpoint check triggers."""
    client_ip = get_client_ip(request)
    allowed, retry_after = rate_limiter.check(client_ip, "manual_check", 30, 60)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Manual check rate limit exceeded.",
            headers={"Retry-After": str(retry_after)},
        )
