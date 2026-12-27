"""Canlı sunucuda ilk yönetici hesabını açar (dışarıdan kayıtla yönetici olunamaz).

Kullanım:
    cd backend
    python -m app.db.create_admin yonetici@alanadin.com                    hesabı açar
    python -m app.db.create_admin yonetici@alanadin.com --iki-asama        telefon kodunu kurar ya da yeniler
    python -m app.db.create_admin yonetici@alanadin.com --iki-asama-kapat  telefon kaybolursa kapatır

Parola komutta yazılmaz, ekranda gizli sorulur: komut geçmişinde iz kalmaz.
"""

from __future__ import annotations

from getpass import getpass
import sys

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import totp
from app.core.security import hash_password
from app.db.base import utc_now
from app.db.session import get_session_factory
from app.models.user import User

MIN_ADMIN_PASSWORD = 12


def create_admin(db: Session, *, email: str, password: str) -> User:
    """Yönetici hesabını ekler; adres kullanımdaysa ya da parola kısaysa ValueError verir."""
    if len(password) < MIN_ADMIN_PASSWORD:
        raise ValueError(f"Yönetici parolası en az {MIN_ADMIN_PASSWORD} karakter olmalı.")
    address = email.strip().lower()
    if db.scalar(select(User.id).where(User.email == address)) is not None:
        raise ValueError("Bu e-posta ile bir hesap zaten var.")
    admin = User(
        email=address, password_hash=hash_password(password), full_name="Pazarist Yönetici",
        role="admin", terms_accepted_at=utc_now(),
    )
    db.add(admin)
    db.commit()
    return admin


def set_two_factor(db: Session, *, email: str, nonce: str | None, code: str | None = None) -> None:
    """Telefon kodunu açar (`nonce` doluysa) ya da kapatır. Kod tutmadan açılmaz: yönetici dışarıda kalmasın."""
    step = None
    if nonce is not None:
        step = totp.matching_step(nonce, code or "", last_step=None)
        if step is None:
            raise ValueError("Kod tutmadı. Telefonunun saati otomatik ayarda mı? Komutu yeniden çalıştır.")
    changed = db.execute(
        update(User)
        .where(User.email == email.strip().lower(), User.role == "admin")
        .values(totp_nonce=nonce, totp_last_step=step, token_version=User.token_version + 1)
    )
    db.commit()
    if changed.rowcount != 1:
        raise ValueError("Bu e-posta ile bir yönetici hesabı yok.")


def _two_factor_command(email: str, option: str) -> int:
    nonce = None
    code = None
    if option == "--iki-asama":
        nonce = totp.new_nonce()
        print("Telefonundaki doğrulama uygulamasında (Google Authenticator gibi) 'Kurulum anahtarı gir'i seç.")
        print(f"  Hesap adı : Pazarist\n  Anahtar   : {totp.setup_key(nonce)}\n  Tür       : Zamana dayalı")
        print("Bu anahtarı kimseye gösterme, fotoğrafını çekme.")
        code = input("Uygulamanın gösterdiği 6 haneli kod: ").strip().replace(" ", "")
    with get_session_factory()() as db:
        set_two_factor(db, email=email, nonce=nonce, code=code)
    print("İki aşamalı giriş açıldı." if nonce else "İki aşamalı giriş kapandı.")
    return 0


def main() -> int:
    options = ("--iki-asama", "--iki-asama-kapat")
    if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] not in options):
        print(__doc__)
        return 1
    try:
        email = validate_email(sys.argv[1], check_deliverability=False).normalized
        if len(sys.argv) == 3:
            return _two_factor_command(email, sys.argv[2])
        password = getpass("Yeni yönetici parolası: ")
        if password != getpass("Parola (tekrar): "):
            raise ValueError("Parolalar aynı değil.")
        with get_session_factory()() as db:
            create_admin(db, email=email, password=password)
    except (EmailNotValidError, ValueError) as exc:
        print(f"Olmadı: {exc}")
        return 1
    print(f"Yönetici hesabı açıldı: {email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
