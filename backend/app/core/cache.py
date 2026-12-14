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


def invalidate_store_cache(*slugs: str) -> None:
    """Mağaza oluşturma/güncelleme/doğrulama sonrası ilgili vitrin ve liste önbelleklerini temizler."""
    for slug in slugs:
        if slug:
            storefront_cache.delete(store_slug_cache_key(slug))
    storefront_cache.delete_prefix("stores:list:")


def category_list_cache_key(*, view: str) -> str:
    """Herkese açık kategori ağacı veya düz listesi için önbellek anahtarı üretir."""
    return f"categories:public:view={view.strip().lower()}"


def invalidate_category_cache() -> None:
    """Kategori ekleme/güncelleme/pasife alma sonrası tüm kategori önbelleğini temizler."""
    category_cache.delete_prefix("categories:")
