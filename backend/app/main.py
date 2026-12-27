"""Pazarist FastAPI 0.115.6 ana uygulama giriş noktası."""

from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
import os
import re

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import PROJECT_ROOT, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import BodySizeLimitMiddleware, RateLimitMiddleware, SecurityHeadersMiddleware
from app.routers.admin_audit import router as admin_audit_router
from app.routers.admin_categories import router as admin_categories_router
from app.routers.admin_stores import router as admin_stores_router
from app.routers.admin_users import router as admin_users_router
from app.routers.analytics import router as analytics_router
from app.routers.auth import router as auth_router
from app.routers.budget import router as budget_router
from app.routers.cart import router as cart_router
from app.routers.categories import router as categories_router
from app.routers.admin_summary import router as admin_summary_router
from app.routers.community import (
    admin_collections_router,
    askida_router,
    collections_router,
    merchant_askida_router,
)
from app.routers.contact import admin_contact_router, contact_router
from app.routers.demands import demands_router, merchant_demands_router
from app.routers.favorites import favorites_router, stock_alerts_router
from app.routers.health import router as health_router
from app.routers.impact import customer_impact_router, merchant_impact_router
from app.routers.notifications import router as notifications_router
from app.routers.orders import router as orders_router
from app.routers.privacy import router as privacy_router
from app.routers.products import (
    merchant_products_router,
    public_products_router,
    public_store_products_router,
)
from app.routers.profile import router as profile_router
from app.routers.promotions import (
    cart_coupon_router,
    merchant_promotions_router,
    public_product_price_router,
    public_store_bundles_router,
)
from app.routers.questions import (
    customer_questions_router,
    merchant_questions_router,
    product_questions_router,
)
from app.routers.reports import admin_reports_router, reports_router
from app.routers.repair import (
    customer_appointments_router,
    merchant_repair_router,
    public_repair_router,
)
from app.routers.reviews import (
    admin_reviews_router,
    order_reviews_router,
    store_reviews_router,
)
from app.routers.savings import router as savings_router
from app.routers.search import (
    discover_router,
    locations_router,
    search_router,
)
from app.routers.smart_filter import smart_filter_router, waitlist_router
from app.routers.stores import router as stores_router
from app.routers.stories import (
    merchant_stories_router,
    public_stories_router,
    public_store_stories_router,
)


UPLOAD_PATH_RE = re.compile(r"(?:products|stories)/\d+/[0-9a-f]{32}_[a-z]+\.webp")


class CachedStaticFiles(StaticFiles):
    """Yüklenen görselleri sunar: yalnızca bizim ürettiğimiz .webp adları, tek parça hâlinde."""

    async def __call__(self, scope, receive, send) -> None:  # type: ignore[override]
        # Range başlığı görseller için gereksiz; eski Starlette'te işlemciyi kilitleyebiliyor (CVE-2025-62727)
        headers = [(name, value) for name, value in scope["headers"] if name.lower() != b"range"]
        await super().__call__({**scope, "headers": headers}, receive, send)

    async def get_response(self, path: str, scope):  # type: ignore[override]
        if not UPLOAD_PATH_RE.fullmatch(path.replace("\\", "/") if os.sep == "\\" else path):
            raise HTTPException(status_code=404)
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers.setdefault("Cache-Control", "public, max-age=86400")
        return response


class FrontendFiles(StaticFiles):
    """Nginx olmayan yayında site dosyalarını sunar; bulunamayan sayfada 404.html döner."""

    async def __call__(self, scope, receive, send) -> None:  # type: ignore[override]
        headers = [(name, value) for name, value in scope["headers"] if name.lower() != b"range"]
        await super().__call__({**scope, "headers": headers}, receive, send)

    async def get_response(self, path: str, scope):  # type: ignore[override]
        parts = path.replace("\\", "/").split("/")
        if parts[0] == "api" or any(part.startswith(".") and part != "." for part in parts):
            raise HTTPException(status_code=404)
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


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
        # API haritası canlıda herkese açık durmaz
        **({"docs_url": None, "redoc_url": None, "openapi_url": None} if settings.app_env == "production" else {}),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(privacy_router)
    app.include_router(reports_router)
    app.include_router(admin_users_router)
    app.include_router(admin_stores_router)
    app.include_router(admin_categories_router)
    app.include_router(admin_summary_router)
    app.include_router(admin_contact_router)
    app.include_router(contact_router)
    app.include_router(admin_reports_router)
    app.include_router(admin_audit_router)
    app.include_router(categories_router)
    app.include_router(locations_router)
    app.include_router(discover_router)
    app.include_router(search_router)
    app.include_router(smart_filter_router)
    app.include_router(waitlist_router)
    app.include_router(budget_router)
    app.include_router(cart_router)
    app.include_router(cart_coupon_router)
    app.include_router(orders_router)
    app.include_router(order_reviews_router)
    app.include_router(admin_reviews_router)
    app.include_router(notifications_router)
    app.include_router(savings_router)
    app.include_router(customer_questions_router)
    app.include_router(profile_router)
    app.include_router(demands_router)
    app.include_router(customer_impact_router)
    app.include_router(customer_appointments_router)
    app.include_router(public_repair_router)
    # `/api/v1/stores/me/...` rotaları dinamik `/{slug}` ve `/{store_id}` rotalarından önce kaydedilir
    app.include_router(merchant_products_router)
    app.include_router(merchant_promotions_router)
    app.include_router(merchant_questions_router)
    app.include_router(merchant_stories_router)
    app.include_router(analytics_router)
    app.include_router(merchant_demands_router)
    app.include_router(merchant_repair_router)
    app.include_router(merchant_impact_router)
    app.include_router(merchant_askida_router)
    app.include_router(askida_router)
    app.include_router(collections_router)
    app.include_router(admin_collections_router)
    app.include_router(stores_router)
    app.include_router(store_reviews_router)
    app.include_router(public_store_products_router)
    app.include_router(public_store_stories_router)
    app.include_router(public_stories_router)
    app.include_router(public_store_bundles_router)
    app.include_router(public_products_router)
    app.include_router(public_product_price_router)
    app.include_router(product_questions_router)
    app.include_router(favorites_router)
    app.include_router(stock_alerts_router)

    settings.upload_path.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/uploads",
        CachedStaticFiles(directory=str(settings.upload_path)),
        name="uploads",
    )
    if settings.serve_frontend:
        app.mount("/", FrontendFiles(directory=str(PROJECT_ROOT / "frontend"), html=True), name="site")
    return app


app = create_app()
