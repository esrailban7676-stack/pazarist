"""Doğrulanmış sipariş tabanlı mağaza değerlendirme ve admin moderasyon uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles, resolve_client_ip
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginationParams
from app.schemas.engagement import (
    ReviewCreateRequest,
    ReviewResponse,
    StoreReviewsPaginatedResponse,
)
from app.services.review_service import (
    create_order_review,
    list_store_reviews_by_slug,
    moderate_remove_review_by_admin,
)

order_reviews_router = APIRouter(
    prefix="/api/v1/orders",
    tags=["Sipariş Değerlendirmeleri"],
)
store_reviews_router = APIRouter(
    prefix="/api/v1/stores",
    tags=["Mağaza Değerlendirmeleri"],
)
admin_reviews_router = APIRouter(
    prefix="/api/v1/admin/reviews",
    tags=["Yönetim — Yorum Moderasyonu"],
)


@order_reviews_router.post(
    "/{order_id}/review",
    response_model=ApiResponse[ReviewResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Müşteri tarafından tamamlanmış siparişe puan ve yorum ekler",
)
def create_order_review_endpoint(
    payload: ReviewCreateRequest,
    order_id: int = Path(..., ge=1, description="Değerlendirilecek sipariş kimliği"),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[ReviewResponse]:
    review = create_order_review(
        db,
        current_user=current_user,
        order_id=order_id,
        payload=payload,
    )
    return ApiResponse[ReviewResponse](
        success=True,
        message="Değerlendirmeniz yayınlandı ve mağaza puanı güncellendi.",
        data=review,
    )


@store_reviews_router.get(
    "/{slug}/reviews",
    response_model=StoreReviewsPaginatedResponse,
    summary="Mağazanın değerlendirmelerini yıldız dağılım özeti ve sayfalama ile listeler",
)
def list_store_reviews_endpoint(
    slug: str = Path(..., min_length=2, max_length=160, description="Mağaza slug değeri"),
    rating: int | None = Query(default=None, ge=1, le=5, description="Yıldız puanı filtresi (1–5)"),
    pagination: PaginationParams = Depends(),
    db: Session = Depends(get_db),
) -> StoreReviewsPaginatedResponse:
    summary, items, meta = list_store_reviews_by_slug(
        db,
        slug=slug,
        pagination=pagination,
        rating_filter=rating,
    )
    message = (
        "Mağaza değerlendirmeleri başarıyla listelendi."
        if items
        else "Bu mağaza için seçilen kritere uygun değerlendirme bulunmuyor."
    )
    return StoreReviewsPaginatedResponse(
        success=True,
        message=message,
        summary=summary,
        items=items,
        pagination=meta,
    )


@admin_reviews_router.delete(
    "/{review_id}",
    response_model=ApiResponse[dict[str, int | float]],
    summary="Admin tarafından uygunsuz değerlendirmeyi moderasyonla kaldırır",
)
def admin_delete_review_endpoint(
    request: Request,
    review_id: int = Path(..., ge=1, description="Kaldırılacak değerlendirme kimliği"),
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, int | float]]:
    result = moderate_remove_review_by_admin(
        db,
        review_id=review_id,
        admin_user_id=admin_user.id,
        client_ip=resolve_client_ip(request),
    )
    return ApiResponse[dict[str, int | float]](
        success=True,
        message="Değerlendirme moderasyonla yayından kaldırıldı ve mağaza puanı güncellendi.",
        data=result,
    )
