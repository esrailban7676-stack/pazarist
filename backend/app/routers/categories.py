"""Herkese açık kategori listeleme uç noktaları (`/api/v1/categories`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.catalog import CategoryResponse, CategoryTreeResponse, CategoryViewMode
from app.schemas.common import ApiResponse
from app.services.category_service import list_public_categories

router = APIRouter(prefix="/api/v1/categories", tags=["Kategoriler"])


@router.get(
    "",
    response_model=ApiResponse[list[CategoryTreeResponse] | list[CategoryResponse]],
    summary="Aktif kategorileri hiyerarşik ağaç veya düz liste olarak TTL önbellekle döndürür",
)
def list_categories_endpoint(
    view: CategoryViewMode = Query(
        default="tree",
        description="Görünüm biçimi: 'tree' (hiyerarşik ağaç) veya 'flat' (düz liste)",
    ),
    db: Session = Depends(get_db),
) -> ApiResponse[list[CategoryTreeResponse] | list[CategoryResponse]]:
    categories = list_public_categories(db, view=view)
    message = (
        "Aktif kategoriler başarıyla listelendi."
        if categories
        else "Henüz aktif kategori bulunmuyor."
    )
    return ApiResponse[list[CategoryTreeResponse] | list[CategoryResponse]](
        success=True,
        message=message,
        data=categories,
    )
