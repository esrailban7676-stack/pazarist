"""Şeffaf Fiyat Geçmişi, Sadakat Kuponları ve Arka Raf Fırsat Paketleri uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginationParams
from app.schemas.promotions import (
    BundleCreateRequest,
    BundleListResponse,
    BundleResponse,
    CartApplyCouponRequest,
    CartApplyCouponResponse,
    CouponCreateRequest,
    CouponListResponse,
    CouponResponse,
    ProductPriceHistoryResponse,
)
from app.services.promotions_service import (
    apply_coupon_to_cart,
    create_bundle_for_merchant,
    create_coupon_for_merchant,
    deactivate_merchant_bundle,
    deactivate_merchant_coupon,
    get_product_price_history,
    list_merchant_bundles,
    list_merchant_coupons,
    list_public_store_bundles,
)

public_price_history_router = APIRouter(
    prefix="/api/v1/products",
    tags=["Ürünler ve Dijital Vitrin"],
)

merchant_promotions_router = APIRouter(
    prefix="/api/v1/stores/me",
    tags=["Esnaf — Kuponlar ve Arka Raf Fırsat Paketleri"],
)

public_store_bundles_router = APIRouter(
    prefix="/api/v1/stores",
    tags=["Ürünler ve Dijital Vitrin"],
)

cart_promotions_router = APIRouter(
    prefix="/api/v1/cart",
    tags=["Sepet Yönetimi"],
)


# ---------------------------------------------------------------------------
# 1. Son 30 Gün Şeffaf Fiyat Geçmişi
# ---------------------------------------------------------------------------


@public_price_history_router.get(
    "/{product_id}/price-history",
    response_model=ApiResponse[ProductPriceHistoryResponse],
    summary="Ürünün son 30 günlük fiyat geçmişini, en düşük fiyatını ve sahte indirim denetimini getirir",
)
def get_product_price_history_endpoint(
    product_id: int = Path(..., ge=1, description="Ürün kimliği"),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductPriceHistoryResponse]:
    data = get_product_price_history(db, product_id=product_id)
    return ApiResponse[ProductPriceHistoryResponse](
        success=True,
        message="Ürünün son 30 günlük şeffaf fiyat geçmişi getirildi.",
        data=data,
    )


# ---------------------------------------------------------------------------
# 2. Esnaf Sadakat Kuponları
# ---------------------------------------------------------------------------


@merchant_promotions_router.post(
    "/coupons",
    response_model=ApiResponse[CouponResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Esnafın mağazası için yeni sadakat kuponu oluşturur",
)
def create_my_coupon_endpoint(
    payload: CouponCreateRequest,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[CouponResponse]:
    coupon = create_coupon_for_merchant(db, current_user=current_user, payload=payload)
    return ApiResponse[CouponResponse](
        success=True,
        message=f"'{coupon.code}' sadakat kuponu başarıyla oluşturuldu.",
        data=coupon,
    )


@merchant_promotions_router.get(
    "/coupons",
    response_model=CouponListResponse,
    summary="Esnafın mağazasına ait kuponları sayfalı olarak listeler",
)
def list_my_coupons_endpoint(
    pagination: PaginationParams = Depends(),
    active_only: bool | None = Query(
        default=None,
        description="True: yalnızca aktif kuponlar, False: yalnızca pasifler",
    ),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> CouponListResponse:
    items, meta = list_merchant_coupons(
        db,
        current_user=current_user,
        pagination=pagination,
        active_only=active_only,
    )
    message = (
        "Mağazanıza ait kuponlar listelendi."
        if items
        else "Mağazanızda henüz oluşturulmuş bir kupon bulunmuyor."
    )
    return CouponListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_promotions_router.patch(
    "/coupons/{coupon_id}/deactivate",
    response_model=ApiResponse[CouponResponse],
    summary="Esnafın mağazasına ait bir kuponu pasifleştirir",
)
def deactivate_my_coupon_endpoint(
    coupon_id: int = Path(..., ge=1, description="Pasifleştirilecek kupon kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[CouponResponse]:
    coupon = deactivate_merchant_coupon(db, current_user=current_user, coupon_id=coupon_id)
    return ApiResponse[CouponResponse](
        success=True,
        message=f"'{coupon.code}' kuponu pasifleştirildi.",
        data=coupon,
    )


# ---------------------------------------------------------------------------
# 3. Sepete Kupon Uygulama
# ---------------------------------------------------------------------------


@cart_promotions_router.post(
    "/apply-coupon",
    response_model=ApiResponse[CartApplyCouponResponse],
    summary="Sepetteki hedef mağaza tutarına sadakat kuponu uygular ve indirimi sunucu tarafında hesaplar",
)
def apply_coupon_endpoint(
    payload: CartApplyCouponRequest,
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[CartApplyCouponResponse]:
    result = apply_coupon_to_cart(db, current_user=current_user, payload=payload)
    return ApiResponse[CartApplyCouponResponse](
        success=True,
        message=result.message,
        data=result,
    )


# ---------------------------------------------------------------------------
# 4. Arka Raf Fırsat Paketleri (2–4 Ürün)
# ---------------------------------------------------------------------------


@merchant_promotions_router.post(
    "/bundles",
    response_model=ApiResponse[BundleResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Esnafın 2–4 ürünü birleştirerek Arka Raf Fırsat Paketi oluşturmasını sağlar",
)
def create_my_bundle_endpoint(
    payload: BundleCreateRequest,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[BundleResponse]:
    bundle = create_bundle_for_merchant(db, current_user=current_user, payload=payload)
    return ApiResponse[BundleResponse](
        success=True,
        message=f"'{bundle.title}' fırsat paketi başarıyla oluşturuldu.",
        data=bundle,
    )


@merchant_promotions_router.get(
    "/bundles",
    response_model=BundleListResponse,
    summary="Esnafın kendi mağazasındaki fırsat paketlerini sayfalı listeler",
)
def list_my_bundles_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> BundleListResponse:
    items, meta = list_merchant_bundles(
        db,
        current_user=current_user,
        pagination=pagination,
    )
    message = (
        "Mağazanıza ait fırsat paketleri listelendi."
        if items
        else "Mağazanızda henüz oluşturulmuş bir fırsat paketi bulunmuyor."
    )
    return BundleListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_promotions_router.patch(
    "/bundles/{bundle_id}/deactivate",
    response_model=ApiResponse[BundleResponse],
    summary="Esnafın kendi fırsat paketini pasifleştirir",
)
def deactivate_my_bundle_endpoint(
    bundle_id: int = Path(..., ge=1, description="Pasifleştirilecek fırsat paketi kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[BundleResponse]:
    bundle = deactivate_merchant_bundle(db, current_user=current_user, bundle_id=bundle_id)
    return ApiResponse[BundleResponse](
        success=True,
        message=f"'{bundle.title}' fırsat paketi pasifleştirildi.",
        data=bundle,
    )


@public_store_bundles_router.get(
    "/{slug}/bundles",
    response_model=BundleListResponse,
    summary="Mağazanın aktif Arka Raf Fırsat Paketlerini sayfalı ve canlı stok kontrolüyle listeler",
)
def list_public_store_bundles_endpoint(
    slug: str = Path(..., min_length=2, max_length=140, description="Mağaza slug'ı"),
    pagination: PaginationParams = Depends(),
    db: Session = Depends(get_db),
) -> BundleListResponse:
    items, meta = list_public_store_bundles(db, slug=slug, pagination=pagination)
    message = (
        "Mağazanın fırsat paketleri listelendi."
        if items
        else "Bu mağazada şu anda aktif fırsat paketi bulunmuyor."
    )
    return BundleListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )
