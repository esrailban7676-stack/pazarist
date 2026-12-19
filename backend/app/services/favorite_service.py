"""Favori Mağazalar, Favori Ürünler ve Tekrar Stokta Uyarı servisi."""

from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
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


def add_favorite_store(
    db: Session,
    *,
    current_user: User,
    store_id: int,
) -> FavoriteActionResponse:
    """Mağazayı kullanıcının favori mağazalarına ekler (idempotent)."""
    store = db.scalars(
        select(Store)
        .options(load_only(Store.id, Store.is_published, Store.verification_status))
        .where(
            Store.id == store_id,
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Favorilere eklemek istediğiniz mağaza bulunamadı veya yayında değil.",
        )

    existing_id = db.scalar(
        select(FavoriteStore.id).where(
            FavoriteStore.user_id == current_user.id,
            FavoriteStore.store_id == store_id,
        )
    )
    if existing_id is None:
        db.add(FavoriteStore(user_id=current_user.id, store_id=store_id))
        db.commit()

    return FavoriteActionResponse(target_id=store_id, is_favorite=True)


def remove_favorite_store(
    db: Session,
    *,
    current_user: User,
    store_id: int,
) -> FavoriteActionResponse:
    """Mağazayı yalnızca oturumdaki kullanıcının kendi favorilerinden çıkarır."""
    db.execute(
        delete(FavoriteStore).where(
            FavoriteStore.user_id == current_user.id,
            FavoriteStore.store_id == store_id,
        )
    )
    db.commit()
    return FavoriteActionResponse(target_id=store_id, is_favorite=False)


def list_favorite_stores(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[FavoriteStoreItemResponse], PaginationMeta]:
    """Kullanıcının favori mağazalarını zorunlu sayfalama ile listeler."""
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
            Store.verification_status,
        )
        .join(Store, Store.id == FavoriteStore.store_id)
        .where(FavoriteStore.user_id == current_user.id)
        .order_by(FavoriteStore.created_at.desc(), FavoriteStore.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [
        FavoriteStoreItemResponse(
            store_id=row.id,
            name=row.name,
            slug=row.slug,
            storefront_path=f"/magaza/{row.slug}",
            tagline=row.tagline,
            city=row.city,
            district=row.district,
            neighborhood=row.neighborhood,
            logo_url=row.logo_url,
            average_rating=Decimal(row.average_rating),
            review_count=int(row.review_count),
            is_published=bool(row.is_published),
            is_verified=(row.verification_status == "onaylandi"),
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


def add_favorite_product(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> FavoriteActionResponse:
    """Ürünü kullanıcının favori ürünlerine ekler (idempotent)."""
    product = db.scalars(
        select(Product)
        .options(load_only(Product.id, Product.is_deleted, Product.visibility_status))
        .where(
            Product.id == product_id,
            Product.is_deleted.is_(False),
            Product.visibility_status.in_(("vitrin", "arka_raf")),
        )
    ).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Favorilere eklemek istediğiniz ürün bulunamadı veya satışta değil.",
        )

    existing_id = db.scalar(
        select(FavoriteProduct.id).where(
            FavoriteProduct.user_id == current_user.id,
            FavoriteProduct.product_id == product_id,
        )
    )
    if existing_id is None:
        db.add(FavoriteProduct(user_id=current_user.id, product_id=product_id))
        db.commit()

    return FavoriteActionResponse(target_id=product_id, is_favorite=True)


def remove_favorite_product(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> FavoriteActionResponse:
    """Ürünü yalnızca oturumdaki kullanıcının kendi favorilerinden çıkarır."""
    db.execute(
        delete(FavoriteProduct).where(
            FavoriteProduct.user_id == current_user.id,
            FavoriteProduct.product_id == product_id,
        )
    )
    db.commit()
    return FavoriteActionResponse(target_id=product_id, is_favorite=False)


def list_favorite_products(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[FavoriteProductItemResponse], PaginationMeta]:
    """Kullanıcının favori ürünlerini zorunlu sayfalama ve N+1 önlemiyle listeler."""
    total_items = int(
        db.scalar(
            select(func.count(FavoriteProduct.id))
            .join(Product, Product.id == FavoriteProduct.product_id)
            .where(
                FavoriteProduct.user_id == current_user.id,
                Product.is_deleted.is_(False),
            )
        )
        or 0
    )

    fav_rows = db.execute(
        select(FavoriteProduct.created_at, FavoriteProduct.product_id)
        .join(Product, Product.id == FavoriteProduct.product_id)
        .where(
            FavoriteProduct.user_id == current_user.id,
            Product.is_deleted.is_(False),
        )
        .order_by(FavoriteProduct.created_at.desc(), FavoriteProduct.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    if not fav_rows:
        return [], PaginationMeta.from_query(
            page=pagination.page,
            limit=pagination.limit,
            total_items=total_items,
        )

    fav_map = {row.product_id: row.created_at for row in fav_rows}
    ordered_ids = [row.product_id for row in fav_rows]

    products = db.scalars(
        select(Product)
        .options(
            load_only(
                Product.id,
                Product.store_id,
                Product.name,
                Product.slug,
                Product.price,
                Product.stock_quantity,
                Product.visibility_status,
            ),
            selectinload(Product.store).load_only(Store.id, Store.name, Store.slug),
            selectinload(Product.images).load_only(
                ProductImage.id,
                ProductImage.product_id,
                ProductImage.card_url,
                ProductImage.thumb_url,
                ProductImage.is_cover,
                ProductImage.display_order,
            ),
        )
        .where(Product.id.in_(ordered_ids))
    ).all()
    product_by_id = {p.id: p for p in products}

    items: list[FavoriteProductItemResponse] = []
    for pid in ordered_ids:
        p = product_by_id.get(pid)
        if p is None or p.store is None:
            continue
        sorted_imgs = sorted(
            p.images or [],
            key=lambda img: (not bool(img.is_cover), int(img.display_order), int(img.id)),
        )
        cover_url = None
        if sorted_imgs:
            cover_url = sorted_imgs[0].card_url or sorted_imgs[0].thumb_url

        items.append(
            FavoriteProductItemResponse(
                product_id=p.id,
                store_id=p.store_id,
                store_name=p.store.name,
                store_slug=p.store.slug,
                name=p.name,
                slug=p.slug,
                price=Decimal(p.price),
                stock_quantity=int(p.stock_quantity),
                visibility_status=p.visibility_status,
                is_out_of_stock=(int(p.stock_quantity) == 0),
                cover_image_url=cover_url,
                favorited_at=fav_map[pid],
            )
        )

    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def create_stock_alert(
    db: Session,
    *,
    current_user: User,
    product_id: int,
) -> StockAlertResponse:
    """Tükenen (stock_quantity == 0) ürün için müşteriye tekrar stokta uyarı talebi oluşturur."""
    product = db.scalars(
        select(Product)
        .options(
            load_only(
                Product.id,
                Product.name,
                Product.stock_quantity,
                Product.is_deleted,
                Product.visibility_status,
            )
        )
        .where(
            Product.id == product_id,
            Product.is_deleted.is_(False),
            Product.visibility_status.in_(("vitrin", "arka_raf")),
        )
    ).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stok bildirimi talep etmek istediğiniz ürün bulunamadı.",
        )

    if int(product.stock_quantity) > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Bu ürün şu anda stokta bulunuyor. "
                "Ürünü doğrudan sepete ekleyebilir veya favorilerinize kaydedebilirsiniz."
            ),
        )

    alert = db.scalars(
        select(StockAlert).where(
            StockAlert.user_id == current_user.id,
            StockAlert.product_id == product_id,
        )
    ).first()
    if alert is None:
        alert = StockAlert(
            user_id=current_user.id,
            product_id=product_id,
            is_active=True,
            notified_at=None,
        )
        db.add(alert)
    else:
        alert.is_active = True
        alert.notified_at = None

    db.commit()
    db.refresh(alert)

    return StockAlertResponse(
        id=alert.id,
        product_id=product.id,
        product_name=product.name,
        is_active=bool(alert.is_active),
        created_at=alert.created_at,
    )
