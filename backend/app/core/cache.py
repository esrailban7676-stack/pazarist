"""Sık okunan mağaza vitrini ve katalog verileri için TTL tabanlı önbellek katmanı.

Özellikler:
- İş parçacığı güvenli (`threading.RLock`) bellek içi TTL önbellekleme.
- Bellek taşmasını önleyen kapasite sınırı (`maxsize`) ve süresi dolan anahtarların temizliği.
- Yazma/güncelleme anında önek bazlı (`delete_prefix`) ve tekil anahtar bazlı otomatik geçersiz kılma (`cache invalidation`).
"""

from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
from dataclasses import dataclass
from threading import RLock
import time
from typing import Any


@dataclass(slots=True)
class _CacheEntry:
    value: Any
    expires_at: float


class TTLCache:
    """İş parçacığı güvenli, kapasite sınırlı, TTL tabanlı bellek içi önbellek."""

    def __init__(self, *, default_ttl_seconds: float = 60.0, maxsize: int = 1024) -> None:
        if default_ttl_seconds <= 0:
            raise ValueError("default_ttl_seconds pozitif bir sayı olmalıdır.")
        if maxsize < 1:
            raise ValueError("maxsize en az 1 olmalıdır.")

        self._default_ttl = float(default_ttl_seconds)
        self._maxsize = int(maxsize)
        self._store: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._lock = RLock()
        self._hits = 0
        self._misses = 0
        self._invalidations = 0

    def _purge_expired_locked(self, now: float) -> None:
        expired_keys = [key for key, entry in self._store.items() if entry.expires_at <= now]
        for key in expired_keys:
            self._store.pop(key, None)

    def get(self, key: str) -> Any | None:
        """Geçerli (süresi dolmamış) kaydın güvenli kopyasını döndürür; yoksa None."""
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                return None
            if entry.expires_at <= now:
                self._store.pop(key, None)
                self._misses += 1
                return None
            self._store.move_to_end(key)
            self._hits += 1
            return deepcopy(entry.value)

    def set(self, key: str, value: Any, *, ttl_seconds: float | None = None) -> None:
        """Değeri belirtilen TTL (veya varsayılan TTL) süresi boyunca önbelleğe yazar."""
        ttl = self._default_ttl if ttl_seconds is None else float(ttl_seconds)
        if ttl <= 0:
            self.delete(key)
            return

        now = time.monotonic()
        expires_at = now + ttl
        with self._lock:
            self._purge_expired_locked(now)
            if key in self._store:
                self._store.move_to_end(key)
            elif len(self._store) >= self._maxsize:
                self._store.popitem(last=False)
            self._store[key] = _CacheEntry(value=deepcopy(value), expires_at=expires_at)

    def delete(self, key: str) -> bool:
        """Tek bir önbellek anahtarını temizler."""
        with self._lock:
            removed = self._store.pop(key, None) is not None
            if removed:
                self._invalidations += 1
            return removed

    def delete_prefix(self, prefix: str) -> int:
        """Belirtilen önek ile başlayan tüm anahtarları temizler."""
        with self._lock:
            matching_keys = [key for key in self._store if key.startswith(prefix)]
            for key in matching_keys:
                self._store.pop(key, None)
            self._invalidations += len(matching_keys)
            return len(matching_keys)

    def clear(self) -> None:
        """Tüm önbellek kayıtlarını ve istatistik sayaçlarını sıfırlar."""
        with self._lock:
            self._store.clear()
            self._hits = 0
            self._misses = 0
            self._invalidations = 0

    def stats(self) -> dict[str, int]:
        """Önbellek kullanım ve isabet metriklerini döndürür."""
        now = time.monotonic()
        with self._lock:
            self._purge_expired_locked(now)
            return {
                "entries": len(self._store),
                "hits": self._hits,
                "misses": self._misses,
                "invalidations": self._invalidations,
            }


# Uygulama genelinde mağaza vitrinleri ve listeleri için paylaşımlı TTL önbelleği
storefront_cache = TTLCache(default_ttl_seconds=60.0, maxsize=1024)

# Sık okunan kategori ağacı ve düz kategori listesi için TTL önbelleği
category_cache = TTLCache(default_ttl_seconds=300.0, maxsize=128)

# Konum (İl / İlçe / Mahalle) referans uç noktaları için TTL önbelleği
location_cache = TTLCache(default_ttl_seconds=300.0, maxsize=512)

# Esnaf keşfi ve çok kriterli ürün arama sonuçları için kısa süreli (60 sn) TTL önbelleği
search_cache = TTLCache(default_ttl_seconds=60.0, maxsize=1024)

# Esnaf İş Zekâsı (BI) analitik özetleri için kısa süreli (120 sn) TTL önbelleği
analytics_cache = TTLCache(default_ttl_seconds=120.0, maxsize=512)
# Yerel tamir rehberi ve sürdürülebilirlik etki kartı özetleri için TTL önbelleği
repair_cache = TTLCache(default_ttl_seconds=60.0, maxsize=512)
impact_cache = TTLCache(default_ttl_seconds=60.0, maxsize=512)
# Yerel topluluk koleksiyonları için TTL önbelleği (180 sn)
collection_cache = TTLCache(default_ttl_seconds=180.0, maxsize=256)


def store_slug_cache_key(slug: str) -> str:
    """Tekil mağaza vitrini için standart önbellek anahtarı üretir."""
    return f"stores:slug:{slug.strip().lower()}"


def store_list_cache_key(
    *,
    page: int,
    limit: int,
    verified_only: bool,
    city: str | None = None,
    district: str | None = None,
    offers_pickup: bool | None = None,
    offers_local_delivery: bool | None = None,
) -> str:
    """Herkese açık mağaza listesi için parametre bazlı önbellek anahtarı üretir."""
    norm_city = (city or "").strip().lower()
    norm_district = (district or "").strip().lower()
    return (
        f"stores:list:p={page}:l={limit}:v={int(verified_only)}"
        f":c={norm_city}:d={norm_district}"
        f":pk={offers_pickup}:dl={offers_local_delivery}"
    )


def location_cities_cache_key() -> str:
    """İl listesi için önbellek anahtarı üretir."""
    return "locations:cities"


def location_districts_cache_key(city: str) -> str:
    """Seçili ile ait ilçe listesi için önbellek anahtarı üretir."""
    return f"locations:districts:c={city.strip().lower()}"


def location_neighborhoods_cache_key(city: str, district: str) -> str:
    """Seçili il ve ilçeye ait mahalle listesi için önbellek anahtarı üretir."""
    return f"locations:neighborhoods:c={city.strip().lower()}:d={district.strip().lower()}"


def discover_stores_cache_key(
    *,
    city: str | None = None,
    district: str | None = None,
    neighborhood: str | None = None,
    verified_only: bool = True,
    delivery_type: str | None = None,
    q: str | None = None,
    category_id: int | None = None,
    sort: str = "rating",
    page: int = 1,
    limit: int = 20,
) -> str:
    """Konum bazlı esnaf keşfi için parametre bazlı önbellek anahtarı üretir."""
    return (
        f"discover:stores:c={(city or '').strip().lower()}"
        f":d={(district or '').strip().lower()}"
        f":n={(neighborhood or '').strip().lower()}"
        f":v={int(verified_only)}"
        f":dt={(delivery_type or '').strip().lower()}"
        f":q={(q or '').strip().lower()}"
        f":cat={category_id}"
        f":sort={sort.strip().lower()}"
        f":p={page}:l={limit}"
    )


def product_search_cache_key(
    *,
    q: str | None = None,
    city: str | None = None,
    district: str | None = None,
    neighborhood: str | None = None,
    category_id: int | None = None,
    min_price: Any = None,
    max_price: Any = None,
    visibility: str = "all",
    in_stock_only: bool = False,
    verified_store_only: bool = True,
    delivery_type: str | None = None,
    sort: str = "newest",
    page: int = 1,
    limit: int = 20,
) -> str:
    """Çok kriterli ürün arama sorgusu için parametre bazlı önbellek anahtarı üretir."""
    return (
        f"search:products:q={(q or '').strip().lower()}"
        f":c={(city or '').strip().lower()}"
        f":d={(district or '').strip().lower()}"
        f":n={(neighborhood or '').strip().lower()}"
        f":cat={category_id}"
        f":minp={min_price}:maxp={max_price}"
        f":vis={visibility.strip().lower()}"
        f":st={int(in_stock_only)}:vs={int(verified_store_only)}"
        f":dt={(delivery_type or '').strip().lower()}"
        f":sort={sort.strip().lower()}"
        f":p={page}:l={limit}"
    )


def invalidate_location_cache() -> None:
    """Konum veya mağaza değişikliği sonrası konum referans önbelleğini temizler."""
    location_cache.delete_prefix("locations:")


def invalidate_search_cache() -> None:
    """Ürün, mağaza veya kategori yazma işlemleri sonrası keşif/arama önbelleğini temizler."""
    search_cache.delete_prefix("search:")
    search_cache.delete_prefix("discover:")


def invalidate_store_cache(*slugs: str) -> None:
    """Mağaza/ürün oluşturma, güncelleme veya doğrulama sonrası vitrin, keşif, arama ve konum önbelleklerini temizler."""
    for slug in slugs:
        if slug:
            storefront_cache.delete(store_slug_cache_key(slug))
    storefront_cache.delete_prefix("stores:list:")
    invalidate_search_cache()
    invalidate_location_cache()


def category_list_cache_key(*, view: str) -> str:
    """Herkese açık kategori ağacı veya düz listesi için önbellek anahtarı üretir."""
    return f"categories:public:view={view.strip().lower()}"


def invalidate_category_cache() -> None:
    """Kategori ekleme/güncelleme/pasife alma sonrası kategori ve arama önbelleğini temizler."""
    category_cache.delete_prefix("categories:")
    invalidate_search_cache()


story_cache = TTLCache(default_ttl_seconds=120.0, maxsize=512)


def store_stories_cache_key(*, slug: str, page: int = 1, limit: int = 20) -> str:
    """Mağazanın zanaat hikâyeleri listesi için önbellek anahtarı üretir."""
    return f"stories:store:{slug.strip().lower()}:p={page}:l={limit}"


def featured_stories_cache_key(*, page: int = 1, limit: int = 20) -> str:
    """Öne çıkan zanaat hikâyeleri listesi için önbellek anahtarı üretir."""
    return f"stories:featured:p={page}:l={limit}"


def invalidate_story_cache(slug: str | None = None) -> None:
    """Zanaat hikâyesi yazma/güncelleme/silme sonrası hikâye önbelleğini temizler."""
    if slug:
        story_cache.delete_prefix(f"stories:store:{slug.strip().lower()}:")
    else:
        story_cache.delete_prefix("stories:store:")
    story_cache.delete_prefix("stories:featured:")
def analytics_overview_cache_key(*, store_id: int, start_date: str, end_date: str) -> str:
    """Esnaf BI genel bakış analitiği için önbellek anahtarı üretir."""
    return f"analytics:store:{store_id}:overview:{start_date}:{end_date}"


def analytics_back_shelf_cache_key(*, store_id: int, start_date: str, end_date: str) -> str:
    """Arka raf performans raporu için önbellek anahtarı üretir."""
    return f"analytics:store:{store_id}:back_shelf:{start_date}:{end_date}"


def invalidate_analytics_cache(store_id: int | None = None) -> None:
    """Yeni sipariş, durum değişikliği veya stok güncellemesinde esnaf BI önbelleğini temizler."""
    if store_id is None:
        analytics_cache.delete_prefix("analytics:")
    else:
        analytics_cache.delete_prefix(f"analytics:store:{store_id}:")
def invalidate_repair_cache() -> None:
    """Tamir hizmeti oluşturma/güncelleme/silme sonrası tamir rehberi önbelleğini temizler."""
    repair_cache.delete_prefix("repair:")


def invalidate_impact_cache(*, user_id: int | None = None, store_id: int | None = None) -> None:
    """Sipariş, tamir randevusu veya bekleme listesi değişikliği sonrası etki kartı önbelleğini temizler."""
    if user_id is not None:
        impact_cache.delete(f"impact:user:{user_id}")
    if store_id is not None:
        impact_cache.delete(f"impact:store:{store_id}")
def collection_list_cache_key(
    *,
    city: str | None = None,
    district: str | None = None,
    page: int = 1,
    limit: int = 20,
) -> str:
    """Topluluk koleksiyonları listesi için önbellek anahtarı üretir."""
    return (
        f"collections:list:c={(city or '').strip().lower()}"
        f":d={(district or '').strip().lower()}"
        f":p={page}:l={limit}"
    )


def collection_detail_cache_key(slug: str) -> str:
    """Tekil topluluk koleksiyonu detayı için önbellek anahtarı üretir."""
    return f"collections:detail:{slug.strip().lower()}"


def invalidate_collection_cache(*slugs: str) -> int:
    """Koleksiyon oluşturma/güncelleme veya ürün ekleme sonrası koleksiyon önbelleğini temizler."""
    removed = collection_cache.delete_prefix("collections:list:")
    for slug in slugs:
        if slug:
            if collection_cache.delete(collection_detail_cache_key(slug)):
                removed += 1
    if not slugs:
        removed += collection_cache.delete_prefix("collections:detail:")
    return removed
