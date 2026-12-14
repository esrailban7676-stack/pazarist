"""Temel kategori ve örnek il/ilçe/mahalle verileri için idempotent seed betiği.

Kullanım:
    cd backend
    python -m app.db.seed
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_session_factory
from app.models.catalog import Category
from app.models.location import Location

DEFAULT_CATEGORIES: list[dict[str, object]] = [
    {
        "name": "Kırtasiye ve Kitap",
        "slug": "kirtasiye-ve-kitap",
        "description": "Defter, kalem, okul ve ofis malzemeleri, yerel kitapçı ürünleri",
        "display_order": 1,
    },
    {
        "name": "Züccaciye ve Ev Eşyası",
        "slug": "zuccaciye-ve-ev-esyasi",
        "description": "Mutfak gereçleri, cam, porselen ve günlük ev ürünleri",
        "display_order": 2,
    },
    {
        "name": "Tuhafiye ve Tekstil",
        "slug": "tuhafiye-ve-tekstil",
        "description": "İplik, kumaş, ev tekstili ve el işi malzemeleri",
        "display_order": 3,
    },
    {
        "name": "Hırdavat ve Nalbur",
        "slug": "hirdavat-ve-nalbur",
        "description": "El aletleri, tamir malzemeleri, boya ve yapı yardımcıları",
        "display_order": 4,
    },
    {
        "name": "Aktar ve Doğal Ürünler",
        "slug": "aktar-ve-dogal-urunler",
        "description": "Baharat, bitki çayı, doğal bakım ve yerel gıda ürünleri",
        "display_order": 5,
    },
    {
        "name": "Butik ve Aksesuar",
        "slug": "butik-ve-aksesuar",
        "description": "Yerel giyim, çanta, takı ve mevsimlik aksesuarlar",
        "display_order": 6,
    },
    {
        "name": "Elektronik ve Aksesuar",
        "slug": "elektronik-ve-aksesuar",
        "description": "Kablo, şarj cihazı, küçük ev elektroniği ve yedek parçalar",
        "display_order": 7,
    },
    {
        "name": "Oyuncak ve Hobi",
        "slug": "oyuncak-ve-hobi",
        "description": "Eğitici oyuncaklar, kutu oyunları ve hobi setleri",
        "display_order": 8,
    },
]

DEFAULT_LOCATIONS: list[tuple[str, str, str]] = [
    ("İstanbul", "Kadıköy", "Caferağa"),
    ("İstanbul", "Kadıköy", "Moda"),
    ("İstanbul", "Kadıköy", "Rasimpaşa"),
    ("İstanbul", "Üsküdar", "Mimar Sinan"),
    ("İstanbul", "Beşiktaş", "Sinanpaşa"),
    ("Ankara", "Çankaya", "Kızılay"),
    ("Ankara", "Çankaya", "Bahçelievler"),
    ("Ankara", "Yenimahalle", "Demetevler"),
    ("İzmir", "Konak", "Alsancak"),
    ("İzmir", "Karşıyaka", "Bostanlı"),
    ("Bursa", "Nilüfer", "Görükle"),
    ("Bursa", "Osmangazi", "Heykel"),
]


def seed_database(db: Session) -> dict[str, int]:
    """Temel kategori ve konum verilerini tekrarlı çalışmaya güvenli biçimde ekler."""
    existing_slugs = set(db.scalars(select(Category.slug)).all())
    added_categories = 0
    for cat_data in DEFAULT_CATEGORIES:
        if cat_data["slug"] not in existing_slugs:
            db.add(Category(**cat_data))
            added_categories += 1

    existing_locations = set(
        db.execute(
            select(Location.city, Location.district, Location.neighborhood)
        ).all()
    )
    added_locations = 0
    for city, district, neighborhood in DEFAULT_LOCATIONS:
        if (city, district, neighborhood) not in existing_locations:
            db.add(
                Location(
                    city=city,
                    district=district,
                    neighborhood=neighborhood,
                    is_active=True,
                )
            )
            added_locations += 1

    db.commit()
    return {
        "added_categories": added_categories,
        "added_locations": added_locations,
    }


def main() -> None:
    session_local = get_session_factory()
    with session_local() as db:
        result = seed_database(db)
        print(
            f"Seed tamamlandı -> Eklenen kategori: {result['added_categories']}, "
            f"Eklenen konum: {result['added_locations']}"
        )


if __name__ == "__main__":
    main()
