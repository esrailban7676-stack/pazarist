"""Pazarist kimlik doğrulama güvenliği: Argon2id parola özetleme, PyJWT ve brute-force koruması."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from threading import Lock
import time
from typing import Any, Literal
from uuid import uuid4

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
import jwt
from jwt import ExpiredSignatureError, InvalidTokenError as PyJWTInvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import RevokedToken

TokenType = Literal["access", "refresh"]

# Argon2id varsayılan güvenli parametreleri (OWASP uyumlu)
_PASSWORD_HASHER = PasswordHasher(type=Type.ID)

REFRESH_COOKIE_NAME = "pazarist_refresh_token"


class TokenError(Exception):
    """JWT doğrulama hataları için temel istisna."""


class TokenExpiredError(TokenError):
    """Süresi dolmuş JWT hatası."""


class InvalidTokenError(TokenError):
    """İmzası, biçimi veya türü geçersiz JWT hatası."""


@dataclass(frozen=True)
class TokenPayload:
    """Doğrulanmış JWT içeriği."""

    user_id: int
    role: str
    token_type: TokenType
    jti: str
    token_version: int
    issued_at: datetime
    expires_at: datetime


# Parola listelerinde en başta denenenler; harf ve rakam içerseler de korumazlar
_COMMON_PASSWORDS = frozenset(
    """
    12345678a a12345678 a1234567 1234567a abc12345 abc123456 abcd1234 abcd12345 abcdef123 aa123456
    asd12345 asdf1234 asd123456 asdfgh123 1q2w3e4r 1q2w3e4r5t q1w2e3r4 qwe12345 qwer1234 qwerty12
    qwerty123 qwerty1234 qwerty12345 1qaz2wsx zaq12wsx password1 password12 password123 passw0rd
    p4ssw0rd parola12 parola123 parola1234 sifre123 sifre1234 sifre12345 şifre123 şifre1234 admin123
    admin1234 admin12345 yonetici1 yonetici123 yönetici123 iloveyou1 welcome1 welcome123 letmein1
    letmein123 turkiye1 turkiye123 türkiye1 türkiye123 istanbul34 ankara06 izmir35 galatasaray1
    galatasaray1905 fenerbahce1 fenerbahce1907 besiktas1 besiktas1903 trabzonspor61 atatürk1881
    ataturk1881 ataturk1923 123456789a a123456789 1a2b3c4d test1234 test12345 deneme123 deneme1234
    """.split()
)


def validate_password_strength(password: str) -> str:
    """Parola karmaşıklık kuralını uygular: en az 8 karakter, en az 1 harf ve 1 rakam."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("Parola en az 8 karakter uzunluğunda olmalıdır.")
    if len(password) > 128:
        raise ValueError("Parola en fazla 128 karakter uzunluğunda olabilir.")

    has_letter = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_letter and has_digit):
        raise ValueError("Parola en az bir harf ve bir rakam içermelidir.")
    if password.casefold() in _COMMON_PASSWORDS or len(set(password)) < 4:
        raise ValueError("Bu parola çok bilinen parolalardan. Tahmin edilmesi daha zor bir parola seç.")
    return password


def hash_password(password: str) -> str:
    """Parolayı karmaşıklık kontrolünden geçirip Argon2id ile özetler."""
    validate_password_strength(password)
    return _PASSWORD_HASHER.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Düz parolayı Argon2id özetiyle sabit zamanlı biçimde doğrular."""
    if not plain_password or not password_hash:
        return False
    try:
        return bool(_PASSWORD_HASHER.verify(password_hash, plain_password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """Argon2 parametreleri güncellendiyse parolanın yeniden özetlenmesi gerekip gerekmediğini döner."""
    try:
        return _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return False


@lru_cache(maxsize=1)
def get_dummy_password_hash() -> str:
    """Kullanıcı bulunamadığında zamanlama saldırılarını önlemek için sahte Argon2id özeti üretir."""
    return _PASSWORD_HASHER.hash("PazaristDummyTimeConst2026")


def _build_token(
    *,
    user_id: int,
    role: str,
    token_type: TokenType,
    token_version: int,
    expires_delta: timedelta,
) -> tuple[str, str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + expires_delta
    jti = uuid4().hex

    claims: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": token_type,
        "jti": jti,
        "tv": token_version,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    encoded = jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return encoded, jti, expires_at


def create_access_token(
    *,
    user_id: int,
    role: str,
    token_version: int = 1,
    expires_delta: timedelta | None = None,
) -> tuple[str, str, datetime]:
    """Kısa ömürlü JWT Access Token (varsayılan .env: 15-30 dk) üretir."""
    settings = get_settings()
    delta = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    return _build_token(
        user_id=user_id,
        role=role,
        token_type="access",
        token_version=token_version,
        expires_delta=delta,
    )


def create_refresh_token(
    *,
    user_id: int,
    role: str,
    token_version: int = 1,
    expires_delta: timedelta | None = None,
) -> tuple[str, str, datetime]:
    """Uzun ömürlü, benzersiz `jti` kimlikli JWT Refresh Token (varsayılan .env: 7 gün) üretir."""
    settings = get_settings()
    delta = expires_delta or timedelta(days=settings.refresh_token_expire_days)
    return _build_token(
        user_id=user_id,
        role=role,
        token_type="refresh",
        token_version=token_version,
        expires_delta=delta,
    )


def decode_token(
    token: str,
    *,
    expected_type: TokenType | None = None,
) -> TokenPayload:
    """JWT imzasını, geçerlilik süresini ve beklenen token türünü doğrular."""
    if not token or not isinstance(token, str):
        raise InvalidTokenError("Oturum anahtarı eksik veya geçersiz.")

    settings = get_settings()
    try:
        raw: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "role", "type", "jti", "exp", "iat"]},
        )
    except ExpiredSignatureError as exc:
        raise TokenExpiredError(
            "Oturumunun süresi doldu. Oturumunu yenile veya yeniden giriş yap."
        ) from exc
    except PyJWTInvalidTokenError as exc:
        raise InvalidTokenError(
            "Geçersiz oturum bilgisi. Tekrar giriş yap."
        ) from exc

    token_type = raw.get("type")
    if token_type not in ("access", "refresh"):
        raise InvalidTokenError("Geçersiz token türü.")
    if expected_type is not None and token_type != expected_type:
        raise InvalidTokenError("Bu işlem için geçersiz token türü kullanıldı.")

    try:
        user_id = int(raw["sub"])
        token_version = int(raw.get("tv", 1))
        issued_at = datetime.fromtimestamp(int(raw["iat"]), tz=timezone.utc)
        expires_at = datetime.fromtimestamp(int(raw["exp"]), tz=timezone.utc)
    except (TypeError, ValueError, KeyError) as exc:
        raise InvalidTokenError("Oturum anahtarı içeriği doğrulanamadı.") from exc

    jti = str(raw["jti"]).strip()
    role = str(raw["role"]).strip()
    if not jti or role not in ("musteri", "esnaf", "admin"):
        raise InvalidTokenError("Oturum anahtarı geçersiz kullanıcı bilgisi içeriyor.")

    return TokenPayload(
        user_id=user_id,
        role=role,
        token_type=token_type,
        jti=jti,
        token_version=token_version,
        issued_at=issued_at,
        expires_at=expires_at,
    )


class RevokedTokenTTLCache:
    """İptal edilen token JTI değerleri için hafif TTL tabanlı bellek önbelleği."""

    def __init__(self, max_entries: int = 10_000) -> None:
        self._lock = Lock()
        self._entries: dict[str, float] = {}
        self._max_entries = max_entries

    def add(self, jti: str, expires_at: datetime) -> None:
        exp_ts = expires_at.timestamp()
        now_ts = time.time()
        if exp_ts <= now_ts:
            return
        with self._lock:
            if len(self._entries) >= self._max_entries:
                self._prune_locked(now_ts)
            self._entries[jti] = exp_ts

    def contains(self, jti: str) -> bool:
        now_ts = time.time()
        with self._lock:
            exp_ts = self._entries.get(jti)
            if exp_ts is None:
                return False
            if exp_ts <= now_ts:
                self._entries.pop(jti, None)
                return False
            return True

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def _prune_locked(self, now_ts: float) -> None:
        expired = [k for k, v in self._entries.items() if v <= now_ts]
        for key in expired:
            self._entries.pop(key, None)


revoked_token_cache = RevokedTokenTTLCache()


def revoke_token(
    db: Session,
    *,
    payload: TokenPayload,
    reason: str = "logout",
) -> None:
    """Verilen token'ı `revoked_tokens` tablosuna ve TTL önbelleğine kaydeder (idempotent)."""
    existing_id = db.scalar(
        select(RevokedToken.id).where(RevokedToken.jti == payload.jti)
    )
    if existing_id is None:
        db.add(
            RevokedToken(
                jti=payload.jti,
                user_id=payload.user_id,
                token_type=payload.token_type,
                reason=reason,
                expires_at=payload.expires_at,
            )
        )
    revoked_token_cache.add(payload.jti, payload.expires_at)


def was_rotated_long_ago(db: Session, jti: str, *, grace_seconds: int = 60) -> bool:
    """Yenilenmiş eski anahtar sonradan yine kullanılıyorsa büyük ihtimalle kopyalanmıştır.

    Aynı anda açılan iki sekme eski anahtarı saniyeler içinde yollayabilir; bu kısa süre sayılmaz.
    """
    row = db.execute(
        select(RevokedToken.reason, RevokedToken.revoked_at).where(RevokedToken.jti == jti)
    ).first()
    if row is None or row[0] != "refresh_rotation":
        return False
    revoked_at: datetime = row[1]
    if revoked_at.tzinfo is None:
        revoked_at = revoked_at.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - revoked_at > timedelta(seconds=grace_seconds)


def is_token_revoked(db: Session, jti: str) -> bool:
    """Token'ın iptal edilip edilmediğini önce TTL önbelleğinde, sonra `revoked_tokens` tablosunda kontrol eder."""
    if revoked_token_cache.contains(jti):
        return True

    row = db.execute(
        select(RevokedToken.id, RevokedToken.expires_at).where(RevokedToken.jti == jti)
    ).first()
    if row is None:
        return False

    expires_at: datetime = row[1]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    revoked_token_cache.add(jti, expires_at)
    return True


class LoginRateLimiter:
    """Hatalı giriş denemelerine karşı kayan pencereli temel brute-force koruması."""

    def __init__(
        self,
        *,
        max_attempts: int = 5,
        window_seconds: int = 300,
        prune_at: int = 5_000,
    ) -> None:
        self.prune_at = prune_at
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._lock = Lock()
        self._attempts: dict[str, deque[float]] = {}

    def _prune_locked(self, key: str, now: float) -> deque[float]:
        bucket = self._attempts.setdefault(key, deque())
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        return bucket

    def get_retry_after(self, key: str) -> int:
        """Limit aşıldıysa kalan bekleme süresini (saniye), aşılmadıysa 0 döndürür."""
        now = time.monotonic()
        with self._lock:
            bucket = self._prune_locked(key, now)
            if len(bucket) >= self.max_attempts:
                retry_after = int(self.window_seconds - (now - bucket[0])) + 1
                return max(retry_after, 1)
            return 0

    def record_failure(self, key: str) -> None:
        """Başarısız giriş denemesini kaydeder."""
        now = time.monotonic()
        with self._lock:
            if len(self._attempts) >= self.prune_at:
                cutoff = now - self.window_seconds
                self._attempts = {k: b for k, b in self._attempts.items() if b and b[-1] > cutoff}
            bucket = self._prune_locked(key, now)
            bucket.append(now)

    def clear_failures(self, key: str) -> None:
        """Başarılı giriş sonrası başarısız deneme sayacını sıfırlar."""
        with self._lock:
            self._attempts.pop(key, None)

    def reset(self) -> None:
        """Tüm hız sınırlama kayıtlarını temizler (test izolasyonu için)."""
        with self._lock:
            self._attempts.clear()


login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=300)
# Tek hesaba çok sayıda adresten deneme: bir adres tek başına bu sınıra ulaşamaz, yani başkasını kilitleyemez
account_login_limiter = LoginRateLimiter(max_attempts=20, window_seconds=900)

password_reset_limiter = LoginRateLimiter(max_attempts=3, window_seconds=900)
contact_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=900)
