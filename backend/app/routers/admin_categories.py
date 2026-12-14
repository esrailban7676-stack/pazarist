"""Admin kategori yönetim uç noktaları (`/api/v1/admin/categories`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.catalog import (
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
)
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.services.category_service import (
    create_category_by_admin,
    deactivate_category_by_admin,
    list_admin_categories,
    update_category_by_admin,
)

router = APIRouter(prefix="/api/v1/admin/categories", tags=["Yönetim — Kategori Yönetimi"])


@router.get(
    "",
    response_model=PaginatedResponse[CategoryResponse],
    summary="Admin için tüm kategorileri (aktif ve pasif) sayfalama ile listeler",
)
def admin_list_categories_endpoint(
    pagination: PaginationParams = Depends(),
    include_inactive: bool = Query(
        default=True,
        description="Pasif kategorileri de listeye dahil et",
    ),
    _admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CategoryResponse]:
    items, meta = list_admin_categories(
        db, pagination=pagination, include_inactive=include_inactive
    )
    message = (
        "Kategoriler başarıyla listelendi."
        if items
        else "Kayıtlı kategori bulunamadı."
    )
    return PaginatedResponse[CategoryResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@router.post(
    "",
    response_model=ApiResponse[CategoryResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Admin yeni kategori ekler ve kategori önbelleğini yeniler",
)
def admin_create_category_endpoint(
    payload: CategoryCreateRequest,
    _admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[CategoryResponse]:
    category = create_category_by_admin(db, payload=payload)
    return ApiResponse[CategoryResponse](
        success=True,
        message="Kategori başarıyla oluşturuldu.",
        data=category,
    )


@router.patch(
    "/{category_id}",
    response_model=ApiResponse[CategoryResponse],
    summary="Admin mevcut bir kategoriyi günceller ve kategori önbelleğini yeniler",
)
def admin_update_category_endpoint(
    payload: CategoryUpdateRequest,
    category_id: int = Path(..., ge=1, description="Güncellenecek kategori kimliği"),
    _admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[CategoryResponse]:
    category = update_category_by_admin(
        db, category_id=category_id, payload=payload
    )
    return ApiResponse[CategoryResponse](
        success=True,
        message="Kategori başarıyla güncellendi.",
        data=category,
    )


@router.delete(
    "/{category_id}",
    response_model=ApiResponse[CategoryResponse],
    summary="Admin kategoriyi pasife alır ve kategori önbelleğini yeniler",
)
def admin_deactivate_category_endpoint(
    category_id: int = Path(..., ge=1, description="Pasife alınacak kategori kimliği"),
    _admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[CategoryResponse]:
    category = deactivate_category_by_admin(db, category_id=category_id)
    return ApiResponse[CategoryResponse](
        success=True,
        message="Kategori pasife alındı ve herkese açık kategori listesinden kaldırıldı.",
        data=category,
    )
