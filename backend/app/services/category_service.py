"""Kategori Yönetimi servis katmanı (TTL önbellekli hiyerarşi/düz liste + Admin CRUD)."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, load_only

from app.core.cache import (
    category_cache,
    category_list_cache_key,
    invalidate_category_cache,
)
from app.models.catalog import Category
from app.schemas.catalog import (
    CategoryCreateRequest,
    CategoryResponse,
    CategoryTreeResponse,
    CategoryUpdateRequest,
    CategoryViewMode,
)
from app.schemas.common import PaginationMeta, PaginationParams
from app.utils.slug import generate_unique_category_slug


def _category_load_options():
    """Kategori kayıtlarını `SELECT *` yerine açık sütun listesiyle yükler."""
    return load_only(
        Category.id,
        Category.parent_id,
        Category.name,
        Category.slug,
        Category.description,
        Category.display_order,
        Category.is_active,
        Category.created_at,
    )


def _to_category_response(category: Category) -> CategoryResponse:
    return CategoryResponse.model_validate(category)


def _build_category_tree(categories: list[Category]) -> list[CategoryTreeResponse]:
    """Aktif kategorilerden sıralı hiyerarşik ağaç oluşturur."""
    nodes_by_id: dict[int, CategoryTreeResponse] = {}
    for cat in categories:
        nodes_by_id[cat.id] = CategoryTreeResponse(
            id=cat.id,
            parent_id=cat.parent_id,
            name=cat.name,
            slug=cat.slug,
            description=cat.description,
            display_order=cat.display_order,
            is_active=bool(cat.is_active),
            created_at=cat.created_at,
            children=[],
        )

    roots: list[CategoryTreeResponse] = []
    for cat in categories:
        node = nodes_by_id[cat.id]
        if cat.parent_id is not None and cat.parent_id in nodes_by_id:
            nodes_by_id[cat.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


def list_public_categories(
    db: Session,
    *,
    view: CategoryViewMode = "tree",
) -> list[CategoryTreeResponse] | list[CategoryResponse]:
    """Aktif kategorileri hiyerarşik ağaç veya düz liste olarak TTL önbellekle döndürür."""
    cache_key = category_list_cache_key(view=view)
    cached = category_cache.get(cache_key)
    if cached is not None:
        if view == "tree":
            return [CategoryTreeResponse.model_validate(item) for item in cached]
        return [CategoryResponse.model_validate(item) for item in cached]

    stmt = (
        select(Category)
        .options(_category_load_options())
        .where(Category.is_active.is_(True))
        .order_by(Category.display_order.asc(), Category.name.asc(), Category.id.asc())
    )
    categories = list(db.scalars(stmt).all())

    if view == "tree":
        result_tree = _build_category_tree(categories)
        category_cache.set(
            cache_key, [item.model_dump(mode="json") for item in result_tree]
        )
        return result_tree

    result_flat = [_to_category_response(cat) for cat in categories]
    category_cache.set(
        cache_key, [item.model_dump(mode="json") for item in result_flat]
    )
    return result_flat


def list_admin_categories(
    db: Session,
    *,
    pagination: PaginationParams,
    include_inactive: bool = True,
) -> tuple[list[CategoryResponse], PaginationMeta]:
    """Admin için tüm kategorileri (aktif/pasif) zorunlu sayfalama ile listeler."""
    filters = []
    if not include_inactive:
        filters.append(Category.is_active.is_(True))

    total_items = int(
        db.scalar(select(func.count(Category.id)).where(*filters)) or 0
    )
    stmt = (
        select(Category)
        .options(_category_load_options())
        .where(*filters)
        .order_by(Category.display_order.asc(), Category.name.asc(), Category.id.asc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    categories = db.scalars(stmt).all()
    items = [_to_category_response(cat) for cat in categories]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def _ensure_parent_exists_and_acyclic(
    db: Session,
    *,
    parent_id: int | None,
    current_category_id: int | None = None,
) -> None:
    if parent_id is None:
        return
    if current_category_id is not None and parent_id == current_category_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bir kategori kendisinin üst kategorisi olamaz.",
        )

    parent_row = db.execute(
        select(Category.id, Category.parent_id).where(Category.id == parent_id)
    ).first()
    if parent_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Belirtilen üst kategori bulunamadı. Lütfen geçerli bir üst kategori seçin.",
        )

    if current_category_id is not None:
        # Döngüsel üst-alt kategori ilişkisini önle
        visited: set[int] = {current_category_id}
        cursor_parent_id: int | None = parent_row[1]
        while cursor_parent_id is not None:
            if cursor_parent_id in visited:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Seçilen üst kategori döngüsel bir kategori hiyerarşisi oluşturuyor.",
                )
            visited.add(cursor_parent_id)
            cursor_parent_id = db.scalar(
                select(Category.parent_id).where(Category.id == cursor_parent_id)
            )


def create_category_by_admin(
    db: Session,
    *,
    payload: CategoryCreateRequest,
) -> CategoryResponse:
    """Admin tarafından yeni kategori oluşturur ve kategori önbelleğini geçersiz kılar."""
    _ensure_parent_exists_and_acyclic(db, parent_id=payload.parent_id)

    category: Category | None = None
    for _attempt in range(3):
        slug = generate_unique_category_slug(db, payload.name)
        candidate = Category(
            parent_id=payload.parent_id,
            name=payload.name,
            slug=slug,
            description=payload.description,
            display_order=payload.display_order,
            is_active=payload.is_active,
        )
        db.add(candidate)
        try:
            db.flush()
            category = candidate
            break
        except IntegrityError:
            db.rollback()

    if category is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Kategori bağlantısı oluşturulurken çakışma yaşandı. Lütfen tekrar deneyin.",
        )

    db.commit()
    db.refresh(category)
    invalidate_category_cache()
    return _to_category_response(category)


def update_category_by_admin(
    db: Session,
    *,
    category_id: int,
    payload: CategoryUpdateRequest,
) -> CategoryResponse:
    """Admin tarafından mevcut kategoriyi günceller ve kategori önbelleğini geçersiz kılar."""
    category = db.scalars(
        select(Category)
        .options(_category_load_options())
        .where(Category.id == category_id)
    ).first()
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Güncellenmek istenen kategori bulunamadı.",
        )

    fields_set = payload.model_fields_set
    if "parent_id" in fields_set:
        _ensure_parent_exists_and_acyclic(
            db, parent_id=payload.parent_id, current_category_id=category.id
        )
        category.parent_id = payload.parent_id

    if "name" in fields_set:
        if payload.name is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Kategori adı boş bırakılamaz.",
            )
        category.name = payload.name
        if payload.regenerate_slug:
            category.slug = generate_unique_category_slug(
                db, payload.name, exclude_category_id=category.id
            )

    if "description" in fields_set:
        category.description = payload.description

    if "display_order" in fields_set:
        if payload.display_order is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Görüntüleme sırası boş bırakılamaz.",
            )
        category.display_order = payload.display_order

    if "is_active" in fields_set:
        if payload.is_active is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Aktiflik durumu boş bırakılamaz.",
            )
        category.is_active = payload.is_active

    db.commit()
    db.refresh(category)
    invalidate_category_cache()
    return _to_category_response(category)


def deactivate_category_by_admin(
    db: Session,
    *,
    category_id: int,
) -> CategoryResponse:
    """Admin tarafından kategoriyi pasife alır (`is_active=False`) ve önbelleği temizler."""
    category = db.scalars(
        select(Category)
        .options(_category_load_options())
        .where(Category.id == category_id)
    ).first()
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pasife alınmak istenen kategori bulunamadı.",
        )

    category.is_active = False
    db.commit()
    db.refresh(category)
    invalidate_category_cache()
    return _to_category_response(category)
