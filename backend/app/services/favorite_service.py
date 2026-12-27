"""Faz 11 — Favori Mağazalar, Favori Ürünler ve Tekrar Stokta Uyarı servisi."""

from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only, selectinload

from app.models.catalog import Product, ProductImage
from app.models.engagement import FavoriteProduct, FavoriteStore, StockAlert
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.engagement import (
    FavoriteActionResponse,
    FavoriteProductItemResponse,
    FavoriteStoreItemResponse,
    StockAlertResponse,
)


def _get_public_store_or_404(db: Session, *, store_id: int) -> Store:
    store = db.scalars(
        select(Store)
        .options(
            load_only(
                Store.id,
                Store.name,
                Store.slug,
                Store.is_published,
                Store.verification_status,
            )
        )
        .where(
            Store.id == store_id,
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Favoriye eklenmek istenen mağaza bulunamadı veya şu anda yayında değil.",
        )
    return store


def _get_public_product_or_404(db: Session, *, product_id: int) -> Product:
    product = db.scalars(
        select(Product)
        .join(Store, Store.id == Product.store_id)
        .options(
            load_only(
                Product.id,
                Product.store_id,
                Product.name,
                Product.slug,
                Product.stock_quantity,
                Product.visibility_status,
                Product.is_deleted,
            )
        )
        .where(
            Product.id == product_id,
            Product.is_deleted.is_(False),
            Product.visibility_status.in_(("vitrin", "arka_raf")),
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
    ).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="İşlem yapılmak istenen ürün bulunamadı veya şu anda yayında değil.",
        )
    return product


# ---------------------------------------------------------------------------
# Favori Mağazalar
# ---------------------------------------------------------------------------


def add_favorite_store(
    db: Session,
    *,
    current_user: User,
    store_id: int,
) -> tuple[FavoriteActionResponse, bool]:
    """Mağazayı kullanıcının favorilerine ekler (idempotent)."""
    _get_public_store_or_404(db, store_id=store_id)

    existing = db.scalars(
        select(FavoriteStore)
        .options(load_only(FavoriteStore.id))
        .where(
            FavoriteStore.user_id == current_user.id,
            FavoriteStore.store_id == store_id,
        )
    ).first()
    if existing is not None:
        return (
            FavoriteActionResponse(
                target_type="store",
                target_id=store_id,
                is_favorited=True,
            ),
            False,
        )

    db.add(FavoriteStore(user_id=current_user.id, store_id=store_id))
    db.commit()
    return (
        FavoriteActionResponse(
            target_type="store",
            target_id=store_id,
            is_favorited=True,
        ),
        True,
    )


def remove_favorite_store(
    db: Session,
    *,
    current_user: User,
    store_id: int,
) -> FavoriteActionResponse:
    """Mağazayı yalnızca oturumdaki kullanıcının favorilerinden çıkarır."""
    fav = db.scalars(
        select(FavoriteStore)
        .options(load_only(FavoriteStore.id, FavoriteStore.user_id))
        .where(
            FavoriteStore.user_id == current_user.id,
            FavoriteStore.store_id == store_id,
        )
    ).first()
    if fav is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bu mağaza favori listenizde bulunmuyor.",
        )

    db.delete(fav)
    db.commit()
    return FavoriteActionResponse(
        target_type="store",
        target_id=store_id,
        is_favorited=False,
    )


def list_favorite_stores(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[FavoriteStoreItemResponse], PaginationMeta]:
    """Oturumdaki kullanıcının favori mağazalarını zorunlu sayfalama ile döndürür."""
    base_filters = (
        FavoriteStore.user_id == current_user.id,
        Store.is_published.is_(True),
        Store.verification_status == "onaylandi",
    )

    total_items = int(
        db.scalar(
            select(func.count(FavoriteStore.id))
            .join(Store, Store.id == FavoriteStore.store_id)
            .where(*base_filters)
        )
        or 0
    )

    rows = db.execute(
        select(
            FavoriteStore.id,
            FavoriteStore.created_at,
            Store.id.label("store_id"),
            Store.name,
            Store.slug,
            Store.tagline,
            Store.city,
            Store.district,
            Store.neighborhood,
            Store.logo_url,
            Store.verification_status,
            Store.average_rating,
            Store.review_count,
            Store.offers_pickup,
            Store.offers_local_delivery,
        )
        .join(Store, Store.id == FavoriteStore.store_id)
        .where(*base_filters)
        .order_by(FavoriteStore.created_at.desc(), FavoriteStore.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [
        FavoriteStoreItemResponse(
            favorite_id=row.id,
            store_id=row.store_id,
            name=row.name,
            slug=row.slug,
            storefront_path=f"/magaza/{row.slug}",
            tagline=row.tagline,
            city=row.city,
            district=row.district,
            neighborhood=row.neighborhood,
            logo_url=row.logo_url,
            is_verified=(row.verification_status == "onaylandi"),
            average_rating=Decimal(row.average_rating),
            review_count=int(row.review_count),
            offers_pickup=bool(row.offers_pickup),
            offers_local_delivery=bool(row.offers_local_delivery),
            favorited_at=row.created_at,
        )
        for row in rows
    ]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


# ---------------------------------------------------------------------------
# Favori Ürünler
# ---------------------------------------------------------------------------


def add_favorite_product(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> tuple[FavoriteActionResponse, bool]:
    """Ürünü kullanıcının favorilerine ekler (idempotent)."""
    _get_public_product_or_404(db, product_id=product_id)

    existing = db.scalars(
        select(FavoriteProduct)
        .options(load_only(FavoriteProduct.id))
        .where(
            FavoriteProduct.user_id == current_user.id,
            FavoriteProduct.product_id == product_id,
        )
    ).first()
    if existing is not None:
        return (
            FavoriteActionResponse(
                target_type="product",
                target_id=product_id,
                is_favorited=True,
            ),
            False,
        )

    db.add(FavoriteProduct(user_id=current_user.id, product_id=product_id))
    db.commit()
    return (
        FavoriteActionResponse(
            target_type="product",
            target_id=product_id,
            is_favorited=True,
        ),
        True,
    )


def remove_favorite_product(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> FavoriteActionResponse:
    """Ürünü yalnızca oturumdaki kullanıcının favorilerinden çıkarır."""
    fav = db.scalars(
        select(FavoriteProduct)
        .options(load_only(FavoriteProduct.id, FavoriteProduct.user_id))
        .where(
            FavoriteProduct.user_id == current_user.id,
            FavoriteProduct.product_id == product_id,
        )
    ).first()
    if fav is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bu ürün favori listenizde bulunmuyor.",
        )

    db.delete(fav)
    db.commit()
    return FavoriteActionResponse(
        target_type="product",
        target_id=product_id,
        is_favorited=False,
    )


def list_favorite_products(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[FavoriteProductItemResponse], PaginationMeta]:
    """Oturumdaki kullanıcının favori ürünlerini zorunlu sayfalama ve N+1 olmadan döndürür."""
    base_filters = (
        FavoriteProduct.user_id == current_user.id,
        Product.is_deleted.is_(False),
        Product.visibility_status.in_(("vitrin", "arka_raf")),
        Store.is_published.is_(True),
        Store.verification_status == "onaylandi",
    )

    total_items = int(
        db.scalar(
            select(func.count(FavoriteProduct.id))
            .join(Product, Product.id == FavoriteProduct.product_id)
            .join(Store, Store.id == Product.store_id)
            .where(*base_filters)
        )
        or 0
    )

    rows = db.execute(
        select(
            FavoriteProduct.id,
            FavoriteProduct.created_at,
            Product.id.label("product_id"),
            Product.name,
            Product.slug,
            Product.price,
            Product.stock_quantity,
            Product.visibility_status,
            Store.id.label("store_id"),
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
        )
        .join(Product, Product.id == FavoriteProduct.product_id)
        .join(Store, Store.id == Product.store_id)
        .where(*base_filters)
        .order_by(FavoriteProduct.created_at.desc(), FavoriteProduct.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    product_ids = [row.product_id for row in rows]
    cover_map: dict[int, str] = {}
    if product_ids:
        images = db.scalars(
            select(ProductImage)
            .options(
                load_only(
                    ProductImage.id,
                    ProductImage.product_id,
                    ProductImage.card_url,
                    ProductImage.is_cover,
                    ProductImage.display_order,
                )
            )
            .where(ProductImage.product_id.in_(product_ids))
            .order_by(ProductImage.is_cover.desc(), ProductImage.display_order.asc(), ProductImage.id.asc())
        ).all()
        for img in images:
            if img.product_id not in cover_map:
                cover_map[img.product_id] = img.card_url

    items = [
        FavoriteProductItemResponse(
            favorite_id=row.id,
            product_id=row.product_id,
            name=row.name,
            slug=row.slug,
            price=Decimal(row.price),
            stock_quantity=int(row.stock_quantity),
            is_out_of_stock=(int(row.stock_quantity) == 0),
            visibility_status=row.visibility_status,
            store_id=row.store_id,
            store_name=row.store_name,
            store_slug=row.store_slug,
            cover_image_url=cover_map.get(row.product_id),
            favorited_at=row.created_at,
        )
        for row in rows
    ]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


# ---------------------------------------------------------------------------
# Tekrar Stokta Bildirim Talebi
# ---------------------------------------------------------------------------


def request_stock_alert(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> tuple[StockAlertResponse, bool]:
    """Tükenen (stock_quantity == 0) ürün için tekrar stokta bildirimi talep eder."""
    product = _get_public_product_or_404(db, product_id=product_id)

    if int(product.stock_quantity) > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Bu ürün şu anda stokta bulunduğu için tekrar stok bildirimi oluşturulamaz. "
                "Ürünü favorilerinize ekleyerek fiyat düşüşlerini takip edebilirsiniz."
            ),
        )

    existing = db.scalars(
        select(StockAlert)
        .options(
            load_only(
                StockAlert.id,
                StockAlert.user_id,
                StockAlert.product_id,
                StockAlert.is_active,
                StockAlert.notified_at,
                StockAlert.created_at,
            )
        )
        .where(
            StockAlert.user_id == current_user.id,
            StockAlert.product_id == product_id,
        )
    ).first()

    if existing is not None:
        if existing.is_active:
            return (
                StockAlertResponse(
                    alert_id=existing.id,
                    product_id=product.id,
                    product_name=product.name,
                    is_active=True,
                    created_at=existing.created_at,
                ),
                False,
            )
        existing.is_active = True
        existing.notified_at = None
        db.commit()
        db.refresh(existing)
        return (
            StockAlertResponse(
                alert_id=existing.id,
                product_id=product.id,
                product_name=product.name,
                is_active=True,
                created_at=existing.created_at,
            ),
            True,
        )

    alert = StockAlert(
        user_id=current_user.id,
        product_id=product.id,
        is_active=True,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)

    return (
        StockAlertResponse(
            alert_id=alert.id,
            product_id=product.id,
            product_name=product.name,
            is_active=True,
            created_at=alert.created_at,
        ),
        True,
    )
