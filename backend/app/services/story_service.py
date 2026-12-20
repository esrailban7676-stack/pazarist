"""Ustanın Hikâyesi / Zanaat Kartları iş mantığı, sahiplik kontrolü ve TTL önbellekleme servisi."""

from __future__ import annotations

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.core.cache import (
    featured_stories_cache_key,
    invalidate_story_cache,
    store_stories_cache_key,
    story_cache,
)
from app.models.catalog import Product
from app.models.store import Store
from app.models.story import CraftStory
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.story import (
    CraftStoryCreateRequest,
    CraftStoryResponse,
    CraftStoryUpdateRequest,
)
from app.services.media_service import (
    delete_product_image_files,
    validate_and_save_story_image,
)


def _get_merchant_store(db: Session, *, current_user: User) -> Store:
    """Esnafın kendi mağazasını yalnızca gerekli sütunlarla getirir."""
    stmt = (
        select(Store)
        .options(
            load_only(
                Store.id,
                Store.owner_id,
                Store.name,
                Store.slug,
                Store.city,
                Store.district,
                Store.is_published,
            )
        )
        .where(Store.owner_id == current_user.id)
    )
    store = db.scalars(stmt).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Henüz bir mağaza profiliniz bulunmuyor. Hikâye eklemeden önce mağazanızı oluşturun.",
        )
    return store


def _verify_store_product(db: Session, *, store_id: int, product_id: int) -> Product:
    """İlişkilendirilecek ürünün esnafın kendi mağazasına ait olduğunu doğrular (IDOR koruması)."""
    stmt = (
        select(Product)
        .options(load_only(Product.id, Product.store_id, Product.name))
        .where(Product.id == product_id)
    )
    product = db.scalars(stmt).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="İlişkilendirilmek istenen ürün bulunamadı.",
        )
    if product.store_id != store_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yalnızca kendi mağazanıza ait ürünleri bir zanaat hikâyesine bağlayabilirsiniz.",
        )
    return product


def _get_owned_story(db: Session, *, store_id: int, story_id: int) -> CraftStory:
    """Hikâyeyi getirir ve mağaza sahipliğini doğrular."""
    stmt = (
        select(CraftStory)
        .options(
            load_only(
                CraftStory.id,
                CraftStory.store_id,
                CraftStory.product_id,
                CraftStory.title,
                CraftStory.story_text,
                CraftStory.care_tip,
                CraftStory.years_of_craft,
                CraftStory.image_url,
                CraftStory.is_published,
                CraftStory.created_at,
                CraftStory.updated_at,
            )
        )
        .where(CraftStory.id == story_id)
    )
    story = db.scalars(stmt).first()
    if story is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Belirtilen zanaat hikâyesi bulunamadı.",
        )
    if story.store_id != store_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu zanaat hikâyesi üzerinde işlem yapma yetkiniz bulunmuyor.",
        )
    return story


def _build_story_response(
    story: CraftStory,
    *,
    store: Store,
    product_name: str | None = None,
) -> CraftStoryResponse:
    return CraftStoryResponse(
        id=story.id,
        store_id=story.store_id,
        store_name=store.name,
        store_slug=store.slug,
        store_city=store.city,
        store_district=store.district,
        product_id=story.product_id,
        product_name=product_name,
        title=story.title,
        story_text=story.story_text,
        care_tip=story.care_tip,
        years_of_craft=story.years_of_craft,
        image_url=story.image_url,
        is_published=story.is_published,
        created_at=story.created_at,
        updated_at=story.updated_at,
    )


def _load_product_names_map(db: Session, product_ids: set[int]) -> dict[int, str]:
    if not product_ids:
        return {}
    rows = db.execute(
        select(Product.id, Product.name).where(Product.id.in_(product_ids))
    ).all()
    return {row.id: row.name for row in rows}


def create_craft_story(
    db: Session,
    *,
    current_user: User,
    payload: CraftStoryCreateRequest,
) -> CraftStoryResponse:
    """Esnaf için yeni bir zanaat hikâyesi oluşturur."""
    store = _get_merchant_store(db, current_user=current_user)
    product_name: str | None = None
    if payload.product_id is not None:
        product = _verify_store_product(db, store_id=store.id, product_id=payload.product_id)
        product_name = product.name

    story = CraftStory(
        store_id=store.id,
        product_id=payload.product_id,
        title=payload.title,
        story_text=payload.story_text,
        care_tip=payload.care_tip,
        years_of_craft=payload.years_of_craft,
        is_published=payload.is_published,
    )
    db.add(story)
    db.commit()
    db.refresh(story)

    invalidate_story_cache(store.slug)
    return _build_story_response(story, store=store, product_name=product_name)


def list_merchant_stories(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[CraftStoryResponse], PaginationMeta]:
    """Esnafın kendi zanaat hikâyelerini (taslaklar dahil) sayfalı listeler."""
    store = _get_merchant_store(db, current_user=current_user)
    total_items = (
        db.scalar(
            select(func.count(CraftStory.id)).where(CraftStory.store_id == store.id)
        )
        or 0
    )
    meta = PaginationMeta.from_query(
        page=pagination.page, limit=pagination.limit, total_items=total_items
    )
    if total_items == 0:
        return [], meta

    stmt = (
        select(CraftStory)
        .options(
            load_only(
                CraftStory.id,
                CraftStory.store_id,
                CraftStory.product_id,
                CraftStory.title,
                CraftStory.story_text,
                CraftStory.care_tip,
                CraftStory.years_of_craft,
                CraftStory.image_url,
                CraftStory.is_published,
                CraftStory.created_at,
                CraftStory.updated_at,
            )
        )
        .where(CraftStory.store_id == store.id)
        .order_by(CraftStory.created_at.desc(), CraftStory.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    stories = list(db.scalars(stmt).all())
    product_names = _load_product_names_map(
        db, {s.product_id for s in stories if s.product_id is not None}
    )
    items = [
        _build_story_response(
            s,
            store=store,
            product_name=product_names.get(s.product_id) if s.product_id else None,
        )
        for s in stories
    ]
    return items, meta


def update_craft_story(
    db: Session,
    *,
    current_user: User,
    story_id: int,
    payload: CraftStoryUpdateRequest,
) -> CraftStoryResponse:
    """Esnafın kendi zanaat hikâyesini günceller."""
    store = _get_merchant_store(db, current_user=current_user)
    story = _get_owned_story(db, store_id=store.id, story_id=story_id)

    update_data = payload.model_dump(exclude_unset=True)
    if "product_id" in update_data and update_data["product_id"] is not None:
        _verify_store_product(db, store_id=store.id, product_id=update_data["product_id"])

    for field, value in update_data.items():
        setattr(story, field, value)

    db.commit()
    db.refresh(story)

    product_name: str | None = None
    if story.product_id is not None:
        product_name = _load_product_names_map(db, {story.product_id}).get(story.product_id)

    invalidate_story_cache(store.slug)
    return _build_story_response(story, store=store, product_name=product_name)


def delete_craft_story(
    db: Session,
    *,
    current_user: User,
    story_id: int,
) -> None:
    """Esnafın kendi zanaat hikâyesini ve varsa görselini siler."""
    store = _get_merchant_store(db, current_user=current_user)
    story = _get_owned_story(db, store_id=store.id, story_id=story_id)
    old_image_url = story.image_url

    db.delete(story)
    db.commit()

    if old_image_url:
        delete_product_image_files(old_image_url)
    invalidate_story_cache(store.slug)


async def upload_craft_story_image(
    db: Session,
    *,
    current_user: User,
    story_id: int,
    upload_file: UploadFile,
) -> CraftStoryResponse:
    """Zanaat hikâyesine güvenli (EXIF temizlenmiş, WebP) görsel yükler."""
    store = _get_merchant_store(db, current_user=current_user)
    story = _get_owned_story(db, store_id=store.id, story_id=story_id)
    old_image_url = story.image_url

    new_url = await validate_and_save_story_image(upload_file=upload_file, store_id=store.id)
    story.image_url = new_url
    db.commit()
    db.refresh(story)

    if old_image_url and old_image_url != new_url:
        delete_product_image_files(old_image_url)

    product_name: str | None = None
    if story.product_id is not None:
        product_name = _load_product_names_map(db, {story.product_id}).get(story.product_id)

    invalidate_story_cache(store.slug)
    return _build_story_response(story, store=store, product_name=product_name)


def list_public_store_stories(
    db: Session,
    *,
    slug: str,
    pagination: PaginationParams,
) -> tuple[list[CraftStoryResponse], PaginationMeta]:
    """Herkese açık yayınlanmış mağazanın zanaat hikâyelerini TTL önbellekli ve sayfalı döndürür."""
    cache_key = store_stories_cache_key(slug=slug, page=pagination.page, limit=pagination.limit)
    cached = story_cache.get(cache_key)
    if cached is not None:
        items_raw, meta_raw = cached
        return (
            [CraftStoryResponse.model_validate(item) for item in items_raw],
            PaginationMeta.model_validate(meta_raw),
        )

    store_stmt = (
        select(Store)
        .options(load_only(Store.id, Store.name, Store.slug, Store.city, Store.district, Store.is_published))
        .where(Store.slug == slug, Store.is_published.is_(True))
    )
    store = db.scalars(store_stmt).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aradığınız mağaza bulunamadı veya henüz yayında değil.",
        )

    total_items = (
        db.scalar(
            select(func.count(CraftStory.id)).where(
                CraftStory.store_id == store.id,
                CraftStory.is_published.is_(True),
            )
        )
        or 0
    )
    meta = PaginationMeta.from_query(
        page=pagination.page, limit=pagination.limit, total_items=total_items
    )
    if total_items == 0:
        story_cache.set(cache_key, ([], meta.model_dump(mode="json")))
        return [], meta

    stmt = (
        select(CraftStory)
        .options(
            load_only(
                CraftStory.id,
                CraftStory.store_id,
                CraftStory.product_id,
                CraftStory.title,
                CraftStory.story_text,
                CraftStory.care_tip,
                CraftStory.years_of_craft,
                CraftStory.image_url,
                CraftStory.is_published,
                CraftStory.created_at,
                CraftStory.updated_at,
            )
        )
        .where(CraftStory.store_id == store.id, CraftStory.is_published.is_(True))
        .order_by(CraftStory.created_at.desc(), CraftStory.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    stories = list(db.scalars(stmt).all())
    product_names = _load_product_names_map(
        db, {s.product_id for s in stories if s.product_id is not None}
    )
    items = [
        _build_story_response(
            s,
            store=store,
            product_name=product_names.get(s.product_id) if s.product_id else None,
        )
        for s in stories
    ]
    story_cache.set(
        cache_key,
        ([item.model_dump(mode="json") for item in items], meta.model_dump(mode="json")),
    )
    return items, meta


def list_featured_stories(
    db: Session,
    *,
    pagination: PaginationParams,
) -> tuple[list[CraftStoryResponse], PaginationMeta]:
    """Öne çıkan zanaat hikâyelerini TTL önbellekli ve sayfalı döndürür."""
    cache_key = featured_stories_cache_key(page=pagination.page, limit=pagination.limit)
    cached = story_cache.get(cache_key)
    if cached is not None:
        items_raw, meta_raw = cached
        return (
            [CraftStoryResponse.model_validate(item) for item in items_raw],
            PaginationMeta.model_validate(meta_raw),
        )

    base_filter = (
        CraftStory.is_published.is_(True),
        Store.is_published.is_(True),
    )
    total_items = (
        db.scalar(
            select(func.count(CraftStory.id))
            .join(Store, CraftStory.store_id == Store.id)
            .where(*base_filter)
        )
        or 0
    )
    meta = PaginationMeta.from_query(
        page=pagination.page, limit=pagination.limit, total_items=total_items
    )
    if total_items == 0:
        story_cache.set(cache_key, ([], meta.model_dump(mode="json")))
        return [], meta

    rows = db.execute(
        select(
            CraftStory.id,
            CraftStory.store_id,
            CraftStory.product_id,
            CraftStory.title,
            CraftStory.story_text,
            CraftStory.care_tip,
            CraftStory.years_of_craft,
            CraftStory.image_url,
            CraftStory.is_published,
            CraftStory.created_at,
            CraftStory.updated_at,
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
            Store.city.label("store_city"),
            Store.district.label("store_district"),
        )
        .join(Store, CraftStory.store_id == Store.id)
        .where(*base_filter)
        .order_by(CraftStory.created_at.desc(), CraftStory.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    product_names = _load_product_names_map(
        db, {r.product_id for r in rows if r.product_id is not None}
    )
    items = [
        CraftStoryResponse(
            id=r.id,
            store_id=r.store_id,
            store_name=r.store_name,
            store_slug=r.store_slug,
            store_city=r.store_city,
            store_district=r.store_district,
            product_id=r.product_id,
            product_name=product_names.get(r.product_id) if r.product_id else None,
            title=r.title,
            story_text=r.story_text,
            care_tip=r.care_tip,
            years_of_craft=r.years_of_craft,
            image_url=r.image_url,
            is_published=r.is_published,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]
    story_cache.set(
        cache_key,
        ([item.model_dump(mode="json") for item in items], meta.model_dump(mode="json")),
    )
    return items, meta
