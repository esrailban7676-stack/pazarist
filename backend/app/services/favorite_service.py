"""Favori Mağazalar, Favori Ürünler ve 'Tekrar Stokta' Bildirim Talebi servisleri."""

from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session, load_only

from app.db.base import utc_now
from app.models.catalog import Product, ProductImage
from app.models.engagement import FavoriteProduct, FavoriteStore, Notification, StockAlert
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.engagement import (
    FavoriteProductActionResponse,
    FavoriteProductItemResponse,
    FavoriteStoreActionResponse,
    FavoriteStoreItemResponse,
    StockAlertResponse,
)
from app.utils.money import format_tl

MAX_FOLLOWER_NOTIFICATIONS = 500


def _get_published_store_or_404(db: Session, *, store_id: int) -> Store:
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
            detail="Favoriye eklenmek istenen mağaza bulunamadı veya yayında değil.",
        )
    return store


def _get_public_product_or_404(db: Session, *, product_id: int) -> Product:
    product = db.scalars(
        select(Product)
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
        .join(Store, Store.id == Product.store_id)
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
            detail="İlgili ürün bulunamadı veya şu anda yayında değil.",
        )
    return product


# ---------------------------------------------------------------------------
# 1. Favori Mağazalar
# ---------------------------------------------------------------------------


def add_favorite_store(
    db: Session,
    *,
    current_user: User,
    store_id: int,
) -> FavoriteStoreActionResponse:
    """Kullanıcının favori mağazalarına idempotent olarak ekler."""
    _get_published_store_or_404(db, store_id=store_id)

    existing_id = db.scalar(
        select(FavoriteStore.id).where(
            FavoriteStore.user_id == current_user.id,
            FavoriteStore.store_id == store_id,
        )
    )
    if existing_id is None:
        db.add(FavoriteStore(user_id=current_user.id, store_id=store_id))
        db.commit()

    return FavoriteStoreActionResponse(store_id=store_id, is_favorite=True)


def remove_favorite_store(
    db: Session,
    *,
    current_user: User,
    store_id: int,
) -> FavoriteStoreActionResponse:
    """Yalnızca oturumdaki kullanıcının kendi favori mağaza kaydını siler."""
    db.execute(
        delete(FavoriteStore).where(
            FavoriteStore.user_id == current_user.id,
            FavoriteStore.store_id == store_id,
        )
    )
    db.commit()
    return FavoriteStoreActionResponse(store_id=store_id, is_favorite=False)


def list_favorite_stores(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[FavoriteStoreItemResponse], PaginationMeta]:
    """Oturumdaki kullanıcının favori mağazalarını zorunlu sayfalama ile listeler."""
    total_items = int(
        db.scalar(
            select(func.count(FavoriteStore.id)).where(
                FavoriteStore.user_id == current_user.id
            )
        )
        or 0
    )

    rows = db.execute(
        select(
            FavoriteStore.id,
            FavoriteStore.created_at,
            Store.id,
            Store.name,
            Store.slug,
            Store.tagline,
            Store.city,
            Store.district,
            Store.neighborhood,
            Store.logo_url,
            Store.average_rating,
            Store.review_count,
            Store.is_published,
            Store.offers_pickup,
            Store.offers_local_delivery,
        )
        .join(Store, Store.id == FavoriteStore.store_id)
        .where(FavoriteStore.user_id == current_user.id)
        .order_by(FavoriteStore.created_at.desc(), FavoriteStore.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [
        FavoriteStoreItemResponse(
            favorite_id=row[0],
            favorited_at=row[1],
            store_id=row[2],
            store_name=row[3],
            store_slug=row[4],
            tagline=row[5],
            city=row[6],
            district=row[7],
            neighborhood=row[8],
            logo_url=row[9],
            average_rating=Decimal(row[10]),
            review_count=int(row[11]),
            is_published=bool(row[12]),
            offers_pickup=bool(row[13]),
            offers_local_delivery=bool(row[14]),
        )
        for row in rows
    ]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def notify_followers_of_product(db: Session, *, store: Store, product: Product) -> None:
    """Takipçilere yeni ürünü tek toplu ekleme ile bildirir (çağıran transaction içinde)."""
    if (
        not store.is_published
        or store.verification_status != "onaylandi"
        or product.visibility_status not in ("vitrin", "arka_raf")
    ):
        return
    user_ids = db.scalars(
        select(FavoriteStore.user_id)
        .where(FavoriteStore.store_id == store.id)
        .limit(MAX_FOLLOWER_NOTIFICATIONS)
    ).all()
    if not user_ids:
        return
    now = utc_now()
    db.execute(
        insert(Notification),
        [
            {
                "user_id": uid,
                "notification_type": "favorite_new_product",
                "title": f"{store.name} rafa yeni ürün koydu"[:120],
                "message": f"{product.name}, {format_tl(product.price)}.",
                "target_url": f"/urun.html?id={product.id}",
                "is_read": False,
                "created_at": now,
            }
            for uid in user_ids
        ],
    )


# ---------------------------------------------------------------------------
# 2. Favori Ürünler
# ---------------------------------------------------------------------------


def add_favorite_product(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> FavoriteProductActionResponse:
    """Kullanıcının favori ürünlerine idempotent olarak ekler."""
    _get_public_product_or_404(db, product_id=product_id)

    existing_id = db.scalar(
        select(FavoriteProduct.id).where(
            FavoriteProduct.user_id == current_user.id,
            FavoriteProduct.product_id == product_id,
        )
    )
    if existing_id is None:
        db.add(FavoriteProduct(user_id=current_user.id, product_id=product_id))
        db.commit()

    return FavoriteProductActionResponse(product_id=product_id, is_favorite=True)


def remove_favorite_product(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> FavoriteProductActionResponse:
    """Yalnızca oturumdaki kullanıcının kendi favori ürün kaydını siler."""
    db.execute(
        delete(FavoriteProduct).where(
            FavoriteProduct.user_id == current_user.id,
            FavoriteProduct.product_id == product_id,
        )
    )
    db.commit()
    return FavoriteProductActionResponse(product_id=product_id, is_favorite=False)


def list_favorite_products(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[FavoriteProductItemResponse], PaginationMeta]:
    """Oturumdaki kullanıcının favori ürünlerini kapak görselleriyle sayfalı listeler."""
    total_items = int(
        db.scalar(
            select(func.count(FavoriteProduct.id)).where(
                FavoriteProduct.user_id == current_user.id
            )
        )
        or 0
    )

    rows = db.execute(
        select(
            FavoriteProduct.id,
            FavoriteProduct.created_at,
            Product.id,
            Product.name,
            Product.slug,
            Product.price,
            Product.stock_quantity,
            Product.visibility_status,
            Store.id,
            Store.name,
            Store.slug,
        )
        .join(Product, Product.id == FavoriteProduct.product_id)
        .join(Store, Store.id == Product.store_id)
        .where(
            FavoriteProduct.user_id == current_user.id,
            Product.is_deleted.is_(False),
        )
        .order_by(FavoriteProduct.created_at.desc(), FavoriteProduct.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    product_ids = [row[2] for row in rows]
    cover_map: dict[int, str] = {}
    if product_ids:
        img_rows = db.execute(
            select(
                ProductImage.product_id,
                ProductImage.card_url,
                ProductImage.is_cover,
                ProductImage.display_order,
            )
            .where(ProductImage.product_id.in_(product_ids))
            .order_by(ProductImage.is_cover.desc(), ProductImage.display_order.asc())
        ).all()
        for pid, card_url, _is_cover, _order in img_rows:
            if pid not in cover_map:
                cover_map[pid] = card_url

    items = [
        FavoriteProductItemResponse(
            favorite_id=row[0],
            favorited_at=row[1],
            product_id=row[2],
            product_name=row[3],
            product_slug=row[4],
            price=Decimal(row[5]),
            stock_quantity=int(row[6]),
            visibility_status=row[7],
            store_id=row[8],
            store_name=row[9],
            store_slug=row[10],
            cover_image_url=cover_map.get(row[2]),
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
# 3. Tekrar Stokta Bildirim Talebi
# ---------------------------------------------------------------------------


def create_stock_alert(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> StockAlertResponse:
    """Tükenen (`stock_quantity == 0`) ürün için 'Tekrar Stokta' bildirim talebi oluşturur."""
    product = _get_public_product_or_404(db, product_id=product_id)
    if int(product.stock_quantity) > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Bu ürün şu anda stokta bulunuyor. Yalnızca tükenen ürünler için "
                "'Tekrar Stokta' bildirimi oluşturabilirsin."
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
        existing.is_active = True
        existing.notified_at = None
        alert = existing
    else:
        alert = StockAlert(
            user_id=current_user.id,
            product_id=product_id,
            is_active=True,
        )
        db.add(alert)

    db.commit()
    db.refresh(alert)

    return StockAlertResponse(
        id=alert.id,
        user_id=alert.user_id,
        product_id=alert.product_id,
        product_name=product.name,
        is_active=bool(alert.is_active),
        created_at=alert.created_at,
    )
