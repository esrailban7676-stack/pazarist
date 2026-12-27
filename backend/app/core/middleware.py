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
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.client_ip import client_ip
from app.core.config import get_settings
from app.core.security import InvalidTokenError, TokenExpiredError, decode_token

CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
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
        if get_settings().serve_frontend:
            # Nginx'li kurulumda bu başlığı Nginx ekler
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-site")
        # Sipariş, adres gibi kişisel yanıtlar tarayıcı ve vekil önbelleğinde kalmasın
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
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


LONGEST_WINDOW_SECONDS = 60
PRUNE_AT_BUCKETS = 5_000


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

    def _prune_locked(self, now: float) -> None:
        """Süresi geçmiş sayaçları atar; yoksa her yeni adres belleği biraz daha doldurur."""
        cutoff = now - LONGEST_WINDOW_SECONDS
        for key in [k for k, bucket in self._buckets.items() if not bucket or bucket[-1] <= cutoff]:
            del self._buckets[key]

    def check_and_consume(self, rule: RateLimitRule, key: str) -> int:
        """İsteği kaydeder; limit aşıldıysa Retry-After (saniye), aşılmadıysa 0 döndürür."""
        now = time.monotonic()
        with self._lock:
            max_req, window_sec = self._overrides.get(
                rule.name, (rule.max_requests, rule.window_seconds)
            )
            if len(self._buckets) >= PRUNE_AT_BUCKETS:
                self._prune_locked(now)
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
_RULE_PASSWORD = RateLimitRule("auth_password", max_requests=20, window_seconds=60)
_RULE_REFRESH = RateLimitRule("auth_refresh", max_requests=120, window_seconds=60)
_RULE_QUESTION = RateLimitRule("product_question", max_requests=15, window_seconds=60)
_RULE_REPORT = RateLimitRule("content_report", max_requests=10, window_seconds=60)
_RULE_SEARCH = RateLimitRule("search_discover", max_requests=60, window_seconds=60)


# Parola denenebilen bütün uçlar: açık kalmış bir oturumdan parola tahmini de sınırlanır
_PASSWORD_PATHS = frozenset(
    {
        "/api/v1/auth/password",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
        "/api/v1/privacy/me/delete-account",
    }
)


def _match_rate_limit_rule(method: str, path: str) -> RateLimitRule | None:
    if path in _PASSWORD_PATHS and method != "GET":
        return _RULE_PASSWORD
    if method == "POST":
        if path == "/api/v1/auth/refresh":
            return _RULE_REFRESH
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
    ip = client_ip(request)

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
                            f"Çok fazla istek gönderdin. "
                            f"Lütfen {retry_after} saniye sonra tekrar dene."
                        ),
                        "details": [],
                    },
                )
        return await call_next(request)


class BodySizeLimitMiddleware:
    """Gövdesi sınırı aşan isteği okumadan (ya da okurken) 413 ile keser; bellek ve disk şişirilemez."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        is_upload = headers.get(b"content-type", b"").startswith(b"multipart/form-data")
        limit = (get_settings().max_upload_size_mb + 1) * 1024 * 1024 if is_upload else MAX_JSON_BODY_BYTES
        declared = headers.get(b"content-length", b"")
        if declared.isdigit() and int(declared) > limit:
            await _too_large(scope, receive, send)
            return

        received = 0
        started = False

        async def counted_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _BodyTooLarge
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, counted_receive, tracked_send)
        except _BodyTooLarge:
            if not started:
                await _too_large(scope, receive, send)


MAX_JSON_BODY_BYTES = 256 * 1024


class _BodyTooLarge(Exception):
    """Boyunu bildirmeden (chunked) gönderilen gövde sınırı aştı."""


async def _too_large(scope: Scope, receive: Receive, send: Send) -> None:
    response = JSONResponse(
        status_code=413,
        content={
            "success": False,
            "error_code": "PAYLOAD_TOO_LARGE",
            "message": "Gönderdiğin dosya ya da metin çok büyük.",
            "details": [],
        },
    )
    await response(scope, receive, send)
