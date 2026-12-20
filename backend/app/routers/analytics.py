"""Esnaf İş Zekâsı (BI) Analitik ve Güvenli CSV Raporlama uç noktaları (`/api/v1/stores/me/...`)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsDateRangeQuery,
    BackShelfImpactResponse,
    InsightFilterType,
    MerchantAnalyticsOverviewResponse,
    ProductInsightItem,
)
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.services.analytics_service import (
    generate_inventory_csv_content,
    generate_orders_csv_content,
    get_back_shelf_impact_analytics,
    get_merchant_analytics_overview,
    get_product_insights,
)

router = APIRouter(prefix="/api/v1/stores/me", tags=["Esnaf İş Zekâsı ve Raporlama"])


def _parse_date_range(
    start_date: date | None = Query(
        default=None,
        description="Başlangıç tarihi (YYYY-AA-GG)",
    ),
    end_date: date | None = Query(
        default=None,
        description="Bitiş tarihi (YYYY-AA-GG)",
    ),
) -> AnalyticsDateRangeQuery:
    try:
        return AnalyticsDateRangeQuery(start_date=start_date, end_date=end_date)
    except ValidationError as exc:
        first_err = exc.errors()[0] if exc.errors() else {}
        msg = str(first_err.get("msg", "Geçersiz tarih aralığı."))
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=msg,
        ) from exc


@router.get(
    "/analytics/overview",
    response_model=ApiResponse[MerchantAnalyticsOverviewResponse],
    summary="Esnaf için seçilen tarih aralığındaki ciro, sipariş ve QR tarama özetini döndürür",
)
def get_analytics_overview_endpoint(
    date_range: AnalyticsDateRangeQuery = Depends(_parse_date_range),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[MerchantAnalyticsOverviewResponse]:
    data = get_merchant_analytics_overview(db, current_user=current_user, query=date_range)
    return ApiResponse[MerchantAnalyticsOverviewResponse](
        success=True,
        message="Dönem bazlı mağaza analitik özeti başarıyla getirildi.",
        data=data,
    )


@router.get(
    "/analytics/back-shelf-impact",
    response_model=ApiResponse[BackShelfImpactResponse],
    summary="Arka Raftan Sergile ürünlerinin görüntülenme, sepet ve satış dönüşüm etkisini döndürür",
)
def get_back_shelf_impact_endpoint(
    date_range: AnalyticsDateRangeQuery = Depends(_parse_date_range),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[BackShelfImpactResponse]:
    data = get_back_shelf_impact_analytics(db, current_user=current_user, query=date_range)
    return ApiResponse[BackShelfImpactResponse](
        success=True,
        message="Arka raf performans raporu başarıyla getirildi.",
        data=data,
    )


@router.get(
    "/analytics/product-insights",
    response_model=PaginatedResponse[ProductInsightItem],
    summary="En çok satan, düşük dönüşümlü ve stok devir hızı kritik ürünleri sayfalı listeler",
)
def get_product_insights_endpoint(
    pagination: PaginationParams = Depends(),
    date_range: AnalyticsDateRangeQuery = Depends(_parse_date_range),
    insight_type: InsightFilterType = Query(
        default="all",
        description="İçgörü filtresi: all | top_selling | low_conversion | low_stock_runway",
    ),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProductInsightItem]:
    items, meta = get_product_insights(
        db,
        current_user=current_user,
        query=date_range,
        pagination=pagination,
        insight_type=insight_type,
    )
    message = (
        "Ürün performans ve stok devir hızı içgörüleri listelendi."
        if items
        else "Seçilen kriterlere uygun ürün içgörüsü bulunamadı."
    )
    return PaginatedResponse[ProductInsightItem](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@router.get(
    "/reports/orders.csv",
    summary="Esnafın seçilen tarih aralığındaki siparişlerini güvenli CSV olarak indirir",
)
def export_orders_csv_endpoint(
    date_range: AnalyticsDateRangeQuery = Depends(_parse_date_range),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    csv_text, filename = generate_orders_csv_content(
        db, current_user=current_user, query=date_range
    )
    return StreamingResponse(
        iter([csv_text.encode("utf-8")]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/reports/inventory.csv",
    summary="Esnafın güncel mağaza envanterini güvenli CSV olarak indirir",
)
def export_inventory_csv_endpoint(
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    csv_text, filename = generate_inventory_csv_content(db, current_user=current_user)
    return StreamingResponse(
        iter([csv_text.encode("utf-8")]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
