"""Sistem sağlık kontrolü uç noktası (GET /api/v1/health)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.common import ApiResponse, HealthData

router = APIRouter(prefix="/api/v1", tags=["Sistem Sağlığı"])


@router.get(
    "/health",
    response_model=ApiResponse[HealthData],
    summary="API ve veritabanı sağlık durumunu kontrol eder",
)
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[HealthData]:
    """Veritabanı bağlantısını parametreli `SELECT 1` sorgusu ile doğrular."""
    try:
        db.execute(text("SELECT 1")).scalar_one()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Veritabanı bağlantısı kurulamadı. MySQL/MariaDB servisinin çalıştığını kontrol et.",
        ) from exc

    return ApiResponse[HealthData](
        success=True,
        message="Pazarist servisi ve veritabanı bağlantısı sağlıklı çalışıyor.",
        data=HealthData(
            status="ok",
            app_name=settings.app_name,
            environment="ok" if settings.app_env == "production" else settings.app_env,
            database="connected",
            timestamp=datetime.now(timezone.utc),
        ),
    )
