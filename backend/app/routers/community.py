"""Askıda Mahalle sosyal dayanışma ve Yerel Topluluk Koleksiyonları API yönlendiricileri."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.community import (
    AskidaClaimResponse,
    AskidaListResponse,
    AskidaRedeemResponse,
    CollectionAddItemRequest,
    CollectionCreateRequest,
    CollectionDetailResponse,
    CollectionItemResponse,
    CollectionSummaryResponse,
    RedeemAskidaRequest,
    SuspendProductRequest,
    SuspendedItemResponse,
)
from app.services.community_service import (
    add_collection_item_admin,
    claim_suspended_item,
    clear_collections_cache,
    create_collection_admin,
    get_collection_by_slug,
    list_published_collections,
    list_suspended_items,
    redeem_suspended_code,
    suspend_product,
)

askida_router = APIRouter(prefix="/api/v1/askida", tags=["Askıda Mahalle"])
merchant_askida_router = APIRouter(
    prefix="/api/v1/stores/me/askida", tags=["Esnaf — Askıda Mahalle"]
)
collections_router = APIRouter(
    prefix="/api/v1/collections", tags=["Yerel Topluluk Koleksiyonları"]
)
admin_collections_router = APIRouter(
    prefix="/api/v1/admin/collections", tags=["Admin — Topluluk Koleksiyonları"]
)


@askida_router.post(
    "",
    response_model=ApiResponse[SuspendedItemResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Askıya ürün bırak (giriş yapmış müşteri veya esnaf)",
)
def create_suspended_item(
    payload: SuspendProductRequest,
    current_user: User = Depends(require_roles("musteri", "esnaf", "admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[SuspendedItemResponse]:
    data = suspend_product(db, current_user=current_user, payload=payload)
    return ApiResponse(
        message="Askıya ürün bırakma işleminiz tamamlandı. Dayanışmanız için teşekkür ederiz.",
        data=data,
    )


@askida_router.get(
    "",
    response_model=AskidaListResponse,
    summary="Mahalledeki aktif askıda ürün sayaçlarını listele",
)
def get_suspended_items(
    city: str | None = Query(default=None, max_length=80),
    district: str | None = Query(default=None, max_length=80),
    neighborhood: str | None = Query(default=None, max_length=100),
    store_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> AskidaListResponse:
    items, summary, meta = list_suspended_items(
        db,
        city=city,
        district=district,
        neighborhood=neighborhood,
        store_id=store_id,
        pagination=PaginationParams(page=page, limit=limit),
    )
    return AskidaListResponse(
        message="Askıda Mahalle dayanışma panosu listelendi.",
        summary=summary,
        items=items,
        pagination=meta,
    )


@askida_router.post(
    "/{item_id}/claim",
    response_model=ApiResponse[AskidaClaimResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Askıdan ürün talep et ve tek kullanımlık anonim teslim kodu üret",
)
def claim_askida_item(
    item_id: int,
    current_user: User = Depends(require_roles("musteri", "esnaf", "admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[AskidaClaimResponse]:
    data = claim_suspended_item(db, current_user=current_user, item_id=item_id)
    return ApiResponse(
        message="Tek kullanımlık teslim kodunuz oluşturuldu.",
        data=data,
    )


@merchant_askida_router.post(
    "/redeem",
    response_model=ApiResponse[AskidaRedeemResponse],
    summary="Esnaf tarafından askıda ürün teslim kodunu doğrula ve teslimi tamamla",
)
def redeem_askida_code(
    payload: RedeemAskidaRequest,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[AskidaRedeemResponse]:
    data = redeem_suspended_code(db, current_user=current_user, payload=payload)
    return ApiResponse(
        message="Teslim kodu doğrulandı ve askıda ürün teslimatı tamamlandı.",
        data=data,
    )


@collections_router.get(
    "",
    response_model=PaginatedResponse[CollectionSummaryResponse],
    summary="Yayınlanmış yerel topluluk koleksiyonlarını listele (TTL önbellekli)",
)
def list_collections(
    city: str | None = Query(default=None, max_length=80),
    district: str | None = Query(default=None, max_length=80),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CollectionSummaryResponse]:
    items, meta = list_published_collections(
        db,
        city=city,
        district=district,
        pagination=PaginationParams(page=page, limit=limit),
    )
    return PaginatedResponse(
        message="Yerel topluluk koleksiyonları listelendi.",
        items=items,
        pagination=meta,
    )


@collections_router.get(
    "/{slug}",
    response_model=ApiResponse[CollectionDetailResponse],
    summary="Tekil yerel topluluk koleksiyonu ve seçili ürünleri (TTL önbellekli)",
)
def get_collection_detail(
    slug: str,
    db: Session = Depends(get_db),
) -> ApiResponse[CollectionDetailResponse]:
    data = get_collection_by_slug(db, slug=slug)
    return ApiResponse(
        message="Koleksiyon detayı getirildi.",
        data=data,
    )


@admin_collections_router.post(
    "",
    response_model=ApiResponse[CollectionSummaryResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Admin: yeni yerel topluluk koleksiyonu oluştur",
)
def admin_create_collection(
    payload: CollectionCreateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[CollectionSummaryResponse]:
    data = create_collection_admin(db, current_user=current_user, payload=payload)
    return ApiResponse(
        message="Topluluk koleksiyonu oluşturuldu.",
        data=data,
    )


@admin_collections_router.post(
    "/{collection_id}/items",
    response_model=ApiResponse[CollectionItemResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Admin: koleksiyona esnaf ürünü ve editör notu ekle",
)
def admin_add_collection_item(
    collection_id: int,
    payload: CollectionAddItemRequest,
    _current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> ApiResponse[CollectionItemResponse]:
    data = add_collection_item_admin(
        db, collection_id=collection_id, payload=payload
    )
    return ApiResponse(
        message="Ürün koleksiyona eklendi.",
        data=data,
    )


@admin_collections_router.post(
    "/cache/clear",
    response_model=ApiResponse[dict[str, int]],
    summary="Admin: topluluk koleksiyonları önbelleğini temizle",
)
def admin_clear_collections_cache(
    _current_user: User = Depends(require_roles("admin")),
) -> ApiResponse[dict[str, int]]:
    cleared = clear_collections_cache()
    return ApiResponse(
        message="Koleksiyon önbelleği temizlendi.",
        data={"cleared_entries": cleared},
    )
