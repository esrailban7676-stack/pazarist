"""Pazarist FastAPI 0.115.6 ana uygulama giriş noktası."""

from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import SecurityHeadersMiddleware
from app.routers.admin_stores import router as admin_stores_router
from app.routers.admin_users import router as admin_users_router
from app.routers.auth import router as auth_router
from app.routers.health import router as health_router
from app.routers.stores import router as stores_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Uygulama başlangıcında yükleme klasörünün varlığını garanti eder."""
    settings = get_settings()
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    yield


def create_app() -> FastAPI:
    """FastAPI uygulama örneğini güvenlik middleware'leri ve router'larla oluşturur."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description=(
            "Pazarist — Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu REST API"
        ),
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )
    app.add_middleware(SecurityHeadersMiddleware)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(admin_users_router)
    app.include_router(admin_stores_router)
    app.include_router(stores_router)
    return app


app = create_app()
