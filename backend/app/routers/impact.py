"""Sürdürülebilirlik ve Yerel Ekonomi Etki Kartı API uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.impact import CustomerImpactResponse, MerchantImpactResponse
from app.services.impact_service import get_customer_impact, get_merchant_impact

customer_impact_router = APIRouter(
    prefix="/api/v1/impact",
    tags=["Sürdürülebilirlik Etki Kartı"],
)

merchant_impact_router = APIRouter(
    prefix="/api/v1/stores/me",
    tags=["Esnaf Sürdürülebilirlik Etkisi"],
)


@customer_impact_router.get(
    "/me",
    response_model=ApiResponse[CustomerImpactResponse],
    summary="Müşterinin Gel-Al, tamir ve bekleme listesi kaynaklı sürdürülebilirlik etki kartını döndürür",
)
def get_my_impact_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> ApiResponse[CustomerImpactResponse]:
    data = get_customer_impact(db, current_user=current_user)
    return ApiResponse[CustomerImpactResponse](
        success=True,
        message="Sürdürülebilirlik ve Yerel Ekonomi Etki Kartınız hazırlandı.",
        data=data,
    )


@merchant_impact_router.get(
    "/impact",
    response_model=ApiResponse[MerchantImpactResponse],
    summary="Esnafın kurtardığı arka raf ürünleri, tamirler ve Gel-Al katkı özetini döndürür",
)
def get_merchant_impact_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("esnaf")),
) -> ApiResponse[MerchantImpactResponse]:
    data = get_merchant_impact(db, current_user=current_user)
    return ApiResponse[MerchantImpactResponse](
        success=True,
        message="Mağazanızın Sürdürülebilirlik ve Yerel Ekonomi Etki Kartı hazırlandı.",
        data=data,
    )
