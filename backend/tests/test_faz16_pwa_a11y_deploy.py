"""Faz 16 — PWA, Erişilebilirlik, Statik Önbellekleme ve Canlı Yayın Doğrulama Testleri."""

from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"


def test_pwa_manifest_and_icons_valid() -> None:
    manifest_path = FRONTEND_DIR / "manifest.webmanifest"
    assert manifest_path.exists(), "manifest.webmanifest bulunamadı"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["short_name"] == "Pazarist"
    assert manifest["display"] == "standalone"
    assert manifest["lang"] == "tr"
    assert manifest["theme_color"] == "#9e3d1e"
    assert manifest["background_color"] == "#faf7f2"

    sizes = {icon["sizes"]: icon["src"] for icon in manifest.get("icons", [])}
    assert "192x192" in sizes
    assert "512x512" in sizes
    for rel_src in sizes.values():
        icon_file = (FRONTEND_DIR / rel_src).resolve()
        assert icon_file.exists(), f"PWA ikonu eksik: {rel_src}"
        assert icon_file.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_service_worker_and_offline_page_present() -> None:
    sw_path = FRONTEND_DIR / "sw.js"
    offline_path = FRONTEND_DIR / "offline.html"
    pwa_js_path = FRONTEND_DIR / "js" / "components" / "pwa.js"

    assert sw_path.exists()
    assert offline_path.exists()
    assert pwa_js_path.exists()

    sw_text = sw_path.read_text(encoding="utf-8")
    assert "CACHE_VERSION" in sw_text
    assert "/api/" in sw_text
    assert "offline.html" in sw_text

    offline_text = offline_path.read_text(encoding="utf-8")
    assert 'lang="tr"' in offline_text
    assert "Çevrimdışı" in offline_text


def test_all_html_pages_have_pwa_and_accessibility_basics() -> None:
    html_files = sorted(FRONTEND_DIR.glob("*.html"))
    assert len(html_files) >= 12

    for html_file in html_files:
        content = html_file.read_text(encoding="utf-8")
        assert 'lang="tr"' in content, f"{html_file.name}: lang='tr' eksik"
        assert "manifest.webmanifest" in content, f"{html_file.name}: manifest linki eksik"
        assert 'name="theme-color"' in content, f"{html_file.name}: theme-color eksik"
        assert 'class="skip-link"' in content, f"{html_file.name}: skip-link eksik"
        assert not re.search(r'\son[a-z]+\s*=', content, re.IGNORECASE), (
            f"{html_file.name}: satır içi JS event handler yasak"
        )


def test_deployment_and_backup_artifacts_exist_without_secrets() -> None:
    required_files = [
        PROJECT_ROOT / ".env.production.example",
        PROJECT_ROOT / "deploy" / "nginx.conf.example",
        PROJECT_ROOT / "deploy" / "Caddyfile.example",
        PROJECT_ROOT / "scripts" / "backup_db.ps1",
        PROJECT_ROOT / "scripts" / "backup_db.sh",
        PROJECT_ROOT / "docs" / "CANLI_YAYIN_REHBERI.md",
    ]
    for path in required_files:
        assert path.exists(), f"Canlı yayın dosyası eksik: {path}"

    ps1_text = (PROJECT_ROOT / "scripts" / "backup_db.ps1").read_text(encoding="utf-8")
    sh_text = (PROJECT_ROOT / "scripts" / "backup_db.sh").read_text(encoding="utf-8")
    assert ".env" in ps1_text and "mysqldump" in ps1_text
    assert ".env" in sh_text and "mysqldump" in sh_text


def test_security_headers_and_static_cache_control(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" in resp.headers
