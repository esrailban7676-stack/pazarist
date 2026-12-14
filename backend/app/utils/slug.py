"""Türkçe karakter uyumlu URL slug üreticisi ve veritabanı çakışma çözücüsü."""

from __future__ import annotations

import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Category, Product
from app.models.store import Store

_TURKISH_CHAR_MAP = str.maketrans(
    {
        "Ç": "c",
        "ç": "c",
        "Ğ": "g",
        "ğ": "g",
        "İ": "i",
        "I": "i",
        "ı": "i",
        "Ö": "o",
        "ö": "o",
        "Ş": "s",
        "ş": "s",
        "Ü": "u",
        "ü": "u",
    }
)

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_MULTI_HYPHEN_RE = re.compile(r"-{2,}")


def slugify_tr(text: str, *, max_length: int = 140, fallback: str = "magaza") -> str:
    """Türkçe metni SEO dostu, yalnızca ASCII küçük harf, rakam ve tire içeren slug'a dönüştürür.

    Örnek:
        "Örnek Kırtasiye" -> "ornek-kirtasiye"
        "Şekerci İhsan & Oğulları" -> "sekerci-ihsan-ogullari"
    """
    translated = text.translate(_TURKISH_CHAR_MAP)
    normalized = unicodedata.normalize("NFKD", translated)
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii").lower()
    dashed = _NON_ALNUM_RE.sub("-", ascii_only)
    cleaned = _MULTI_HYPHEN_RE.sub("-", dashed).strip("-")

    if max_length > 0 and len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip("-")

    return cleaned or fallback


def generate_unique_store_slug(
    db: Session,
    store_name: str,
    *,
    exclude_store_id: int | None = None,
    max_length: int = 160,
) -> str:
    """Mağaza adından benzersiz URL slug üretir; çakışma durumunda artan sayısal ek (`-2`, `-3`, ...) verir."""
    # Sayısal son ekler için yer bırak
    base_max = max(16, max_length - 12)
    base_slug = slugify_tr(store_name, max_length=base_max, fallback="magaza")

    stmt = select(Store.slug).where(
        (Store.slug == base_slug) | (Store.slug.like(f"{base_slug}-%"))
    )
    if exclude_store_id is not None:
        stmt = stmt.where(Store.id != exclude_store_id)

    existing_slugs = set(db.scalars(stmt).all())
    if base_slug not in existing_slugs:
        return base_slug

    suffix = 2
    while True:
        candidate = f"{base_slug}-{suffix}"
        if len(candidate) > max_length:
            trimmed = base_slug[: max_length - len(f"-{suffix}")].rstrip("-")
            candidate = f"{trimmed}-{suffix}"
        if candidate not in existing_slugs:
            return candidate
        suffix += 1


def generate_unique_category_slug(
    db: Session,
    category_name: str,
    *,
    exclude_category_id: int | None = None,
    max_length: int = 120,
) -> str:
    """Kategori adından benzersiz URL slug üretir; çakışmada sayısal ek (`-2`, `-3`, ...) verir."""
    base_max = max(16, max_length - 12)
    base_slug = slugify_tr(category_name, max_length=base_max, fallback="kategori")

    stmt = select(Category.slug).where(
        (Category.slug == base_slug) | (Category.slug.like(f"{base_slug}-%"))
    )
    if exclude_category_id is not None:
        stmt = stmt.where(Category.id != exclude_category_id)

    existing_slugs = set(db.scalars(stmt).all())
    if base_slug not in existing_slugs:
        return base_slug

    suffix = 2
    while True:
        candidate = f"{base_slug}-{suffix}"
        if len(candidate) > max_length:
            trimmed = base_slug[: max_length - len(f"-{suffix}")].rstrip("-")
            candidate = f"{trimmed}-{suffix}"
        if candidate not in existing_slugs:
            return candidate
        suffix += 1


def generate_unique_product_slug(
    db: Session,
    product_name: str,
    *,
    store_id: int,
    exclude_product_id: int | None = None,
    max_length: int = 180,
) -> str:
    """Mağaza içinde benzersiz ürün URL slug'ı üretir."""
    base_max = max(16, max_length - 12)
    base_slug = slugify_tr(product_name, max_length=base_max, fallback="urun")

    stmt = select(Product.slug).where(
        Product.store_id == store_id,
        (Product.slug == base_slug) | (Product.slug.like(f"{base_slug}-%")),
    )
    if exclude_product_id is not None:
        stmt = stmt.where(Product.id != exclude_product_id)

    existing_slugs = set(db.scalars(stmt).all())
    if base_slug not in existing_slugs:
        return base_slug

    suffix = 2
    while True:
        candidate = f"{base_slug}-{suffix}"
        if len(candidate) > max_length:
            trimmed = base_slug[: max_length - len(f"-{suffix}")].rstrip("-")
            candidate = f"{trimmed}-{suffix}"
        if candidate not in existing_slugs:
            return candidate
        suffix += 1
