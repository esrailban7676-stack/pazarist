"""İçerik şikâyet ve Admin moderasyon uç noktaları (`/api/v1/reports`, `/api/v1/admin/reports`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles, resolve_client_ip
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.security import (
    AdminContentReportResponse,
    ContentReportCreateRequest,
    ContentReportResolveRequest,
    ContentReportResponse,
    ReportStatus,
    ReportTargetType,
)
from app.services.report_service import (
    create_content_report,
    list_reports_for_admin,
    resolve_content_report_by_admin,
)

reports_router = APIRouter(prefix="/api/v1/reports", tags=["İçerik Şikâyetleri"])
admin_reports_router = APIRouter(
    prefix="/api/v1/admin/reports",
    tags=["Yönetim — İçerik Moderasyonu"],
)


@reports_router.post(
    "",
    response_model=ApiResponse[ContentReportResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Yanıltıcı ürün, uygunsuz yorum veya kural dışı mağaza bildirimi oluşturur",
)
def create_report_endpoint(
    payload: ContentReportCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ContentReportResponse]:
    report = create_content_report(
        db,
        reporter_user=current_user,
        payload=payload,
        client_ip=resolve_client_ip(request),
    )
    return ApiResponse[ContentReportResponse](
        success=True,
        message="Bildiriminiz alındı. Moderasyon ekibimiz en kısa sürede inceleyecektir.",
        data=report,
    )


@admin_reports_router.get(
    "",
    response_model=PaginatedResponse[AdminContentReportResponse],
    summary="Admin için içerik şikâyetlerini durum ve tür filtresiyle sayfalı listeler",
)
def admin_list_reports_endpoint(
    pagination: PaginationParams = Depends(),
    status_filter: ReportStatus | None = Query(
        default=None,
        alias="status",
        description="Durum filtresi (beklemede, onaylandi, reddedildi)",
    ),
    target_type: ReportTargetType | None = Query(
        default=None,
        description="Hedef tür filtresi (product, review, store)",
    ),
    _admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AdminContentReportResponse]:
    items, meta = list_reports_for_admin(
        db,
        pagination=pagination,
        status_filter=status_filter,
        target_type=target_type,
    )
    message = (
        "İçerik şikâyetleri başarıyla listelendi."
        if items
        else "Seçilen filtrelere uygun şikâyet kaydı bulunmuyor."
    )
    return PaginatedResponse[AdminContentReportResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@admin_reports_router.patch(
    "/{report_id}/resolve",
    response_model=ApiResponse[AdminContentReportResponse],
    summary="Admin tarafından içerik şikâyetini çözümler (içeriği pasife al veya reddet)",
)
def admin_resolve_report_endpoint(
    payload: ContentReportResolveRequest,
    request: Request,
    report_id: int = Path(..., ge=1, description="Çözümlenecek şikâyet kimliği"),
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[AdminContentReportResponse]:
    resolved = resolve_content_report_by_admin(
        db,
        report_id=report_id,
        admin_user=admin_user,
        payload=payload,
        client_ip=resolve_client_ip(request),
    )
    msg = (
        "Şikâyet onaylandı ve ilgili içerik yayından/vitrinden pasife alındı."
        if resolved.status == "onaylandi"
        else "Şikâyet incelenerek reddedildi."
    )
    return ApiResponse[AdminContentReportResponse](
        success=True,
        message=msg,
        data=resolved,
    )
