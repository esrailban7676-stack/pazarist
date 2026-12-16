"""Müşteri Sipariş Oluşturma, Takip ve İptal uç noktaları (`/api/v1/orders`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.commerce import OrderCreateRequest, OrderResponse, OrderStatus
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.services.order_service import (
    cancel_customer_order,
    create_order_from_cart,
    get_customer_order_detail,
    list_customer_orders,
)

router = APIRouter(prefix="/api/v1/orders", tags=["Siparişler"])


@router.post(
    "",
    response_model=ApiResponse[OrderResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Sepetteki ürünlerden atomik stok düşümü ile yeni sipariş oluşturur",
)
def create_order_endpoint(
    payload: OrderCreateRequest,
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[OrderResponse]:
    order = create_order_from_cart(db, current_user=current_user, payload=payload)
    message = (
        f"Siparişiniz başarıyla oluşturuldu. Mağazadan teslim alma kodunuz: {order.pickup_code}"
        if order.pickup_code
        else "Yerel teslimat siparişiniz başarıyla oluşturuldu."
    )
    return ApiResponse[OrderResponse](success=True, message=message, data=order)


@router.get(
    "/me",
    response_model=PaginatedResponse[OrderResponse],
    summary="Oturumdaki müşterinin kendi siparişlerini sayfalı olarak listeler",
)
def list_my_orders_endpoint(
    pagination: PaginationParams = Depends(),
    status_filter: OrderStatus | None = Query(
        default=None,
        alias="status",
        description="Sipariş durumuna göre filtrele",
    ),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OrderResponse]:
    items, meta = list_customer_orders(
        db,
        current_user=current_user,
        pagination=pagination,
        status_filter=status_filter,
    )
    message = (
        "Siparişleriniz başarıyla listelendi."
        if items
        else "Henüz bu kriterlere uygun bir siparişiniz bulunmuyor."
    )
    return PaginatedResponse[OrderResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@router.get(
    "/{order_id}",
    response_model=ApiResponse[OrderResponse],
    summary="Oturumdaki müşterinin belirli bir siparişinin detayını getirir",
)
def get_my_order_detail_endpoint(
    order_id: int = Path(..., ge=1, description="Görüntülenecek sipariş kimliği"),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[OrderResponse]:
    order = get_customer_order_detail(
        db, current_user=current_user, order_id=order_id
    )
    return ApiResponse[OrderResponse](
        success=True,
        message="Sipariş detayları başarıyla getirildi.",
        data=order,
    )


@router.patch(
    "/{order_id}/cancel",
    response_model=ApiResponse[OrderResponse],
    summary="Onay bekleyen ('beklemede') siparişi iptal eder ve stokları geri iade eder",
)
def cancel_my_order_endpoint(
    order_id: int = Path(..., ge=1, description="İptal edilecek sipariş kimliği"),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[OrderResponse]:
    order = cancel_customer_order(
        db, current_user=current_user, order_id=order_id
    )
    return ApiResponse[OrderResponse](
        success=True,
        message="Siparişiniz iptal edildi ve ürün stokları mağazaya geri iade edildi.",
        data=order,
    )
