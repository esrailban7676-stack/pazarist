"""Render gibi ücretsiz bulut servislerinde veritabanını hazırlar (render.yaml kurulumda çalıştırır).

Ücretsiz serviste kalıcı disk yoktur: servis uyuyup açılınca veritabanı buradaki ilk hâline döner.
Yönetici ve örnek hesap parolaları koda yazılmaz, servisin gizli ayarlarından okunur.
"""

from __future__ import annotations

import os
import sys

from sqlalchemy import select

from app.db.create_admin import create_admin
from app.db.demo import DEMO_CUSTOMER, DEMO_MERCHANT, DEMO_PASSWORD, seed_demo
from app.db.seed import seed_database
from app.db.session import get_session_factory
from app.models.user import User


def _setting(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"{name} boş. Servisin Environment bölümüne ekle.")
    return value


def prepare() -> None:
    """Kategorileri, yöneticiyi ve örnek dükkânları ekler; tekrar çalıştırmak güvenlidir."""
    email = _setting("ADMIN_EMAIL").lower()
    admin_password = _setting("ADMIN_PASSWORD")
    demo_password = _setting("DEMO_PASSWORD")
    if demo_password in (DEMO_PASSWORD, admin_password):
        raise ValueError("DEMO_PASSWORD herkesin bildiği parola ya da yönetici parolası olamaz.")
    with get_session_factory()() as db:
        seed_database(db)
        if db.scalar(select(User.id).where(User.email == email)) is None:
            create_admin(db, email=email, password=admin_password)
        seed_demo(db, password=demo_password)


def main() -> int:
    try:
        prepare()
    except ValueError as exc:
        print(f"KURULUM DURDU: {exc}")
        return 1
    print(f"Veritabanı hazır. Örnek hesaplar: {DEMO_CUSTOMER}, {DEMO_MERCHANT} (parola: DEMO_PASSWORD ayarı)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
