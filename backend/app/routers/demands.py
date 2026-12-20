"""Mahallede Var mı? Ters Talep ve Esnaf Teklif Eşleştirme uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.demand import (
    DemandCreateRequest,
    DemandResponse,
    DemandStatus,
    MerchantOfferCreateRequest,
    MerchantOfferResponse,
    OfferAcceptResponse,
)
from app.services.demand_service import (
    accept_demand_offer,
    close_my_demand,
    create_demand_request,
    list_demand_offers_for_owner,
    list_merchant_nearby_demands,
    list_my_demands,
    submit_merchant_offer,
)

demands_router = APIRouter(
    prefix="/api/v1/demands",
    tags=["Mahallede Var mı? (Ters Talep)"],
)

merchant_demands_router = APIRouter(
    prefix="/api/v1/stores/me/nearby-demands",
    tags=["Esnaf Mahalle Talepleri"],
)


@demands_router.post(
    "",
    response_model=ApiResponse[DemandResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Müşteri için yeni mahalle ihtiyaç talebi oluşturur",
)
def create_demand_endpoint(
    payload: DemandCreateRequest,
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandResponse]:
    demand = create_demand_request(db, current_user=current_user, payload=payload)
    return ApiResponse[DemandResponse](
        success=True,
        message=(
            "İhtiyaç talebiniz Mahallede Var mı? panosunda yayınlandı ve "
            "bölgenizdeki doğrulanmış esnaflara bildirim gönderildi."
        ),
        data=demand,
    )


@demands_router.get(
    "/me",
    response_model=PaginatedResponse[DemandResponse],
    summary="Müşterinin kendi ihtiyaç taleplerini zorunlu sayfalama ile listeler",
)
def list_my_demands_endpoint(
    pagination: PaginationParams = Depends(),
    status_filter: DemandStatus | None = Query(
        default=None,
        alias="status",
        description="Talep durumu filtresi: acik | karsilandi | kapali | suresi_doldu",
    ),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DemandResponse]:
    items, meta = list_my_demands(
        db,
        current_user=current_user,
        pagination=pagination,
        status_filter=status_filter,
    )
    message = (
        "İhtiyaç talepleriniz başarıyla listelendi."
        if items
        else "Henüz oluşturduğunuz bir ihtiyaç talebi bulunmuyor."
    )
    return PaginatedResponse[DemandResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@demands_router.patch(
    "/{demand_id}/close",
    response_model=ApiResponse[DemandResponse],
    summary="Müşterinin kendi ihtiyaç talebini kapatmasını sağlar",
)
def close_demand_endpoint(
    demand_id: int = Path(..., ge=1),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandResponse]:
    demand = close_my_demand(db, current_user=current_user, demand_id=demand_id)
    return ApiResponse[DemandResponse](
        success=True,
        message="İhtiyaç talebiniz kapatıldı.",
        data=demand,
    )


@demands_router.post(
    "/{demand_id}/offers",
    response_model=ApiResponse[MerchantOfferResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Doğrulanmış esnafın ihtiyaç talebine teklif göndermesini sağlar",
)
def submit_offer_endpoint(
    payload: MerchantOfferCreateRequest,
    demand_id: int = Path(..., ge=1),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[MerchantOfferResponse]:
    offer = submit_merchant_offer(
        db,
        current_user=current_user,
        demand_id=demand_id,
        payload=payload,
    )
    return ApiResponse[MerchantOfferResponse](
        success=True,
        message="Teklifiniz müşteriye iletildi.",
        data=offer,
    )


@demands_router.get(
    "/{demand_id}/offers",
    response_model=PaginatedResponse[MerchantOfferResponse],
    summary="Talep sahibi müşterinin gelen esnaf tekliflerini listelemesini sağlar",
)
def list_demand_offers_endpoint(
    demand_id: int = Path(..., ge=1),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[MerchantOfferResponse]:
    items, meta = list_demand_offers_for_owner(
        db,
        current_user=current_user,
        demand_id=demand_id,
        pagination=pagination,
    )
    message = (
        "Esnaf teklifleri başarıyla listelendi."
        if items
        else "Bu ihtiyaç talebine henüz esnaf teklifi gelmedi."
    )
    return PaginatedResponse[MerchantOfferResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@demands_router.patch(
    "/{demand_id}/offers/{offer_id}/accept",
    response_model=ApiResponse[OfferAcceptResponse],
    summary="Talep sahibi müşterinin seçtiği esnaf teklifini onaylamasını sağlar",
)
def accept_offer_endpoint(
    demand_id: int = Path(..., ge=1),
    offer_id: int = Path(..., ge=1),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[OfferAcceptResponse]:
    accepted = accept_demand_offer(
        db,
        current_user=current_user,
        demand_id=demand_id,
        offer_id=offer_id,
    )
    return ApiResponse[OfferAcceptResponse](
        success=True,
        message="Teklif onaylandı! Mağaza vitrinine yönlendiriliyorsunuz.",
        data=accepted,
    )


@merchant_demands_router.get(
    "",
    response_model=PaginatedResponse[DemandResponse],
    summary="Esnafın bulunduğu il/ilçe/mahalledeki açık ihtiyaç taleplerini listeler",
)
def list_nearby_demands_endpoint(
    pagination: PaginationParams = Depends(),
    neighborhood_only: bool = Query(
        default=False,
        description="Yalnızca mağaza ile aynı mahalledeki talepleri getirir",
    ),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DemandResponse]:
    items, meta = list_merchant_nearby_demands(
        db,
        current_user=current_user,
        pagination=pagination,
        neighborhood_only=neighborhood_only,
    )
    message = (
        "Bölgenizdeki açık ihtiyaç talepleri listelendi."
        if items
        else "Bölgenizde şu an açık bir müşteri ihtiyaç talebi bulunmuyor."
    )
    return PaginatedResponse[DemandResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )
