"""Akıllı Ürün Süzgeci, 72 Saat Bekleme Listesi ve Bilinçli Tüketim Özeti API uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse
from app.schemas.smart_filter import (
    SmartFilterEvaluateRequest,
    SmartFilterEvaluateResponse,
    SmartFilterHistoryItem,
    SmartFilterSummaryResponse,
    WaitlistCreateRequest,
    WaitlistDecisionRequest,
    WaitlistDecisionResponse,
    WaitlistItemResponse,
    WaitlistStatus,
)
from app.services.smart_filter_service import (
    add_to_waitlist,
    decide_waitlist_item,
    delete_waitlist_item,
    evaluate_product,
    get_conscious_summary,
    list_evaluation_history,
    list_waitlist_items,
)

smart_filter_router = APIRouter(
    prefix="/api/v1/smart-filter",
    tags=["Akıllı Ürün Süzgeci"],
)
waitlist_router = APIRouter(
    prefix="/api/v1/waitlist",
    tags=["72 Saat Bekleme Listesi"],
)


@smart_filter_router.post(
    "/evaluate",
    response_model=ApiResponse[SmartFilterEvaluateResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Ürünü Bilinçli Satın Alma Skorlama Motoru (0–100) ile değerlendirir",
)
def evaluate_product_endpoint(
    payload: SmartFilterEvaluateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> ApiResponse[SmartFilterEvaluateResponse]:
    result = evaluate_product(db, current_user=current_user, payload=payload)
    return ApiResponse[SmartFilterEvaluateResponse](
        success=True,
        message=(
            f"Bilinçli Satın Alma Skoru hesaplandı: {result.score}/100 ({result.recommendation_label})."
        ),
        data=result,
    )


@smart_filter_router.get(
    "/history",
    response_model=PaginatedResponse[SmartFilterHistoryItem],
    summary="Kullanıcının Akıllı Ürün Süzgeci değerlendirme geçmişini sayfalı listeler",
)
def list_history_endpoint(
    page: int = Query(default=1, ge=1, description="Sayfa numarası"),
    limit: int = Query(default=20, ge=1, le=50, description="Sayfa başına kayıt (maks. 50)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> PaginatedResponse[SmartFilterHistoryItem]:
    items, pagination = list_evaluation_history(
        db, current_user=current_user, page=page, limit=limit
    )
    message = (
        "Akıllı Ürün Süzgeci geçmişiniz listelendi."
        if items
        else "Henüz Akıllı Ürün Süzgeci değerlendirmesi yapmadınız."
    )
    return PaginatedResponse[SmartFilterHistoryItem](
        success=True,
        message=message,
        items=items,
        pagination=pagination,
    )


@smart_filter_router.get(
    "/summary",
    response_model=ApiResponse[SmartFilterSummaryResponse],
    summary="Kullanıcının bilinçli tüketim ve korunan bütçe özetini döndürür",
)
def get_summary_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> ApiResponse[SmartFilterSummaryResponse]:
    summary = get_conscious_summary(db, current_user=current_user)
    return ApiResponse[SmartFilterSummaryResponse](
        success=True,
        message="Bilinçli tüketim özetiniz başarıyla hazırlandı.",
        data=summary,
    )


@waitlist_router.post(
    "",
    response_model=ApiResponse[WaitlistItemResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Ürünü 72 Saat Bekleme Listesine kilitli olarak ekler",
)
def add_to_waitlist_endpoint(
    payload: WaitlistCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> ApiResponse[WaitlistItemResponse]:
    item = add_to_waitlist(db, current_user=current_user, payload=payload)
    return ApiResponse[WaitlistItemResponse](
        success=True,
        message=(
            f"'{item.product_name}' ürünü 72 Saat Bekleme Listenize eklendi. "
            "Süre dolduğunda kararınızı yeniden gözden geçirebilirsiniz."
        ),
        data=item,
    )


@waitlist_router.get(
    "",
    response_model=PaginatedResponse[WaitlistItemResponse],
    summary="Kullanıcının 72 Saat Bekleme Listesindeki ürünleri kalan süreyle sayfalı listeler",
)
def list_waitlist_endpoint(
    page: int = Query(default=1, ge=1, description="Sayfa numarası"),
    limit: int = Query(default=20, ge=1, le=50, description="Sayfa başına kayıt (maks. 50)"),
    status_filter: WaitlistStatus | None = Query(
        default=None,
        alias="status",
        description="Durum filtresi (beklemede | sure_doldu | vazgecildi | satin_alindi)",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> PaginatedResponse[WaitlistItemResponse]:
    items, pagination = list_waitlist_items(
        db,
        current_user=current_user,
        page=page,
        limit=limit,
        status_filter=status_filter,
    )
    message = (
        "72 Saat Bekleme Listeniz başarıyla listelendi."
        if items
        else "72 Saat Bekleme Listeniz şu anda boş. İhtiyacından emin olmadığınız ürünleri buraya ekleyebilirsiniz."
    )
    return PaginatedResponse[WaitlistItemResponse](
        success=True,
        message=message,
        items=items,
        pagination=pagination,
    )


@waitlist_router.patch(
    "/{item_id}/decision",
    response_model=ApiResponse[WaitlistDecisionResponse],
    summary="Bekleme listesindeki ürün için 'vazgecildi' veya 'satin_alindi' kararını kaydeder",
)
def decide_waitlist_item_endpoint(
    item_id: int,
    payload: WaitlistDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> ApiResponse[WaitlistDecisionResponse]:
    result = decide_waitlist_item(
        db,
        item_id=item_id,
        current_user=current_user,
        payload=payload,
    )
    return ApiResponse[WaitlistDecisionResponse](
        success=True,
        message=result.feedback_message,
        data=result,
    )


@waitlist_router.delete(
    "/{item_id}",
    response_model=ApiResponse[dict[str, int]],
    summary="Bekleme listesindeki kaydı sahiplik kontrolüyle kaldırır",
)
def delete_waitlist_item_endpoint(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> ApiResponse[dict[str, int]]:
    delete_waitlist_item(db, item_id=item_id, current_user=current_user)
    return ApiResponse[dict[str, int]](
        success=True,
        message="Ürün 72 Saat Bekleme Listenizden kaldırıldı.",
        data={"deleted_id": item_id},
    )
