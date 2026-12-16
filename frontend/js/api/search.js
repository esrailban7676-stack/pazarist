/**
 * Pazarist Konum Referansları, Esnaf Keşfi ve Çok Kriterli Ürün Arama API İstemcisi (ES2023+)
 *
 * - İl / İlçe / Mahalle referans uç noktaları
 * - Konum bazlı yerel esnaf keşfi (`GET /api/v1/discover/stores`)
 * - Çok kriterli ürün arama ve filtreleme (`GET /api/v1/search/products`)
 * - En az 300 ms debounce + AbortController ile eşzamanlı istek iptali
 * - XSS riskli DOM manipülasyonu içermez; yalnızca güvenli JSON veri sözleşmeleri döndürür.
 */

import {
  DISCOVER_ENDPOINTS,
  LOCATION_ENDPOINTS,
  SEARCH_ENDPOINTS,
} from "../config.js";
import { AuthApiError } from "./auth.js";
import {
  MIN_SEARCH_DEBOUNCE_MS,
  createDebouncedAbortable,
} from "../utils/debounce.js";

/**
 * Boş/tanımsız alanları atlayarak güvenli URL sorgu dizesi oluşturur.
 * @param {Record<string, unknown>} [params]
 */
export function buildSearchQueryString(params = {}) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

/**
 * @param {string} url
 * @param {{ signal?: AbortSignal, fallbackMessage?: string }} [options]
 */
async function fetchSearchJson(url, { signal, fallbackMessage } = {}) {
  let response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw err;
    }
    throw new AuthApiError(
      "Sunucuya bağlanılamadı. İnternet bağlantınızı veya backend servisini kontrol edip tekrar deneyin.",
      { status: 0, errorCode: "NETWORK_ERROR" }
    );
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok || !payload?.success) {
    const firstDetail =
      Array.isArray(payload?.details) && payload.details.length > 0
        ? payload.details[0]?.message
        : null;
    throw new AuthApiError(
      firstDetail ||
        payload?.message ||
        fallbackMessage ||
        "Arama sonuçları alınamadı. Lütfen filtrelerinizi kontrol edip tekrar deneyin.",
      {
        status: response.status,
        errorCode: payload?.error_code || `HTTP_${response.status}`,
        details: Array.isArray(payload?.details) ? payload.details : [],
      }
    );
  }

  return payload;
}

/** Aktif illeri getirir (`GET /api/v1/locations/cities`). */
export async function listCities({ signal } = {}) {
  const payload = await fetchSearchJson(LOCATION_ENDPOINTS.cities, {
    signal,
    fallbackMessage: "İl listesi alınamadı.",
  });
  return payload.data;
}

/** Seçilen ilin ilçelerini getirir (`GET /api/v1/locations/districts?city=...`). */
export async function listDistricts(city, { signal } = {}) {
  const payload = await fetchSearchJson(
    `${LOCATION_ENDPOINTS.districts}${buildSearchQueryString({ city })}`,
    {
      signal,
      fallbackMessage: "İlçe listesi alınamadı.",
    }
  );
  return payload.data;
}

/** Seçilen il ve ilçenin mahallelerini getirir (`GET /api/v1/locations/neighborhoods`). */
export async function listNeighborhoods(city, district, { signal } = {}) {
  const payload = await fetchSearchJson(
    `${LOCATION_ENDPOINTS.neighborhoods}${buildSearchQueryString({ city, district })}`,
    {
      signal,
      fallbackMessage: "Mahalle listesi alınamadı.",
    }
  );
  return payload.data;
}

/**
 * Konum ve teslimat kriterlerine göre yerel esnafları keşfeder (`GET /api/v1/discover/stores`).
 * @param {{
 *   city?: string,
 *   district?: string,
 *   neighborhood?: string,
 *   verified_only?: boolean,
 *   delivery_type?: "gel_al" | "yerel_teslimat",
 *   q?: string,
 *   page?: number,
 *   limit?: number,
 *   signal?: AbortSignal,
 * }} [params]
 */
export async function discoverStores(params = {}) {
  const { signal, ...query } = params;
  return fetchSearchJson(
    `${DISCOVER_ENDPOINTS.stores}${buildSearchQueryString(query)}`,
    {
      signal,
      fallbackMessage: "Yerel esnaflar listelenirken bir hata oluştu.",
    }
  );
}

/**
 * Çok kriterli ürün araması yapar (`GET /api/v1/search/products`).
 * @param {{
 *   q?: string,
 *   city?: string,
 *   district?: string,
 *   neighborhood?: string,
 *   category_id?: number,
 *   min_price?: number | string,
 *   max_price?: number | string,
 *   visibility?: "vitrin" | "arka_raf" | "all",
 *   in_stock_only?: boolean,
 *   verified_store_only?: boolean,
 *   delivery_type?: "gel_al" | "yerel_teslimat",
 *   sort?: "newest" | "price_asc" | "price_desc" | "rating_desc",
 *   page?: number,
 *   limit?: number,
 *   signal?: AbortSignal,
 * }} [params]
 */
export async function searchProducts(params = {}) {
  const { signal, ...query } = params;
  return fetchSearchJson(
    `${SEARCH_ENDPOINTS.products}${buildSearchQueryString(query)}`,
    {
      signal,
      fallbackMessage: "Ürün araması tamamlanamadı.",
    }
  );
}

/**
 * Aktif filtre etiketlerinden (chips) biri kaldırıldığında güncel filtre nesnesini üretir.
 * @param {Record<string, unknown>} currentParams
 * @param {string} chipKey
 */
export function removeFilterChip(currentParams, chipKey) {
  const next = { ...currentParams, page: 1 };
  if (chipKey === "city") {
    delete next.city;
    delete next.district;
    delete next.neighborhood;
  } else if (chipKey === "district") {
    delete next.district;
    delete next.neighborhood;
  } else if (chipKey === "price_range") {
    delete next.min_price;
    delete next.max_price;
  } else if (chipKey === "visibility") {
    next.visibility = "all";
  } else if (chipKey === "in_stock_only") {
    next.in_stock_only = false;
  } else if (chipKey === "verified_store_only") {
    next.verified_store_only = true;
  } else if (chipKey === "verified_only") {
    next.verified_only = true;
  } else {
    delete next[chipKey];
  }
  return next;
}

/**
 * Canlı ürün arama denetleyicisi: en az 300 ms debounce + önceki isteği AbortController ile iptal.
 *
 * @param {{
 *   delayMs?: number,
 *   onLoading?: (isLoading: boolean) => void,
 *   onSuccess?: (response: Record<string, unknown>) => void,
 *   onError?: (error: Error) => void,
 * }} [options]
 */
export function createLiveProductSearcher({
  delayMs = MIN_SEARCH_DEBOUNCE_MS,
  onLoading,
  onSuccess,
  onError,
} = {}) {
  let lastParams = {};
  const runner = createDebouncedAbortable(
    async ([params], signal) => {
      onLoading?.(true);
      try {
        const result = await searchProducts({ ...params, signal });
        onSuccess?.(result);
        return result;
      } finally {
        if (!signal.aborted) {
          onLoading?.(false);
        }
      }
    },
    { delayMs, minDelayMs: MIN_SEARCH_DEBOUNCE_MS }
  );

  return Object.freeze({
    search(params = {}) {
      lastParams = { ...params };
      return runner.run(lastParams).catch((err) => {
        if (err?.name === "AbortError") {
          return null;
        }
        onLoading?.(false);
        onError?.(err);
        throw err;
      });
    },
    cancel() {
      runner.cancel();
      onLoading?.(false);
    },
    pending: () => runner.pending(),
    delayMs: runner.delayMs,
    getLastParams: () => ({ ...lastParams }),
  });
}

/**
 * Canlı konum bazlı esnaf keşif denetleyicisi: en az 300 ms debounce + AbortController iptal.
 *
 * @param {{
 *   delayMs?: number,
 *   onLoading?: (isLoading: boolean) => void,
 *   onSuccess?: (response: Record<string, unknown>) => void,
 *   onError?: (error: Error) => void,
 * }} [options]
 */
export function createLiveStoreDiscoverer({
  delayMs = MIN_SEARCH_DEBOUNCE_MS,
  onLoading,
  onSuccess,
  onError,
} = {}) {
  let lastParams = {};
  const runner = createDebouncedAbortable(
    async ([params], signal) => {
      onLoading?.(true);
      try {
        const result = await discoverStores({ ...params, signal });
        onSuccess?.(result);
        return result;
      } finally {
        if (!signal.aborted) {
          onLoading?.(false);
        }
      }
    },
    { delayMs, minDelayMs: MIN_SEARCH_DEBOUNCE_MS }
  );

  return Object.freeze({
    discover(params = {}) {
      lastParams = { ...params };
      return runner.run(lastParams).catch((err) => {
        if (err?.name === "AbortError") {
          return null;
        }
        onLoading?.(false);
        onError?.(err);
        throw err;
      });
    },
    cancel() {
      runner.cancel();
      onLoading?.(false);
    },
    pending: () => runner.pending(),
    delayMs: runner.delayMs,
    getLastParams: () => ({ ...lastParams }),
  });
}
