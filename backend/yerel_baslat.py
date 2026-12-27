"""Pazarist'i bu bilgisayarda tek komutla açar (yalnızca yerel deneme ve sunum için).

- MySQL ve .env gerektirmez: veriler bu bilgisayarda bir SQLite dosyasında tutulur.
- İlk açılışta gizli anahtarı ve yönetici hesabını rastgele üretir, tekrar açılışta aynısını kullanır.
- API'yi 8000, siteyi 5500 numaralı porttan yalnızca bu bilgisayara (127.0.0.1) açar.

Gerçek yayın kurulumu docs/KURULUM.md dosyasındaki MySQL/MariaDB adımlarıdır.
"""

from __future__ import annotations

import json
import os
import secrets
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BACKEND_DIR.parent / "frontend"
# OneDrive eşitlemesi veritabanını kilitlemesin diye veriler proje klasörünün dışında tutulur.
DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Pazarist"
SETTINGS_FILE = DATA_DIR / "yerel-ayarlar.json"

API_PORT = 8000
SITE_PORT = 5500
SITE_URL = f"http://127.0.0.1:{SITE_PORT}/index.html"


def load_local_settings() -> dict[str, str]:
    """Gizli anahtarı ve yönetici bilgisini okur, yoksa rastgele üretip saklar."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if SETTINGS_FILE.exists():
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    settings = {
        "jwt_secret_key": secrets.token_urlsafe(48),
        "admin_email": "yonetici@pazarist.com",
        "admin_password": f"Pazar{secrets.token_hex(5)}7",
    }
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    return settings


def configure_environment(local: dict[str, str]) -> None:
    os.environ.update(
        {
            "APP_ENV": "development",
            "DATABASE_URL": f"sqlite:///{(DATA_DIR / 'pazarist-20faz.db').as_posix()}",
            "JWT_SECRET_KEY": local["jwt_secret_key"],
            "CORS_ORIGINS": f"http://127.0.0.1:{SITE_PORT},http://localhost:{SITE_PORT}",
            "UPLOAD_DIR": str(DATA_DIR / "uploads"),
        }
    )


def add_missing_columns(engine, metadata) -> None:
    """Eski yerel veritabanına sonradan eklenen boş bırakılabilir sütunları ekler, veriyi korur."""
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    with engine.begin() as connection:
        for table in metadata.sorted_tables:
            existing = {column["name"] for column in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name not in existing and column.nullable:
                    kind = column.type.compile(engine.dialect)
                    connection.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {kind}'))


def prepare_database(local: dict[str, str]) -> None:
    """Tabloları, kategori/konum verisini ve yönetici hesabını hazırlar (tekrar çalıştırmak güvenlidir)."""
    from sqlalchemy import select

    import app.models  # noqa: F401
    from app.core.security import hash_password
    from app.db.base import Base
    from app.db.seed import seed_database
    from app.db.session import get_engine, get_session_factory
    from app.models.user import User

    Base.metadata.create_all(bind=get_engine())
    add_missing_columns(get_engine(), Base.metadata)
    with get_session_factory()() as db:
        seed_database(db)
        if db.scalar(select(User.id).where(User.email == local["admin_email"])) is None:
            db.add(
                User(
                    email=local["admin_email"],
                    password_hash=hash_password(local["admin_password"]),
                    full_name="Pazarist Yönetici",
                    role="admin",
                )
            )
            db.commit()
        if "--ornek-yok" not in sys.argv:
            from app.db.demo import seed_demo

            seed_demo(db)


API_ORIGINS = f"http://127.0.0.1:{API_PORT} http://localhost:{API_PORT}"
# deploy/guvenlik-basliklari.conf ile aynı kurallar; tek fark API'nin burada ayrı portta olması
PAGE_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        f"img-src 'self' data: blob: {API_ORIGINS}; font-src 'self'; connect-src 'self' {API_ORIGINS}; "
        "object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


class SiteHandler(SimpleHTTPRequestHandler):
    """Ön yüz dosyalarını sunar; değişiklikler yenileyince hemen görünsün diye önbellek kapalıdır."""

    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".css": "text/css",
        ".svg": "image/svg+xml",
    }

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """Bulunamayan adreslerde sitenin kendi 404 sayfasını gösterir."""
        page = FRONTEND_DIR / "404.html"
        if code != 404 or not page.exists():
            super().send_error(code, message, explain)
            return
        body = page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def list_directory(self, _path: str) -> None:
        self.send_error(404)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        for name, value in PAGE_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, *_args: object) -> None:
        return


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def open_when_ready() -> None:
    """API yanıt vermeye başlayınca siteyi tarayıcıda açar."""
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{API_PORT}/api/v1/health", timeout=1):
                break
        except OSError:
            time.sleep(0.5)
    webbrowser.open(SITE_URL)


def main() -> int:
    busy = [str(port) for port in (API_PORT, SITE_PORT) if port_in_use(port)]
    if busy:
        print(f"\n{' ve '.join(busy)} numaralı port şu anda kullanımda.")
        print("Pazarist zaten açık olabilir. Diğer siyah pencereyi kapatıp yeniden dene.")
        return 1

    local = load_local_settings()
    configure_environment(local)
    sys.path.insert(0, str(BACKEND_DIR))
    prepare_database(local)

    site = ThreadingHTTPServer(
        ("127.0.0.1", SITE_PORT), partial(SiteHandler, directory=str(FRONTEND_DIR))
    )
    threading.Thread(target=site.serve_forever, daemon=True).start()
    if "--tarayici-acma" not in sys.argv:
        threading.Thread(target=open_when_ready, daemon=True).start()

    print("\n  PAZARİST AÇIK")
    print(f"  Site:              {SITE_URL}")
    print(f"  Yönetici e-posta:  {local['admin_email']}")
    print(f"  Yönetici parola:   {local['admin_password']}")
    if "--ornek-yok" not in sys.argv:
        from app.db.demo import DEMO_CUSTOMER, DEMO_MERCHANT, DEMO_PASSWORD

        print(f"\n  Örnek müşteri:     {DEMO_CUSTOMER}")
        print(f"  Örnek esnaf:       {DEMO_MERCHANT}")
        print(f"  İkisinin parolası: {DEMO_PASSWORD}")
    print("\n  Parola yenileme kodları bu pencerede görünür.")
    print("  Kapatmak için bu pencereyi kapat.\n", flush=True)

    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=API_PORT, log_level="warning", proxy_headers=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
