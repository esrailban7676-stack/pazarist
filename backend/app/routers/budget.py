"""Kişisel Aylık Bütçe Yönetimi ve Tasarruf Raporu API uç noktaları (`/api/v1/budget`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.budget import (
    BudgetSavingsReportResponse,
    BudgetStatusResponse,
    BudgetUpsertRequest,
)
from app.schemas.common import ApiResponse
from app.services.budget_service import (
    get_my_budget_status,
    get_my_savings_report,
    upsert_my_budget,
)

router = APIRouter(prefix="/api/v1/budget", tags=["Kişisel Bütçe"])


@router.put(
    "/me",
    response_model=ApiResponse[BudgetStatusResponse],
    summary="Müşterinin aylık alışveriş bütçe limitini belirler veya günceller",
)
def upsert_my_budget_endpoint(
    payload: BudgetUpsertRequest,
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[BudgetStatusResponse]:
    status_data = upsert_my_budget(db, current_user=current_user, payload=payload)
    return ApiResponse[BudgetStatusResponse](
        success=True,
        message=f"{status_data.year_month} ayı alışveriş bütçeniz kaydedildi.",
        data=status_data,
    )


@router.get(
    "/me/status",
    response_model=ApiResponse[BudgetStatusResponse],
    summary="Aylık bütçe durumunu, kalan tutarı ve kategori harcama dağılımını getirir",
)
def get_my_budget_status_endpoint(
    month: str | None = Query(
        default=None,
        description="Sorgulanacak ay (YYYY-MM). Boş bırakılırsa geçerli ay kullanılır.",
    ),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[BudgetStatusResponse]:
    status_data = get_my_budget_status(db, current_user=current_user, year_month=month)
    return ApiResponse[BudgetStatusResponse](
        success=True,
        message=status_data.status_message,
        data=status_data,
    )


@router.get(
    "/me/savings-report",
    response_model=ApiResponse[BudgetSavingsReportResponse],
    summary="Son N ayın harcama ve dürtüsel alışveriş tasarruf raporunu döndürür",
)
def get_my_savings_report_endpoint(
    months: int = Query(
        default=6,
        ge=1,
        le=24,
        description="Karşılaştırılacak son ay sayısı (varsayılan 6, maks. 24)",
    ),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[BudgetSavingsReportResponse]:
    report = get_my_savings_report(db, current_user=current_user, months=months)
    return ApiResponse[BudgetSavingsReportResponse](
        success=True,
        message=report.supportive_summary,
        data=report,
    )
