"""Platform Bildirim Merkezi uç noktaları (`/api/v1/notifications`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.engagement import (
    NotificationResponse,
    NotificationsReadAllResponse,
    UnreadNotificationCountResponse,
)
from app.services.notification_service import (
    get_unread_notification_count,
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)

router = APIRouter(prefix="/api/v1/notifications", tags=["Bildirimler"])


@router.get(
    "",
    response_model=PaginatedResponse[NotificationResponse],
    summary="Kullanıcının bildirimlerini sayfalı olarak listeler",
)
def list_notifications_endpoint(
    unread_only: bool = Query(default=False, description="Yalnızca okunmamış bildirimleri getir"),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[NotificationResponse]:
    items, meta = list_user_notifications(
        db,
        current_user=current_user,
        pagination=pagination,
        unread_only=unread_only,
    )
    message = (
        "Bildirimleriniz başarıyla listelendi."
        if items
        else (
            "Okunmamış bildiriminiz bulunmuyor."
            if unread_only
            else "Henüz bildiriminiz bulunmuyor."
        )
    )
    return PaginatedResponse[NotificationResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@router.get(
    "/unread-count",
    response_model=ApiResponse[UnreadNotificationCountResponse],
    summary="Okunmamış bildirim sayısını döndürür",
)
def unread_notification_count_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[UnreadNotificationCountResponse]:
    count = get_unread_notification_count(db, current_user=current_user)
    return ApiResponse[UnreadNotificationCountResponse](
        success=True,
        message="Okunmamış bildirim sayısı getirildi.",
        data=UnreadNotificationCountResponse(unread_count=count),
    )


@router.patch(
    "/read-all",
    response_model=ApiResponse[NotificationsReadAllResponse],
    summary="Kullanıcının tüm okunmamış bildirimlerini okundu işaretler",
)
def read_all_notifications_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[NotificationsReadAllResponse]:
    updated = mark_all_notifications_read(db, current_user=current_user)
    message = (
        f"{updated} adet bildirim okundu olarak işaretlendi."
        if updated > 0
        else "Okunmamış bildiriminiz bulunmuyordu."
    )
    return ApiResponse[NotificationsReadAllResponse](
        success=True,
        message=message,
        data=NotificationsReadAllResponse(updated_count=updated),
    )


@router.patch(
    "/{notification_id}/read",
    response_model=ApiResponse[NotificationResponse],
    summary="Tekil bildirimi okundu olarak işaretler",
)
def read_notification_endpoint(
    notification_id: int = Path(..., ge=1, description="Okundu işaretlenecek bildirim kimliği"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[NotificationResponse]:
    notif = mark_notification_read(
        db,
        current_user=current_user,
        notification_id=notification_id,
    )
    return ApiResponse[NotificationResponse](
        success=True,
        message="Bildirim okundu olarak işaretlendi.",
        data=notif,
    )
