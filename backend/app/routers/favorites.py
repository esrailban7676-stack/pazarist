"""Faz 11 — Favori Mağazalar, Favori Ürünler ve Tekrar Stokta Uyarı uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.engagement import (
    FavoriteActionResponse,
    FavoriteProductItemResponse,
    FavoriteStoreItemResponse,
    StockAlertResponse,
)
from app.services.favorite_service import (
    add_favorite_product,
    add_favorite_store,
    list_favorite_products,
    list_favorite_stores,
    remove_favorite_product,
    remove_favorite_store,
    request_stock_alert,
)

favorites_router = APIRouter(
    prefix="/api/v1/favorites",
    tags=["Favoriler ve Takip"],
)

stock_alert_router = APIRouter(
    prefix="/api/v1/products",
    tags=["Ürünler ve Dijital Vitrin"],
)


# ---------------------------------------------------------------------------
# Favori Mağazalar
# ---------------------------------------------------------------------------


@favorites_router.post(
    "/stores/{store_id}",
    response_model=ApiResponse[FavoriteActionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Mağazayı kullanıcının favorilerine ekler",
)
def add_favorite_store_endpoint(
    store_id: int = Path(..., ge=1, description="Favoriye eklenecek mağaza kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteActionResponse]:
    data, created = add_favorite_store(db, current_user=current_user, store_id=store_id)
    message = (
        "Mağaza favorilerinize eklendi."
        if created
        else "Bu mağaza zaten favorilerinizde bulunuyor."
    )
    return ApiResponse[FavoriteActionResponse](success=True, message=message, data=data)


@favorites_router.delete(
    "/stores/{store_id}",
    response_model=ApiResponse[FavoriteActionResponse],
    summary="Mağazayı kullanıcının favorilerinden çıkarır",
)
def remove_favorite_store_endpoint(
    store_id: int = Path(..., ge=1, description="Favoriden çıkarılacak mağaza kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteActionResponse]:
    data = remove_favorite_store(db, current_user=current_user, store_id=store_id)
    return ApiResponse[FavoriteActionResponse](
        success=True,
        message="Mağaza favorilerinizden çıkarıldı.",
        data=data,
    )


@favorites_router.get(
    "/stores",
    response_model=PaginatedResponse[FavoriteStoreItemResponse],
    summary="Oturumdaki kullanıcının favori mağazalarını sayfalı olarak listeler",
)
def list_favorite_stores_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FavoriteStoreItemResponse]:
    items, meta = list_favorite_stores(db, current_user=current_user, pagination=pagination)
    message = (
        "Favori mağazalarınız başarıyla listelendi."
        if items
        else "Henüz favori mağazanız bulunmuyor. Mahallenizdeki yerel esnafları keşfedebilirsiniz."
    )
    return PaginatedResponse[FavoriteStoreItemResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


# ---------------------------------------------------------------------------
# Favori Ürünler
# ---------------------------------------------------------------------------


@favorites_router.post(
    "/products/{product_id}",
    response_model=ApiResponse[FavoriteActionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Ürünü kullanıcının favorilerine ekler",
)
def add_favorite_product_endpoint(
    product_id: int = Path(..., ge=1, description="Favoriye eklenecek ürün kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteActionResponse]:
    data, created = add_favorite_product(db, current_user=current_user, product_id=product_id)
    message = (
        "Ürün favorilerinize eklendi. Fiyat düşüşü ve stok yenilemelerinden haberdar olacaksınız."
        if created
        else "Bu ürün zaten favorilerinizde bulunuyor."
    )
    return ApiResponse[FavoriteActionResponse](success=True, message=message, data=data)


@favorites_router.delete(
    "/products/{product_id}",
    response_model=ApiResponse[FavoriteActionResponse],
    summary="Ürünü kullanıcının favorilerinden çıkarır",
)
def remove_favorite_product_endpoint(
    product_id: int = Path(..., ge=1, description="Favoriden çıkarılacak ürün kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteActionResponse]:
    data = remove_favorite_product(db, current_user=current_user, product_id=product_id)
    return ApiResponse[FavoriteActionResponse](
        success=True,
        message="Ürün favorilerinizden çıkarıldı.",
        data=data,
    )


@favorites_router.get(
    "/products",
    response_model=PaginatedResponse[FavoriteProductItemResponse],
    summary="Oturumdaki kullanıcının favori ürünlerini sayfalı olarak listeler",
)
def list_favorite_products_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FavoriteProductItemResponse]:
    items, meta = list_favorite_products(db, current_user=current_user, pagination=pagination)
    message = (
        "Favori ürünleriniz başarıyla listelendi."
        if items
        else "Henüz favori ürününüz bulunmuyor. Ana vitrin veya arka raf ürünlerini inceleyebilirsiniz."
    )
    return PaginatedResponse[FavoriteProductItemResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


# ---------------------------------------------------------------------------
# Tekrar Stokta Bildirim Talebi
# ---------------------------------------------------------------------------


@stock_alert_router.post(
    "/{product_id}/stock-alert",
    response_model=ApiResponse[StockAlertResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Tükenen (stok=0) ürün için tekrar stokta bildirimi talep eder",
)
def request_stock_alert_endpoint(
    product_id: int = Path(..., ge=1, description="Stok bildirimi istenecek ürün kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[StockAlertResponse]:
    data, created = request_stock_alert(db, current_user=current_user, product_id=product_id)
    message = (
        "Stok bildirimi talebiniz alındı. Ürün tekrar stoğa girdiğinde size bildirim göndereceğiz."
        if created
        else "Bu ürün için zaten aktif bir stok bildirimi talebiniz bulunuyor."
    )
    return ApiResponse[StockAlertResponse](success=True, message=message, data=data)
