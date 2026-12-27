"""Favori Mağazalar, Favori Ürünler ve 'Tekrar Stokta' Bildirim Talebi API uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.engagement import (
    FavoriteProductActionResponse,
    FavoriteProductItemResponse,
    FavoriteStoreActionResponse,
    FavoriteStoreItemResponse,
    StockAlertResponse,
)
from app.schemas.search import StoreDiscoverItem
from app.services.favorite_service import (
    add_favorite_product,
    add_favorite_store,
    create_stock_alert,
    list_favorite_products,
    list_favorite_stores,
    remove_favorite_product,
    remove_favorite_store,
)
from app.services.search_service import list_favorite_store_cards

favorites_router = APIRouter(prefix="/api/v1/favorites", tags=["Favoriler ve Takip"])
stock_alerts_router = APIRouter(prefix="/api/v1/products", tags=["Ürün Stok Uyarıları"])


@favorites_router.get(
    "",
    response_model=PaginatedResponse[StoreDiscoverItem],
    summary="Takip edilen dükkânları keşif kartı biçiminde listeler",
)
def list_favorite_store_cards_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StoreDiscoverItem]:
    items, meta = list_favorite_store_cards(db, user_id=current_user.id, pagination=pagination)
    return PaginatedResponse[StoreDiscoverItem](
        message="Favori dükkânlarınız listelendi.", items=items, pagination=meta
    )


@favorites_router.post(
    "/stores/{store_id}",
    response_model=ApiResponse[FavoriteStoreActionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Mağazayı favorilere ekler",
)
def add_favorite_store_endpoint(
    store_id: int = Path(..., ge=1, description="Favoriye eklenecek mağaza kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteStoreActionResponse]:
    result = add_favorite_store(db, current_user=current_user, store_id=store_id)
    return ApiResponse[FavoriteStoreActionResponse](
        success=True,
        message="Mağaza favorilerinize eklendi.",
        data=result,
    )


@favorites_router.delete(
    "/stores/{store_id}",
    response_model=ApiResponse[FavoriteStoreActionResponse],
    summary="Mağazayı favorilerden çıkarır",
)
def remove_favorite_store_endpoint(
    store_id: int = Path(..., ge=1, description="Favoriden çıkarılacak mağaza kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteStoreActionResponse]:
    result = remove_favorite_store(db, current_user=current_user, store_id=store_id)
    return ApiResponse[FavoriteStoreActionResponse](
        success=True,
        message="Mağaza favorilerinizden çıkarıldı.",
        data=result,
    )


@favorites_router.get(
    "/stores",
    response_model=PaginatedResponse[FavoriteStoreItemResponse],
    summary="Favori mağazaları zorunlu sayfalama ile listeler",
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
        else "Henüz favori mağazanız bulunmuyor. Yerel mağazaları keşfederek favorilerinize ekleyebilirsiniz."
    )
    return PaginatedResponse[FavoriteStoreItemResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@favorites_router.post(
    "/products/{product_id}",
    response_model=ApiResponse[FavoriteProductActionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Ürünü favorilere ekler",
)
def add_favorite_product_endpoint(
    product_id: int = Path(..., ge=1, description="Favoriye eklenecek ürün kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteProductActionResponse]:
    result = add_favorite_product(db, current_user=current_user, product_id=product_id)
    return ApiResponse[FavoriteProductActionResponse](
        success=True,
        message="Ürün favorilerinize eklendi. Fiyat düşüşü ve stok yenilemelerinde bilgilendirileceksiniz.",
        data=result,
    )


@favorites_router.delete(
    "/products/{product_id}",
    response_model=ApiResponse[FavoriteProductActionResponse],
    summary="Ürünü favorilerden çıkarır",
)
def remove_favorite_product_endpoint(
    product_id: int = Path(..., ge=1, description="Favoriden çıkarılacak ürün kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteProductActionResponse]:
    result = remove_favorite_product(db, current_user=current_user, product_id=product_id)
    return ApiResponse[FavoriteProductActionResponse](
        success=True,
        message="Ürün favorilerinizden çıkarıldı.",
        data=result,
    )


@favorites_router.get(
    "/products",
    response_model=PaginatedResponse[FavoriteProductItemResponse],
    summary="Favori ürünleri zorunlu sayfalama ile listeler",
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
        else "Henüz favori ürününüz bulunmuyor. Beğendiğiniz ürünleri kalp simgesiyle takibe alabilirsiniz."
    )
    return PaginatedResponse[FavoriteProductItemResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@stock_alerts_router.post(
    "/{product_id}/stock-alert",
    response_model=ApiResponse[StockAlertResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Tükenen ürün için 'Tekrar Stokta' bildirim talebi oluşturur",
)
def create_stock_alert_endpoint(
    product_id: int = Path(..., ge=1, description="Stok bildirimi istenecek ürün kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[StockAlertResponse]:
    result = create_stock_alert(db, current_user=current_user, product_id=product_id)
    return ApiResponse[StockAlertResponse](
        success=True,
        message="Tekrar stokta bildirimi talebiniz alındı. Ürün stoka girdiğinde size bildirim göndereceğiz.",
        data=result,
    )
