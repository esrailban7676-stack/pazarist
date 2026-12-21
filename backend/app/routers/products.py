"""Ürün Kataloğu CRUD, Görünürlük, Stok Takibi ve Görsel Yükleme uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Path, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.catalog import (
    ProductCreateRequest,
    ProductImageResponse,
    ProductListResponse,
    ProductResponse,
    ProductStockUpdateRequest,
    ProductUpdateRequest,
    ProductVisibilityUpdateRequest,
    PublicVisibilityFilter,
    VisibilityStatus,
)
from app.schemas.common import ApiResponse, PaginationParams
from app.services.product_service import (
    confirm_merchant_product_price,
    create_product_for_merchant,
    delete_product_image_for_merchant,
    get_merchant_product_detail,
    get_public_product_by_id,
    list_merchant_low_stock_products,
    list_merchant_products,
    list_merchant_stale_price_products,
    list_public_store_products,
    set_product_cover_image_for_merchant,
    soft_delete_merchant_product,
    update_merchant_product,
    update_merchant_product_stock,
    update_merchant_product_visibility,
    upload_product_image_for_merchant,
)

merchant_products_router = APIRouter(
    prefix="/api/v1/stores/me/products",
    tags=["Esnaf — Ürün, Stok ve Görsel Yönetimi"],
)

public_store_products_router = APIRouter(
    prefix="/api/v1/stores",
    tags=["Ürünler ve Dijital Vitrin"],
)

public_products_router = APIRouter(
    prefix="/api/v1/products",
    tags=["Ürünler ve Dijital Vitrin"],
)


# ---------------------------------------------------------------------------
# Esnaf Ürün CRUD, Görünürlük, Stok ve Görsel Uç Noktaları
# ---------------------------------------------------------------------------


@merchant_products_router.post(
    "",
    response_model=ApiResponse[ProductResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Esnafın mağazasına yeni ürün ekler (Ana Vitrin, Arka Raf veya Taslak)",
)
def create_my_product_endpoint(
    payload: ProductCreateRequest,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductResponse]:
    product = create_product_for_merchant(db, current_user=current_user, payload=payload)
    return ApiResponse[ProductResponse](
        success=True,
        message="Ürününüz başarıyla eklendi.",
        data=product,
    )


@merchant_products_router.get(
    "",
    response_model=ProductListResponse,
    summary="Esnafın kendi mağazasındaki ürünleri zorunlu sayfalama ile listeler",
)
def list_my_products_endpoint(
    pagination: PaginationParams = Depends(),
    visibility_status: VisibilityStatus | None = Query(
        default=None,
        description="Görünürlük filtresi: vitrin | arka_raf | taslak | pasif",
    ),
    category_id: int | None = Query(default=None, ge=1, description="Kategori kimliği filtresi"),
    in_stock_only: bool | None = Query(
        default=None, description="True: yalnızca stokta olanlar, False: yalnızca tükenenler"
    ),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    items, meta = list_merchant_products(
        db,
        current_user=current_user,
        pagination=pagination,
        visibility_status=visibility_status,
        category_id=category_id,
        in_stock_only=in_stock_only,
    )
    message = (
        "Mağazanıza ait ürünler başarıyla listelendi."
        if items
        else "Seçilen filtrelere uygun ürün bulunamadı."
    )
    return ProductListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_products_router.get(
    "/stale-prices",
    response_model=ProductListResponse,
    summary="Fiyatı 'kontrol_edilmeli' veya 'eski' durumundaki ürünleri sayfalı listeler",
)
def list_my_stale_price_products_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    items, meta = list_merchant_stale_price_products(
        db, current_user=current_user, pagination=pagination
    )
    message = (
        "Fiyat güncellemesi veya doğrulaması gereken ürünler listelendi."
        if items
        else "Tüm ürünlerinizin fiyatları güncel durumda."
    )
    return ProductListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_products_router.post(
    "/{product_id}/confirm-price",
    response_model=ApiResponse[ProductResponse],
    summary="Fiyatı değiştirmeden 'Fiyat hâlâ doğru' onayıyla güncellik tarihini yeniler",
)
def confirm_my_product_price_endpoint(
    product_id: int,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductResponse]:
    product = confirm_merchant_product_price(
        db, current_user=current_user, product_id=product_id
    )
    return ApiResponse[ProductResponse](
        success=True,
        message="Ürün fiyatının güncelliği onaylandı.",
        data=product,
    )


@merchant_products_router.get(
    "/low-stock",
    response_model=ProductListResponse,
    summary="Kritik stok seviyesine düşen veya tükenen (stok=0) ürünleri listeler",
)
def list_my_low_stock_products_endpoint(
    pagination: PaginationParams = Depends(),
    include_drafts: bool = Query(
        default=True,
        description="Taslak ve pasif ürünleri de kritik stok listesine dahil et",
    ),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    items, meta = list_merchant_low_stock_products(
        db,
        current_user=current_user,
        pagination=pagination,
        include_drafts=include_drafts,
    )
    message = (
        "Kritik stok seviyesindeki veya tükenen ürünleriniz listelendi."
        if items
        else "Harika! Şu anda kritik stok seviyesinde veya tükenen ürününüz bulunmuyor."
    )
    return ProductListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_products_router.get(
    "/stale-prices",
    response_model=ProductListResponse,
    summary="Fiyatı 'kontrol_edilmeli' veya 'eski' durumundaki ürünleri sayfalı listeler",
)
def list_my_stale_price_products_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    items, meta = list_merchant_stale_price_products(
        db, current_user=current_user, pagination=pagination
    )
    message = (
        "Fiyat güncellemesi veya doğrulaması gereken ürünler listelendi."
        if items
        else "Tüm ürünlerinizin fiyatları güncel durumda."
    )
    return ProductListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_products_router.post(
    "/{product_id}/confirm-price",
    response_model=ApiResponse[ProductResponse],
    summary="Fiyatı değiştirmeden 'Fiyat hâlâ doğru' onayıyla güncellik tarihini yeniler",
)
def confirm_my_product_price_endpoint(
    product_id: int,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductResponse]:
    product = confirm_merchant_product_price(
        db, current_user=current_user, product_id=product_id
    )
    return ApiResponse[ProductResponse](
        success=True,
        message="Ürün fiyatının güncelliği onaylandı.",
        data=product,
    )


@merchant_products_router.get(
    "/{product_id}",
    response_model=ApiResponse[ProductResponse],
    summary="Esnafın kendi ürün detayını sahiplik doğrulamasıyla getirir",
)
def get_my_product_detail_endpoint(
    product_id: int = Path(..., ge=1, description="Ürün kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductResponse]:
    product = get_merchant_product_detail(
        db, current_user=current_user, product_id=product_id
    )
    return ApiResponse[ProductResponse](
        success=True,
        message="Ürün detayları başarıyla getirildi.",
        data=product,
    )


@merchant_products_router.patch(
    "/{product_id}",
    response_model=ApiResponse[ProductResponse],
    summary="Esnafın kendi ürününü sahiplik doğrulamasıyla (IDOR korumalı) günceller",
)
def update_my_product_endpoint(
    payload: ProductUpdateRequest,
    product_id: int = Path(..., ge=1, description="Güncellenecek ürün kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductResponse]:
    product = update_merchant_product(
        db, current_user=current_user, product_id=product_id, payload=payload
    )
    return ApiResponse[ProductResponse](
        success=True,
        message="Ürün bilgileri başarıyla güncellendi.",
        data=product,
    )


@merchant_products_router.delete(
    "/{product_id}",
    response_model=ApiResponse[dict[str, int | str]],
    summary="Esnafın kendi ürününü güvenli biçimde (soft-delete) siler",
)
def delete_my_product_endpoint(
    product_id: int = Path(..., ge=1, description="Silinecek ürün kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, int | str]]:
    result = soft_delete_merchant_product(
        db, current_user=current_user, product_id=product_id
    )
    return ApiResponse[dict[str, int | str]](
        success=True,
        message="Ürün güvenli biçimde kaldırıldı.",
        data=result,
    )


@merchant_products_router.patch(
    "/{product_id}/visibility",
    response_model=ApiResponse[ProductResponse],
    summary="Ürünü tek tıkla Ana Vitrin ↔ Arka Raftan Sergile ↔ Taslak arasında taşır",
)
def update_my_product_visibility_endpoint(
    payload: ProductVisibilityUpdateRequest,
    product_id: int = Path(..., ge=1, description="Görünürlüğü güncellenecek ürün kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductResponse]:
    product = update_merchant_product_visibility(
        db, current_user=current_user, product_id=product_id, payload=payload
    )
    status_messages = {
        "vitrin": "Ürün başarıyla 'Ana Vitrin' alanına taşındı.",
        "arka_raf": "Ürün başarıyla 'Arka Raftan Sergile' alanına taşındı.",
        "taslak": "Ürün taslak durumuna alındı.",
        "pasif": "Ürün pasife alındı.",
    }
    return ApiResponse[ProductResponse](
        success=True,
        message=status_messages.get(
            product.visibility_status, "Ürün görünürlük durumu güncellendi."
        ),
        data=product,
    )


@merchant_products_router.patch(
    "/{product_id}/stock",
    response_model=ApiResponse[ProductResponse],
    summary="Gerçek zamanlı stok artırma/azaltma veya doğrudan değer atama (negatif stok engelli)",
)
def update_my_product_stock_endpoint(
    payload: ProductStockUpdateRequest,
    product_id: int = Path(..., ge=1, description="Stoğu güncellenecek ürün kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductResponse]:
    product = update_merchant_product_stock(
        db, current_user=current_user, product_id=product_id, payload=payload
    )
    if product.is_out_of_stock:
        message = "Stok güncellendi. Ürün stoğu tükendi olarak işaretlendi."
    elif product.is_low_stock:
        message = (
            f"Stok güncellendi. Dikkat: Ürün kritik stok seviyesinde ({product.stock_quantity} adet)."
        )
    else:
        message = f"Ürün stoğu {product.stock_quantity} adet olarak başarıyla güncellendi."

    return ApiResponse[ProductResponse](
        success=True,
        message=message,
        data=product,
    )


@merchant_products_router.post(
    "/{product_id}/images",
    response_model=ApiResponse[ProductImageResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Ürüne güvenli WebP görsel yükler (magic bytes, <=5 MB, EXIF temizleme, maks. 5 görsel)",
)
async def upload_my_product_image_endpoint(
    product_id: int = Path(..., ge=1, description="Görsel eklenecek ürün kimliği"),
    file: UploadFile = File(..., description="Yüklenecek ürün görseli (JPEG, PNG veya WebP, maks. 5 MB)"),
    alt_text: str | None = Form(
        default=None,
        description="Erişilebilirlik için görsel açıklaması (boş bırakılırsa ürün adı kullanılır)",
    ),
    is_cover: bool = Form(default=False, description="Bu görseli kapak görseli olarak seç"),
    display_order: int | None = Form(default=None, description="Görsel görüntüleme sırası (0-100)"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductImageResponse]:
    image = await upload_product_image_for_merchant(
        db,
        current_user=current_user,
        product_id=product_id,
        upload_file=file,
        alt_text=alt_text,
        is_cover=is_cover,
        display_order=display_order,
    )
    return ApiResponse[ProductImageResponse](
        success=True,
        message="Ürün görseli güvenli biçimde işlenip WebP formatında yüklendi.",
        data=image,
    )


@merchant_products_router.patch(
    "/{product_id}/images/{image_id}/cover",
    response_model=ApiResponse[ProductImageResponse],
    summary="Belirli bir ürün görselini kapak görseli olarak seçer",
)
def set_my_product_cover_image_endpoint(
    product_id: int = Path(..., ge=1, description="Ürün kimliği"),
    image_id: int = Path(..., ge=1, description="Kapak yapılacak görsel kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductImageResponse]:
    image = set_product_cover_image_for_merchant(
        db,
        current_user=current_user,
        product_id=product_id,
        image_id=image_id,
    )
    return ApiResponse[ProductImageResponse](
        success=True,
        message="Kapak görseli başarıyla güncellendi.",
        data=image,
    )


@merchant_products_router.delete(
    "/{product_id}/images/{image_id}",
    response_model=ApiResponse[dict[str, int | str]],
    summary="Ürün görselini veritabanından ve diskten güvenli biçimde siler",
)
def delete_my_product_image_endpoint(
    product_id: int = Path(..., ge=1, description="Ürün kimliği"),
    image_id: int = Path(..., ge=1, description="Silinecek görsel kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, int | str]]:
    result = delete_product_image_for_merchant(
        db,
        current_user=current_user,
        product_id=product_id,
        image_id=image_id,
    )
    return ApiResponse[dict[str, int | str]](
        success=True,
        message="Ürün görseli başarıyla silindi.",
        data=result,
    )


# ---------------------------------------------------------------------------
# Herkese Açık Ürün Detayı ve Mağaza Vitrin Ürün Listesi
# ---------------------------------------------------------------------------


@public_products_router.get(
    "/{product_id}",
    response_model=ApiResponse[ProductResponse],
    summary="Herkese açık yayındaki ürün detayını N+1 olmadan getirir",
)
def get_public_product_endpoint(
    product_id: int = Path(..., ge=1, description="Ürün kimliği"),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductResponse]:
    product = get_public_product_by_id(db, product_id=product_id)
    return ApiResponse[ProductResponse](
        success=True,
        message="Ürün bilgileri başarıyla getirildi.",
        data=product,
    )


@public_store_products_router.get(
    "/{slug}/products",
    response_model=ProductListResponse,
    summary="Yayındaki mağazanın ürünlerini sayfalama ve görünürlük sekmesi filtresiyle listeler",
)
def list_public_store_products_endpoint(
    slug: str = Path(
        ...,
        min_length=2,
        max_length=160,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        description="Mağaza URL slug değeri",
    ),
    pagination: PaginationParams = Depends(),
    visibility_status: PublicVisibilityFilter | None = Query(
        default=None,
        description="Görünürlük sekmesi filtresi: 'vitrin' (Ana Vitrin) veya 'arka_raf' (Arka Raftan Sergile)",
    ),
    category_id: int | None = Query(default=None, ge=1, description="Kategori kimliği filtresi"),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    items, meta = list_public_store_products(
        db,
        slug=slug,
        pagination=pagination,
        visibility_status=visibility_status,
        category_id=category_id,
    )
    message = (
        "Mağaza ürünleri başarıyla listelendi."
        if items
        else "Bu görünürlük sekmesinde henüz listelenen ürün bulunmuyor."
    )
    return ProductListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_products_router.get(
    "/stale-prices",
    response_model=ProductListResponse,
    summary="Fiyatı 'kontrol_edilmeli' veya 'eski' durumundaki ürünleri sayfalı listeler",
)
def list_my_stale_price_products_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    items, meta = list_merchant_stale_price_products(
        db, current_user=current_user, pagination=pagination
    )
    message = (
        "Fiyat güncellemesi veya doğrulaması gereken ürünler listelendi."
        if items
        else "Tüm ürünlerinizin fiyatları güncel durumda."
    )
    return ProductListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_products_router.post(
    "/{product_id}/confirm-price",
    response_model=ApiResponse[ProductResponse],
    summary="Fiyatı değiştirmeden 'Fiyat hâlâ doğru' onayıyla güncellik tarihini yeniler",
)
def confirm_my_product_price_endpoint(
    product_id: int,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[ProductResponse]:
    product = confirm_merchant_product_price(
        db, current_user=current_user, product_id=product_id
    )
    return ApiResponse[ProductResponse](
        success=True,
        message="Ürün fiyatının güncelliği onaylandı.",
        data=product,
    )
