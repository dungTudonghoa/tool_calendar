"""Protect the loopback application from cross-site browser actions.

Not a replacement for authentication on network-exposed services.
"""
from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
TRUSTED_ORIGINS = frozenset({
    "http://localhost:5173", "http://127.0.0.1:5173",
    "http://localhost:8000", "http://127.0.0.1:8000",
})
CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'", "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:", "font-src 'self'",
    "connect-src 'self'", "object-src 'none'",
    "base-uri 'none'", "frame-ancestors 'none'",
    "form-action 'self'",
])


def block_mutation(request: Request) -> JSONResponse | None:
    """A custom header forces a CORS preflight on cross-origin browser writes."""
    if not request.url.path.startswith("/api/") or request.method not in UNSAFE_METHODS:
        return None
    origin = request.headers.get("origin")
    if ((origin is not None and origin not in TRUSTED_ORIGINS)
            or request.headers.get("sec-fetch-site") == "cross-site"):
        return JSONResponse({"detail": "Nguồn yêu cầu không được phép."}, status_code=403)
    if request.headers.get("x-tool-calendar-request") != "1":
        return JSONResponse({"detail": "Thiếu header xác nhận từ giao diện."}, status_code=403)
    if (request.method != "DELETE" or request.headers.get("content-type")) and (
            request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json"):
        return JSONResponse({"detail": "Yêu cầu phải là JSON."}, status_code=415)
    return None


async def security_headers(request: Request, call_next):
    response = block_mutation(request)
    if response is None:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response
