"""Müşteri Sepet Yönetimi uç noktaları (`/api/v1/cart`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.commerce import CartItemAddRequest, CartItemUpdateRequest, CartResponse
from app.schemas.common import ApiResponse
from app.services.cart_service import (
    add_cart_item,
    delete_cart_item,
    get_cart,
    update_cart_item,
)

router = APIRouter(prefix="/api/v1/cart", tags=["Sepet Yönetimi"])


@router.get(
    "",
    response_model=ApiResponse[CartResponse],
    summary="Oturumdaki müşterinin sepetini mağaza bazında gruplu ve güncel stok/fiyat kontrolüyle getirir",
)
def get_my_cart_endpoint(
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[CartResponse]:
    cart_data = get_cart(db, current_user=current_user)
    message = (
        "Sepetiniz başarıyla getirildi."
        if cart_data.total_items > 0
        else "Sepetiniz şu anda boş."
    )
    return ApiResponse[CartResponse](success=True, message=message, data=cart_data)


@router.post(
    "/items",
    response_model=ApiResponse[CartResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Sepete yeni ürün ekler veya mevcut ürün adedini artırır",
)
def add_cart_item_endpoint(
    payload: CartItemAddRequest,
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[CartResponse]:
    cart_data = add_cart_item(db, current_user=current_user, payload=payload)
    message = (
        "Ürün sepetinize eklendi. Bu ürün 72 Saat Bekleme Listenizde bulunduğu için bilgilendirme eklendi."
        if cart_data.cooling_off_notice is not None
        and cart_data.cooling_off_notice.product_id == payload.product_id
        else "Ürün sepetinize başarıyla eklendi."
    )
    return ApiResponse[CartResponse](success=True, message=message, data=cart_data)


@router.patch(
    "/items/{item_id}",
    response_model=ApiResponse[CartResponse],
    summary="Sepetteki bir ürün kaleminin adedini günceller",
)
def update_cart_item_endpoint(
    payload: CartItemUpdateRequest,
    item_id: int = Path(..., ge=1, description="Güncellenecek sepet kalemi kimliği"),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[CartResponse]:
    cart_data = update_cart_item(
        db,
        current_user=current_user,
        item_id=item_id,
        payload=payload,
    )
    return ApiResponse[CartResponse](
        success=True,
        message="Sepet kalemi adedi başarıyla güncellendi.",
        data=cart_data,
    )


@router.delete(
    "/items/{item_id}",
    response_model=ApiResponse[CartResponse],
    summary="Sepetten bir ürün kalemini kaldırır",
)
def delete_cart_item_endpoint(
    item_id: int = Path(..., ge=1, description="Silinecek sepet kalemi kimliği"),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[CartResponse]:
    cart_data = delete_cart_item(db, current_user=current_user, item_id=item_id)
    return ApiResponse[CartResponse](
        success=True,
        message="Ürün sepetinizden kaldırıldı.",
        data=cart_data,
    )
