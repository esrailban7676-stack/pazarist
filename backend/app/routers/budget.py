"""Kişisel Aylık Bütçe Yönetimi ve Tasarruf Raporu uç noktaları (`/api/v1/budget`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.budget import (
    BudgetStatusResponse,
    BudgetUpsertRequest,
    BudgetUpsertResponse,
    SavingsReportResponse,
)
from app.schemas.common import ApiResponse
from app.services.budget_service import (
    get_budget_status,
    get_savings_report,
    upsert_user_budget,
)
from app.utils.money import format_tl

router = APIRouter(prefix="/api/v1/budget", tags=["Kişisel Bütçe ve Tasarruf"])


@router.put(
    "/me",
    response_model=ApiResponse[BudgetUpsertResponse],
    summary="Müşterinin aylık alışveriş bütçe limitini belirler veya günceller",
)
def upsert_my_budget_endpoint(
    payload: BudgetUpsertRequest,
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[BudgetUpsertResponse]:
    saved = upsert_user_budget(db, current_user=current_user, payload=payload)
    return ApiResponse[BudgetUpsertResponse](
        success=True,
        message=(
            f"{saved.year_month} ayı için {format_tl(saved.monthly_limit)} bütçe hedefin kaydedildi."
        ),
        data=saved,
    )


@router.get(
    "/me/status",
    response_model=ApiResponse[BudgetStatusResponse],
    summary="Belirtilen ay için toplam harcama, kalan bütçe ve kategori dağılımını getirir",
)
def get_my_budget_status_endpoint(
    month: str | None = Query(
        default=None,
        description="Sorgulanacak ay (YYYY-MM). Boş bırakılırsa içinde bulunulan ay kullanılır.",
    ),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[BudgetStatusResponse]:
    budget_status = get_budget_status(db, current_user=current_user, month=month)
    return ApiResponse[BudgetStatusResponse](
        success=True,
        message=budget_status.status_message,
        data=budget_status,
    )


@router.get(
    "/me/savings-report",
    response_model=ApiResponse[SavingsReportResponse],
    summary="Son N ayın aylık harcama ve 72 Saat Bekleme Listesi tasarruf karşılaştırmasını döndürür",
)
def get_my_savings_report_endpoint(
    months: int = Query(
        default=6,
        ge=1,
        le=24,
        description="Raporlanacak son ay sayısı (varsayılan 6, maks. 24)",
    ),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[SavingsReportResponse]:
    report = get_savings_report(db, current_user=current_user, months=months)
    return ApiResponse[SavingsReportResponse](
        success=True,
        message=report.supportive_message,
        data=report,
    )
