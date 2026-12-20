"""Bilinçli Komşu Profili FastAPI yönlendiricisi."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.neighbor import NeighborProfileSummaryResponse
from app.services.neighbor_profile_service import get_neighbor_profile_summary

router = APIRouter(
    prefix="/api/v1/profile/me",
    tags=["Bilinçli Komşu Profili"],
)


@router.get(
    "/neighbor-summary",
    response_model=ApiResponse[NeighborProfileSummaryResponse],
    summary="Kullanıcının reklamsız, manipülasyonsuz Bilinçli Komşu Profili özetini döndürür",
)
def get_my_neighbor_summary_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[NeighborProfileSummaryResponse]:
    summary = get_neighbor_profile_summary(db, current_user=current_user)
    return ApiResponse[NeighborProfileSummaryResponse](
        success=True,
        message="Bilinçli Komşu Profili özetiniz hazırlandı.",
        data=summary,
    )
