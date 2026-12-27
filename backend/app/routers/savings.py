"""Tasarruf kumbarası uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.savings import SavingsGoalRequest, SavingsResponse
from app.services import savings_service as service

router = APIRouter(prefix="/api/v1/savings", tags=["Tasarruf Kumbarası"])


@router.get("", response_model=ApiResponse[SavingsResponse], summary="Kumbaram")
def get_savings_endpoint(
    user: User = Depends(require_roles("musteri")), db: Session = Depends(get_db)
) -> ApiResponse[SavingsResponse]:
    return ApiResponse[SavingsResponse](message="Kumbaranız getirildi.", data=service.get_savings(db, user=user))


@router.put("/goal", response_model=ApiResponse[SavingsResponse], summary="Tasarruf hedefi belirler")
def set_goal_endpoint(
    payload: SavingsGoalRequest,
    user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[SavingsResponse]:
    return ApiResponse[SavingsResponse](
        message="Hedefiniz kaydedildi.", data=service.set_savings_goal(db, user=user, payload=payload)
    )
