"""Yerel Esnaf Mağaza Profili ve Herkese Açık Dijital Vitrin uç noktaları (`/api/v1/stores`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.commerce import OrderResponse, OrderStatus, OrderStatusUpdateRequest
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.store import (
    QrFormat,
    QrMode,
    QrPosterQuery,
    QrSource,
    QrTarget,
    StoreAnalyticsResponse,
    StoreSalesResponse,
    StoreCreateRequest,
    StoreDetailResponse,
    StorePublicResponse,
    StoreUpdateRequest,
    StoreVisibilityUpdateRequest,
)
from app.services.order_service import list_merchant_orders, update_merchant_order_status
from app.services.store_service import (
    create_store_for_merchant,
    generate_merchant_qr_poster,
    get_merchant_store,
    get_merchant_sales,
    get_merchant_store_analytics,
    get_public_store_by_slug,
    list_public_stores,
    update_merchant_store,
    update_merchant_store_visibility,
    update_store_by_id_for_merchant,
    update_store_visibility_by_id,
)

router = APIRouter(prefix="/api/v1/stores", tags=["Mağazalar ve Dijital Vitrin"])


@router.post(
    "",
    response_model=ApiResponse[StoreDetailResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Esnaf için yeni yerel mağaza ve dijital vitrin profili oluşturur",
)
def create_store_endpoint(
    payload: StoreCreateRequest,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[StoreDetailResponse]:
    store = create_store_for_merchant(db, current_user=current_user, payload=payload)
    return ApiResponse[StoreDetailResponse](
        success=True,
        message=(
            "Mağazanız başarıyla oluşturuldu ve yönetici doğrulamasına gönderildi. "
            "Onay sonrası dijital vitrininiz yayına alınacaktır."
        ),
        data=store,
    )


@router.get(
    "",
    response_model=PaginatedResponse[StorePublicResponse],
    summary="Herkese açık yayındaki yerel mağazaları zorunlu sayfalama ile listeler",
)
def list_public_stores_endpoint(
    pagination: PaginationParams = Depends(),
    verified_only: bool = Query(
        default=True,
        description="Yalnızca doğrulanmış yerel esnaf mağazalarını listeler",
    ),
    city: str | None = Query(default=None, min_length=2, max_length=60, description="İl filtresi"),
    district: str | None = Query(
        default=None, min_length=2, max_length=60, description="İlçe filtresi"
    ),
    offers_pickup: bool | None = Query(
        default=None, description="Mağazadan gel-al seçeneği filtresi"
    ),
    offers_local_delivery: bool | None = Query(
        default=None, description="Yerel teslimat seçeneği filtresi"
    ),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StorePublicResponse]:
    items, meta = list_public_stores(
        db,
        pagination=pagination,
        verified_only=verified_only,
        city=city,
        district=district,
        offers_pickup=offers_pickup,
        offers_local_delivery=offers_local_delivery,
    )
    message = (
        "Yayındaki yerel esnaf mağazaları başarıyla listelendi."
        if items
        else "Seçilen filtrelere uygun yayında mağaza bulunamadı."
    )
    return PaginatedResponse[StorePublicResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@router.get(
    "/me",
    response_model=ApiResponse[StoreDetailResponse],
    summary="Oturumdaki esnafın kendi mağaza profilini getirir",
)
def get_my_store_endpoint(
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[StoreDetailResponse]:
    store = get_merchant_store(db, current_user=current_user)
    return ApiResponse[StoreDetailResponse](
        success=True,
        message="Mağaza profiliniz başarıyla getirildi.",
        data=store,
    )


@router.patch(
    "/me",
    response_model=ApiResponse[StoreDetailResponse],
    summary="Oturumdaki esnafın kendi mağaza profilini günceller",
)
def update_my_store_endpoint(
    payload: StoreUpdateRequest,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[StoreDetailResponse]:
    store, resubmitted = update_merchant_store(
        db, current_user=current_user, payload=payload
    )
    message = (
        "Mağaza bilgileriniz güncellendi ve yeniden yönetici doğrulamasına gönderildi."
        if resubmitted
        else "Mağaza bilgileriniz başarıyla güncellendi."
    )
    return ApiResponse[StoreDetailResponse](
        success=True,
        message=message,
        data=store,
    )


@router.patch(
    "/me/visibility",
    response_model=ApiResponse[StoreDetailResponse],
    summary="Esnafın dijital vitrinini yayına alır veya geçici kapalı moda çeker",
)
def update_my_store_visibility_endpoint(
    payload: StoreVisibilityUpdateRequest,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[StoreDetailResponse]:
    store = update_merchant_store_visibility(
        db, current_user=current_user, is_published=payload.is_published
    )
    message = (
        "Dijital vitrininiz başarıyla yayına alındı."
        if store.is_published
        else "Dijital vitrininiz geçici olarak kapalı moda alındı."
    )
    return ApiResponse[StoreDetailResponse](
        success=True,
        message=message,
        data=store,
    )


@router.get(
    "/me/sales",
    response_model=ApiResponse[StoreSalesResponse],
    summary="Esnafın son 14 günlük satışını ve en çok satan ürünlerini döndürür",
)
def get_my_store_sales_endpoint(
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[StoreSalesResponse]:
    return ApiResponse[StoreSalesResponse](
        success=True,
        message="Satış özeti getirildi.",
        data=get_merchant_sales(db, current_user=current_user),
    )


@router.get(
    "/me/analytics",
    response_model=ApiResponse[StoreAnalyticsResponse],
    summary="Esnafın kendi mağazası için temel vitrin analitik özetini döndürür",
)
def get_my_store_analytics_endpoint(
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[StoreAnalyticsResponse]:
    analytics = get_merchant_store_analytics(db, current_user=current_user)
    return ApiResponse[StoreAnalyticsResponse](
        success=True,
        message="Mağaza analitik özeti başarıyla getirildi.",
        data=analytics,
    )


@router.get(
    "/me/qr-poster",
    summary="Esnafın mağazası veya arka rafı için yazdırılabilir PNG/SVG QR kod afişi üretir",
)
def get_my_store_qr_poster_endpoint(
    request: Request,
    target: QrTarget = Query(default="vitrin", description="QR hedefi: vitrin veya arka_raf"),
    file_format: QrFormat = Query(default="png", alias="format", description="Çıktı formatı: png veya svg"),
    mode: QrMode = Query(default="poster", description="Görünüm modu: poster veya qr"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> Response:
    validated = QrPosterQuery(target=target, format=file_format, mode=mode)
    base_url = str(request.base_url).rstrip("/")
    content, media_type, filename = generate_merchant_qr_poster(
        db,
        current_user=current_user,
        query=validated,
        base_url=base_url,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get(
    "/me/orders",
    response_model=PaginatedResponse[OrderResponse],
    summary="Esnafın kendi mağazasına gelen siparişleri duruma göre filtreli ve sayfalı listeler",
)
def list_my_store_orders_endpoint(
    pagination: PaginationParams = Depends(),
    status_filter: OrderStatus | None = Query(
        default=None,
        alias="status",
        description="Sipariş durumuna göre filtrele",
    ),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OrderResponse]:
    items, meta = list_merchant_orders(
        db,
        current_user=current_user,
        pagination=pagination,
        status_filter=status_filter,
    )
    message = (
        "Mağaza siparişleriniz başarıyla listelendi."
        if items
        else "Seçilen kriterlere uygun mağaza siparişi bulunmuyor."
    )
    return PaginatedResponse[OrderResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@router.patch(
    "/me/orders/{order_id}/status",
    response_model=ApiResponse[OrderResponse],
    summary="Esnafın kendi mağazasına ait siparişin durumunu günceller (iptalde stokları iade eder)",
)
def update_my_store_order_status_endpoint(
    payload: OrderStatusUpdateRequest,
    order_id: int = Path(..., ge=1, description="Güncellenecek sipariş kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[OrderResponse]:
    order = update_merchant_order_status(
        db,
        current_user=current_user,
        order_id=order_id,
        payload=payload,
    )
    message = (
        "Sipariş iptal edildi ve ürün stokları mağazaya geri iade edildi."
        if order.status == "iptal"
        else f"Sipariş durumu '{order.status_label}' olarak güncellendi."
    )
    return ApiResponse[OrderResponse](
        success=True,
        message=message,
        data=order,
    )


@router.patch(
    "/{store_id}",
    response_model=ApiResponse[StoreDetailResponse],
    summary="Mağaza ID'si ile güncelleme (sunucu tarafı sahiplik / IDOR korumalı)",
)
def update_store_by_id_endpoint(
    payload: StoreUpdateRequest,
    store_id: int = Path(..., ge=1, description="Güncellenecek mağaza kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[StoreDetailResponse]:
    store, resubmitted = update_store_by_id_for_merchant(
        db, store_id=store_id, current_user=current_user, payload=payload
    )
    message = (
        "Mağaza bilgileriniz güncellendi ve yeniden yönetici doğrulamasına gönderildi."
        if resubmitted
        else "Mağaza bilgileriniz başarıyla güncellendi."
    )
    return ApiResponse[StoreDetailResponse](
        success=True,
        message=message,
        data=store,
    )


@router.patch(
    "/{store_id}/visibility",
    response_model=ApiResponse[StoreDetailResponse],
    summary="Mağaza ID'si ile vitrin görünürlüğü güncelleme (sunucu tarafı sahiplik / IDOR korumalı)",
)
def update_store_visibility_by_id_endpoint(
    payload: StoreVisibilityUpdateRequest,
    store_id: int = Path(..., ge=1, description="Güncellenecek mağaza kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[StoreDetailResponse]:
    store = update_store_visibility_by_id(
        db,
        store_id=store_id,
        current_user=current_user,
        is_published=payload.is_published,
    )
    message = (
        "Dijital vitrininiz başarıyla yayına alındı."
        if store.is_published
        else "Dijital vitrininiz geçici olarak kapalı moda alındı."
    )
    return ApiResponse[StoreDetailResponse](
        success=True,
        message=message,
        data=store,
    )


@router.get(
    "/{slug}",
    response_model=ApiResponse[StorePublicResponse],
    summary="Benzersiz URL slug ile herkese açık mağaza vitrin özetini döndürür",
)
def get_public_store_by_slug_endpoint(
    slug: str = Path(
        ...,
        min_length=2,
        max_length=160,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        description="Mağaza URL slug değeri",
    ),
    src: QrSource | None = Query(
        default=None,
        description="Gizlilik dostu QR ziyaret kaynağı (qr_vitrin veya qr_arka_raf)",
    ),
    db: Session = Depends(get_db),
) -> ApiResponse[StorePublicResponse]:
    store = get_public_store_by_slug(db, slug=slug, qr_source=src)
    return ApiResponse[StorePublicResponse](
        success=True,
        message="Mağaza vitrin bilgileri başarıyla getirildi.",
        data=store,
    )
