"""İki aşamalı giriş: telefondaki doğrulama uygulamasının ürettiği 6 haneli kod (RFC 6238).

Anahtar veritabanına yazılmaz. Veritabanında yalnızca rastgele bir değer durur; gerçek anahtar
bu değer ile sunucudaki gizli anahtardan hesaplanır. Veritabanı sızsa bile kod üretilemez.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from urllib.parse import quote

from app.core.config import get_settings

STEP_SECONDS = 30
CODE_DIGITS = 6
# Telefonun saati en fazla bir adım (30 saniye) ileri ya da geri olabilir
ALLOWED_DRIFT = 1


def new_nonce() -> str:
    """Yeni kurulum için veritabanında saklanacak rastgele değer."""
    return secrets.token_hex(16)


def _secret(nonce: str) -> bytes:
    key = get_settings().jwt_secret_key.encode("utf-8")
    return hmac.new(key, f"iki-asamali-giris:{nonce}".encode("utf-8"), hashlib.sha256).digest()[:20]


def setup_key(nonce: str) -> str:
    """Doğrulama uygulamasına elle yazılacak anahtar."""
    return base64.b32encode(_secret(nonce)).decode("ascii")


def setup_uri(nonce: str, email: str) -> str:
    """Doğrulama uygulamalarının tanıdığı kurulum adresi."""
    return f"otpauth://totp/Pazarist:{quote(email)}?secret={setup_key(nonce)}&issuer=Pazarist"


def code_at(secret: bytes, step: int) -> str:
    """Verilen 30 saniyelik adımın kodunu hesaplar."""
    digest = hmac.new(secret, step.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
    return str(number % 10**CODE_DIGITS).zfill(CODE_DIGITS)


def matching_step(nonce: str, code: str, *, last_step: int | None, now: float | None = None) -> int | None:
    """Kod doğruysa ait olduğu adımı döner. Daha önce kullanılmış kod ikinci kez kabul edilmez."""
    current = int((time.time() if now is None else now) // STEP_SECONDS)
    secret = _secret(nonce)
    found = None
    for step in range(current - ALLOWED_DRIFT, current + ALLOWED_DRIFT + 1):
        if hmac.compare_digest(code_at(secret, step), code) and (last_step is None or step > last_step):
            found = step
    return found
