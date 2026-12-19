"""Güvenli HTTP yanıt başlıklarını ve hız sınırlamayı (rate limiting) uygulayan middleware'ler."""

from __future__ import annotations

from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from threading import Lock
import time

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.security import InvalidTokenError, TokenExpiredError, decode_token

CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """XSS, MIME sniffing ve clickjacking saldırılarına karşı güvenlik başlıkları ekler."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "geolocation=(), microphone=(), camera=()",
        )
        # Swagger UI (/docs, /redoc) haricinde sıkı CSP uygula
        if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
            response.headers.setdefault("Content-Security-Policy", CSP_POLICY)
        return response


@dataclass(frozen=True)
class RateLimitRule:
    """Belirli bir uç nokta grubu için kayan pencere hız sınırı kuralı."""

    name: str
    max_requests: int
    window_seconds: int


class EndpointRateLimiter:
    """IP + kullanıcı bazlı kayan pencereli hız sınırlayıcı."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._buckets: dict[str, deque[float]] = {}
        self._overrides: dict[str, tuple[int, int]] = {}

    def set_override(self, rule_name: str, *, max_requests: int, window_seconds: int) -> None:
        """Testlerde hız sınırı eşiklerini geçici olarak özelleştirmek için kullanılır."""
        with self._lock:
            self._overrides[rule_name] = (max_requests, window_seconds)

    def reset(self) -> None:
        """Tüm sayaçları ve geçici test eşiklerini temizler."""
        with self._lock:
            self._buckets.clear()
            self._overrides.clear()

    def check_and_consume(self, rule: RateLimitRule, key: str) -> int:
        """İsteği kaydeder; limit aşıldıysa Retry-After (saniye), aşılmadıysa 0 döndürür."""
        now = time.monotonic()
        with self._lock:
            max_req, window_sec = self._overrides.get(
                rule.name, (rule.max_requests, rule.window_seconds)
            )
            bucket_key = f"{rule.name}:{key}"
            bucket = self._buckets.setdefault(bucket_key, deque())
            cutoff = now - window_sec
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_req:
                retry_after = int(window_sec - (now - bucket[0])) + 1
                return max(retry_after, 1)
            bucket.append(now)
            return 0


endpoint_rate_limiter = EndpointRateLimiter()

_RULE_LOGIN = RateLimitRule("auth_login", max_requests=20, window_seconds=60)
_RULE_REGISTER = RateLimitRule("auth_register", max_requests=10, window_seconds=60)
_RULE_QUESTION = RateLimitRule("product_question", max_requests=15, window_seconds=60)
_RULE_REPORT = RateLimitRule("content_report", max_requests=10, window_seconds=60)
_RULE_SEARCH = RateLimitRule("search_discover", max_requests=60, window_seconds=60)


def _match_rate_limit_rule(method: str, path: str) -> RateLimitRule | None:
    if method == "POST":
        if path == "/api/v1/auth/login":
            return _RULE_LOGIN
        if path == "/api/v1/auth/register":
            return _RULE_REGISTER
        if path == "/api/v1/reports":
            return _RULE_REPORT
        if path.startswith("/api/v1/products/") and path.endswith("/questions"):
            return _RULE_QUESTION
    elif method == "GET":
        if path.startswith(("/api/v1/search", "/api/v1/discover")):
            return _RULE_SEARCH
    return None


def _build_rate_limit_key(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        ip = forwarded_for.split(",")[0].strip()
    else:
        ip = request.client.host if request.client else "unknown"

    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            try:
                payload = decode_token(token, expected_type="access")
                return f"ip:{ip}|user:{payload.user_id}"
            except (TokenExpiredError, InvalidTokenError):
                pass
    return f"ip:{ip}"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Giriş, kayıt, soru, şikâyet ve arama uç noktalarında IP + kullanıcı bazlı hız sınırı uygular."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        rule = _match_rate_limit_rule(request.method.upper(), request.url.path)
        if rule is not None:
            key = _build_rate_limit_key(request)
            retry_after = endpoint_rate_limiter.check_and_consume(rule, key)
            if retry_after > 0:
                return JSONResponse(
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                    content={
                        "success": False,
                        "error_code": "RATE_LIMIT_EXCEEDED",
                        "message": (
                            f"Çok fazla istek gönderdiniz. "
                            f"Lütfen {retry_after} saniye sonra tekrar deneyin."
                        ),
                        "details": [],
                    },
                )
        return await call_next(request)
