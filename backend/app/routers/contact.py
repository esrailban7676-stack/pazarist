"""İletişim formu (`/api/v1/contact`) ve yönetici mesaj kutusu (`/api/v1/admin/messages`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.security import contact_rate_limiter
from app.db.session import get_db
from app.models.engagement import ContactMessage
from app.models.user import User
from app.routers.auth import resolve_client_ip
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationMeta, PaginationParams
from app.schemas.contact import ContactCreateRequest, ContactMessageResponse

contact_router = APIRouter(prefix="/api/v1/contact", tags=["İletişim"])
admin_contact_router = APIRouter(prefix="/api/v1/admin/messages", tags=["Yönetim — Mesajlar"])


@contact_router.post(
    "",
    response_model=ApiResponse[None],
    status_code=status.HTTP_201_CREATED,
    summary="İletişim formundan mesaj gönderir",
)
def create_contact_message(
    payload: ContactCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    key = resolve_client_ip(request)
    retry_after = contact_rate_limiter.get_retry_after(key)
    if retry_after > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Çok fazla mesaj gönderdin. Yaklaşık {retry_after // 60 + 1} dakika sonra tekrar dene.",
            headers={"Retry-After": str(retry_after)},
        )
    contact_rate_limiter.record_failure(key)
    db.add(
        ContactMessage(
            full_name=payload.full_name,
            email=str(payload.email).lower(),
            message=payload.message,
        )
    )
    db.commit()
    return ApiResponse[None](success=True, message="Mesajın bize ulaştı, teşekkürler.", data=None)


@admin_contact_router.get(
    "",
    response_model=PaginatedResponse[ContactMessageResponse],
    summary="Gelen mesajları listeler (önce okunmayanlar)",
)
def list_contact_messages(
    pagination: PaginationParams = Depends(),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ContactMessageResponse]:
    total = int(db.scalar(select(func.count(ContactMessage.id))) or 0)
    rows = db.scalars(
        select(ContactMessage)
        .order_by(ContactMessage.is_read.asc(), ContactMessage.created_at.desc(), ContactMessage.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()
    return PaginatedResponse[ContactMessageResponse](
        success=True,
        message="Mesajlar getirildi." if rows else "Henüz mesaj yok.",
        items=[ContactMessageResponse.model_validate(row) for row in rows],
        pagination=PaginationMeta.from_query(
            page=pagination.page, limit=pagination.limit, total_items=total
        ),
    )


@admin_contact_router.patch(
    "/{message_id}/read",
    response_model=ApiResponse[ContactMessageResponse],
    summary="Mesajı okundu olarak işaretler",
)
def mark_contact_message_read(
    message_id: int = Path(..., ge=1),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[ContactMessageResponse]:
    row = db.get(ContactMessage, message_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mesaj bulunamadı.")
    row.is_read = True
    db.commit()
    return ApiResponse[ContactMessageResponse](
        success=True, message="Mesaj okundu olarak işaretlendi.", data=ContactMessageResponse.model_validate(row)
    )
