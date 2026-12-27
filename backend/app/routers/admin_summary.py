"""Yönetici özet sayıları (`/api/v1/admin/summary`)."""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.catalog import Product
from app.models.commerce import Order
from app.models.engagement import ContactMessage
from app.models.store import Store
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.contact import AdminSummaryResponse

router = APIRouter(prefix="/api/v1/admin", tags=["Yönetim — Özet"])


@router.get(
    "/summary",
    response_model=ApiResponse[AdminSummaryResponse],
    summary="Kullanıcı, dükkân, ürün ve sipariş sayılarını döndürür",
)
def get_admin_summary(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[AdminSummaryResponse]:
    def count(column, *where) -> int:
        return int(db.scalar(select(func.count(column)).where(*where)) or 0)

    revenue = db.scalar(select(func.sum(Order.total_amount)).where(Order.status == "tamamlandi"))
    return ApiResponse[AdminSummaryResponse](
        success=True,
        message="Özet getirildi.",
        data=AdminSummaryResponse(
            customer_count=count(User.id, User.role == "musteri"),
            merchant_count=count(User.id, User.role == "esnaf"),
            live_store_count=count(
                Store.id, Store.verification_status == "onaylandi", Store.is_published.is_(True)
            ),
            pending_store_count=count(Store.id, Store.verification_status == "beklemede"),
            product_count=count(
                Product.id,
                Product.is_deleted.is_(False),
                Product.visibility_status.in_(("vitrin", "arka_raf")),
            ),
            order_count=count(Order.id),
            completed_revenue=Decimal(revenue or 0).quantize(Decimal("0.01")),
            unread_message_count=count(ContactMessage.id, ContactMessage.is_read.is_(False)),
        ),
    )
