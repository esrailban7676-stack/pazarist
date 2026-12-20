"""Yerel Tamir / Bakım / Tadilat Hizmetleri ve Randevu API uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse
from app.schemas.repair import (
    RepairAppointmentCreateRequest,
    RepairAppointmentResponse,
    RepairAppointmentStatus,
    RepairAppointmentStatusRequest,
    RepairServiceCreateRequest,
    RepairServiceResponse,
    RepairServiceUpdateRequest,
)
from app.services.repair_service import (
    create_repair_appointment,
    create_repair_service,
    delete_repair_service,
    list_customer_repair_appointments,
    list_merchant_repair_appointments,
    list_merchant_repair_services,
    list_public_repair_services,
    update_repair_appointment_status,
    update_repair_service,
)

merchant_repair_router = APIRouter(
    prefix="/api/v1/stores/me",
    tags=["Esnaf Tamir Hizmetleri"],
)

public_repair_router = APIRouter(
    prefix="/api/v1/repair-services",
    tags=["Yerel Tamir Rehberi"],
)

customer_appointments_router = APIRouter(
    prefix="/api/v1/repair-appointments",
    tags=["Tamir Randevularım"],
)


@merchant_repair_router.post(
    "/repair-services",
    response_model=ApiResponse[RepairServiceResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Esnaf mağazasına yeni tamir / bakım / tadilat hizmeti ekler",
)
def create_repair_service_endpoint(
    payload: RepairServiceCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("esnaf")),
) -> ApiResponse[RepairServiceResponse]:
    service = create_repair_service(db, current_user=current_user, payload=payload)
    return ApiResponse[RepairServiceResponse](
        success=True,
        message="Tamir / bakım hizmetiniz yerel usta rehberine eklendi.",
        data=service,
    )


@merchant_repair_router.get(
    "/repair-services",
    response_model=PaginatedResponse[RepairServiceResponse],
    summary="Esnafın kendi tamir / bakım hizmetlerini listeler",
)
def list_merchant_repair_services_endpoint(
    page: int = Query(default=1, ge=1, description="Sayfa numarası"),
    limit: int = Query(default=20, ge=1, le=50, description="Sayfa başına kayıt"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("esnaf")),
) -> PaginatedResponse[RepairServiceResponse]:
    items, pagination = list_merchant_repair_services(
        db, current_user=current_user, page=page, limit=limit
    )
    message = (
        "Tamir hizmetleriniz listelendi."
        if items
        else "Henüz tanımlanmış bir tamir / bakım hizmetiniz bulunmuyor."
    )
    return PaginatedResponse[RepairServiceResponse](
        success=True,
        message=message,
        items=items,
        pagination=pagination,
    )


@merchant_repair_router.patch(
    "/repair-services/{service_id}",
    response_model=ApiResponse[RepairServiceResponse],
    summary="Esnafın kendi tamir hizmetini günceller",
)
def update_repair_service_endpoint(
    service_id: int,
    payload: RepairServiceUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("esnaf")),
) -> ApiResponse[RepairServiceResponse]:
    service = update_repair_service(
        db, current_user=current_user, service_id=service_id, payload=payload
    )
    return ApiResponse[RepairServiceResponse](
        success=True,
        message="Tamir hizmetiniz güncellendi.",
        data=service,
    )


@merchant_repair_router.delete(
    "/repair-services/{service_id}",
    response_model=ApiResponse[dict[str, int]],
    summary="Esnafın kendi tamir hizmetini siler",
)
def delete_repair_service_endpoint(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("esnaf")),
) -> ApiResponse[dict[str, int]]:
    delete_repair_service(db, current_user=current_user, service_id=service_id)
    return ApiResponse[dict[str, int]](
        success=True,
        message="Tamir hizmeti başarıyla kaldırıldı.",
        data={"deleted_id": service_id},
    )


@merchant_repair_router.get(
    "/repair-appointments",
    response_model=PaginatedResponse[RepairAppointmentResponse],
    summary="Esnafın mağazasına gelen tamir randevularını listeler",
)
def list_merchant_repair_appointments_endpoint(
    status_filter: RepairAppointmentStatus | None = Query(
        default=None, alias="status", description="Randevu durum filtresi"
    ),
    page: int = Query(default=1, ge=1, description="Sayfa numarası"),
    limit: int = Query(default=20, ge=1, le=50, description="Sayfa başına kayıt"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("esnaf")),
) -> PaginatedResponse[RepairAppointmentResponse]:
    items, pagination = list_merchant_repair_appointments(
        db,
        current_user=current_user,
        status_filter=status_filter,
        page=page,
        limit=limit,
    )
    message = (
        "Gelen tamir randevularınız listelendi."
        if items
        else "Mağazanıza gelen tamir randevusu henüz bulunmuyor."
    )
    return PaginatedResponse[RepairAppointmentResponse](
        success=True,
        message=message,
        items=items,
        pagination=pagination,
    )


@merchant_repair_router.patch(
    "/repair-appointments/{appointment_id}/status",
    response_model=ApiResponse[RepairAppointmentResponse],
    summary="Esnafın tamir randevusunu onaylama, tamamlama veya iptal etme işlemi",
)
def update_repair_appointment_status_endpoint(
    appointment_id: int,
    payload: RepairAppointmentStatusRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("esnaf")),
) -> ApiResponse[RepairAppointmentResponse]:
    appointment = update_repair_appointment_status(
        db,
        current_user=current_user,
        appointment_id=appointment_id,
        payload=payload,
    )
    return ApiResponse[RepairAppointmentResponse](
        success=True,
        message=f"Tamir randevusu durumu '{appointment.status_label}' olarak güncellendi.",
        data=appointment,
    )


@public_repair_router.get(
    "",
    response_model=PaginatedResponse[RepairServiceResponse],
    summary="İl, ilçe, mahalle ve kategoriye göre yerel tamir ustalarını listeler",
)
def list_public_repair_services_endpoint(
    city: str | None = Query(default=None, max_length=60, description="İl"),
    district: str | None = Query(default=None, max_length=60, description="İlçe"),
    neighborhood: str | None = Query(default=None, max_length=60, description="Mahalle"),
    category_id: int | None = Query(default=None, ge=1, description="Kategori kimliği"),
    q: str | None = Query(default=None, max_length=100, description="Arama kelimesi"),
    page: int = Query(default=1, ge=1, description="Sayfa numarası"),
    limit: int = Query(default=20, ge=1, le=50, description="Sayfa başına kayıt"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[RepairServiceResponse]:
    items, pagination = list_public_repair_services(
        db,
        city=city,
        district=district,
        neighborhood=neighborhood,
        category_id=category_id,
        q=q,
        page=page,
        limit=limit,
    )
    message = (
        "Mahallenizdeki tamir ve bakım ustaları listelendi."
        if items
        else "Seçili filtrelerle eşleşen aktif bir tamir ustası bulunamadı."
    )
    return PaginatedResponse[RepairServiceResponse](
        success=True,
        message=message,
        items=items,
        pagination=pagination,
    )


@public_repair_router.post(
    "/{service_id}/appointments",
    response_model=ApiResponse[RepairAppointmentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Müşteri seçtiği yerel tamir ustasından randevu talep eder",
)
def create_repair_appointment_endpoint(
    service_id: int,
    payload: RepairAppointmentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> ApiResponse[RepairAppointmentResponse]:
    appointment = create_repair_appointment(
        db,
        current_user=current_user,
        service_id=service_id,
        payload=payload,
    )
    return ApiResponse[RepairAppointmentResponse](
        success=True,
        message="Tamir randevu talebiniz ustaya iletildi. Onaylandığında bildirim alacaksınız.",
        data=appointment,
    )


@customer_appointments_router.get(
    "/me",
    response_model=PaginatedResponse[RepairAppointmentResponse],
    summary="Müşterinin oluşturduğu tamir randevularını sayfalı listeler",
)
def list_my_repair_appointments_endpoint(
    page: int = Query(default=1, ge=1, description="Sayfa numarası"),
    limit: int = Query(default=20, ge=1, le=50, description="Sayfa başına kayıt"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("musteri")),
) -> PaginatedResponse[RepairAppointmentResponse]:
    items, pagination = list_customer_repair_appointments(
        db, current_user=current_user, page=page, limit=limit
    )
    message = (
        "Tamir randevularınız listelendi."
        if items
        else "Henüz oluşturduğunuz bir tamir randevusu bulunmuyor."
    )
    return PaginatedResponse[RepairAppointmentResponse](
        success=True,
        message=message,
        items=items,
        pagination=pagination,
    )
