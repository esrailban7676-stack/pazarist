"""Favori Mağazalar ve Favori Ürünler REST API uç noktaları (`/api/v1/favorites`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.engagement import (
    FavoriteActionResponse,
    FavoriteProductItemResponse,
    FavoriteStoreItemResponse,
)
from app.services.favorite_service import (
    add_favorite_product,
    add_favorite_store,
    list_favorite_products,
    list_favorite_stores,
    remove_favorite_product,
    remove_favorite_store,
)

router = APIRouter(prefix="/api/v1/favorites", tags=["Favoriler ve Takip"])


@router.post(
    "/stores/{store_id}",
    response_model=ApiResponse[FavoriteActionResponse],
    summary="Mağazayı kullanıcının favori mağazalarına ekler",
)
def add_favorite_store_endpoint(
    store_id: int = Path(..., ge=1, description="Favorilere eklenecek mağaza kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteActionResponse]:
    result = add_favorite_store(db, current_user=current_user, store_id=store_id)
    return ApiResponse[FavoriteActionResponse](
        success=True,
        message="Mağaza favorilerinize eklendi.",
        data=result,
    )


@router.delete(
    "/stores/{store_id}",
    response_model=ApiResponse[FavoriteActionResponse],
    summary="Mağazayı kullanıcının favori mağazalarından çıkarır",
)
def remove_favorite_store_endpoint(
    store_id: int = Path(..., ge=1, description="Favorilerden çıkarılacak mağaza kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteActionResponse]:
    result = remove_favorite_store(db, current_user=current_user, store_id=store_id)
    return ApiResponse[FavoriteActionResponse](
        success=True,
        message="Mağaza favorilerinizden çıkarıldı.",
        data=result,
    )


@router.get(
    "/stores",
    response_model=PaginatedResponse[FavoriteStoreItemResponse],
    summary="Kullanıcının favori mağazalarını zorunlu sayfalama ile listeler",
)
def list_favorite_stores_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FavoriteStoreItemResponse]:
    items, meta = list_favorite_stores(db, current_user=current_user, pagination=pagination)
    message = (
        "Favori mağazalarınız listelendi."
        if items
        else "Henüz favori mağazanız bulunmuyor."
    )
    return PaginatedResponse[FavoriteStoreItemResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@router.post(
    "/products/{product_id}",
    response_model=ApiResponse[FavoriteActionResponse],
    summary="Ürünü kullanıcının favori ürünlerine ekler",
)
def add_favorite_product_endpoint(
    product_id: int = Path(..., ge=1, description="Favorilere eklenecek ürün kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteActionResponse]:
    result = add_favorite_product(db, current_user=current_user, product_id=product_id)
    return ApiResponse[FavoriteActionResponse](
        success=True,
        message="Ürün favorilerinize eklendi. Fiyat düşüşü ve stok yenilemelerinden haberdar olacaksınız.",
        data=result,
    )


@router.delete(
    "/products/{product_id}",
    response_model=ApiResponse[FavoriteActionResponse],
    summary="Ürünü kullanıcının favori ürünlerinden çıkarır",
)
def remove_favorite_product_endpoint(
    product_id: int = Path(..., ge=1, description="Favorilerden çıkarılacak ürün kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FavoriteActionResponse]:
    result = remove_favorite_product(db, current_user=current_user, product_id=product_id)
    return ApiResponse[FavoriteActionResponse](
        success=True,
        message="Ürün favorilerinizden çıkarıldı.",
        data=result,
    )


@router.get(
    "/products",
    response_model=PaginatedResponse[FavoriteProductItemResponse],
    summary="Kullanıcının favori ürünlerini zorunlu sayfalama ile listeler",
)
def list_favorite_products_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FavoriteProductItemResponse]:
    items, meta = list_favorite_products(db, current_user=current_user, pagination=pagination)
    message = (
        "Favori ürünleriniz listelendi."
        if items
        else "Henüz favori ürününüz bulunmuyor."
    )
    return PaginatedResponse[FavoriteProductItemResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )
