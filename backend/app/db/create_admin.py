"""Canlı sunucuda ilk yönetici hesabını açar (dışarıdan kayıtla yönetici olunamaz).

Kullanım:
    cd backend
    python -m app.db.create_admin yonetici@alanadin.com

Parola komutta yazılmaz, ekranda gizli sorulur: komut geçmişinde iz kalmaz.
"""

from __future__ import annotations

from getpass import getpass
import sys

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select
from sqlalchemy.orm import Session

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


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    try:
        email = validate_email(sys.argv[1], check_deliverability=False).normalized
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
