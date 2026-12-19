/**
 * Pazarist Yerel Esnaf Mağaza ve Dijital Vitrin API İstemci Yardımcıları (JavaScript ES2023+)
 *
 * - Herkese açık vitrin okuma uç noktaları (liste ve slug bazlı vitrin başlığı)
 * - Esnaf mağaza yönetimi (oluşturma, güncelleme, görünürlük ve analitik özet)
 * - Admin mağaza doğrulama kuyruğu ve onay/red işlemleri
 * - XSS riskli DOM işlemleri içermez; yalnızca güvenli JSON veri sözleşmeleri döndürür.
 */

import { ADMIN_ENDPOINTS, STORE_ENDPOINTS } from "../config.js";
import { AuthApiError, authorizedFetch } from "./auth.js";

/**
 * @param {string} url
 * @param {{ signal?: AbortSignal }} [options]
 */
async function fetchPublicJson(url, { signal } = {}) {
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
    throw new AuthApiError(
      payload?.message || "Mağaza bilgileri alınamadı. Lütfen daha sonra tekrar deneyin.",
      {
        status: response.status,
        errorCode: payload?.error_code || `HTTP_${response.status}`,
        details: Array.isArray(payload?.details) ? payload.details : [],
      }
    );
  }

  return payload;
}

/**
 * Herkese açık yayındaki mağazaları sayfalamalı olarak listeler (`GET /api/v1/stores`).
 * @param {{ page?: number, limit?: number, city?: string, district?: string, verified_only?: boolean, offers_pickup?: boolean, offers_local_delivery?: boolean, signal?: AbortSignal }} [params]
 */
export async function listPublicStores(params = {}) {
  const { signal, ...query } = params;
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const suffix = search.toString() ? `?${search.toString()}` : "";
  return fetchPublicJson(`${STORE_ENDPOINTS.list}${suffix}`, { signal });
}

/**
 * Benzersiz slug ile herkese açık dijital vitrin başlığını getirir (`GET /api/v1/stores/{slug}`).
 * @param {string} slug
 * @param {{ signal?: AbortSignal }} [options]
 */
export async function getStoreBySlug(slug, options = {}) {
  const { src, ...fetchOpts } = options;
  const qs = src === "qr_vitrin" || src === "qr_arka_raf" ? `?src=${encodeURIComponent(src)}` : "";
  const payload = await fetchPublicJson(`${STORE_ENDPOINTS.bySlug(slug)}${qs}`, fetchOpts);
  return payload.data;
}

/**
 * Esnaf için yeni mağaza oluşturur (`POST /api/v1/stores`).
 * @param {Record<string, unknown>} storeInput
 */
export async function createStore(storeInput) {
  const payload = await authorizedFetch(STORE_ENDPOINTS.create, {
    method: "POST",
    body: JSON.stringify(storeInput),
  });
  return payload.data;
}

/**
 * Oturumdaki esnafın kendi mağazasını getirir (`GET /api/v1/stores/me`).
 */
export async function getMyStore() {
  const payload = await authorizedFetch(STORE_ENDPOINTS.me, { method: "GET" });
  return payload.data;
}

/**
 * Oturumdaki esnafın kendi mağazasını günceller (`PATCH /api/v1/stores/me`).
 * @param {Record<string, unknown>} patchInput
 */
export async function updateMyStore(patchInput) {
  const payload = await authorizedFetch(STORE_ENDPOINTS.me, {
    method: "PATCH",
    body: JSON.stringify(patchInput),
  });
  return payload.data;
}

/**
 * Mağaza vitrinini yayına alır veya geçici kapalı moda çeker (`PATCH /api/v1/stores/me/visibility`).
 * @param {boolean} isPublished
 */
export async function updateMyStoreVisibility(isPublished) {
  const payload = await authorizedFetch(STORE_ENDPOINTS.myVisibility, {
    method: "PATCH",
    body: JSON.stringify({ is_published: Boolean(isPublished) }),
  });
  return payload.data;
}

/**
 * Esnafın temel vitrin analitik özetini getirir (`GET /api/v1/stores/me/analytics`).
 */
export async function getMyStoreAnalytics() {
  const payload = await authorizedFetch(STORE_ENDPOINTS.myAnalytics, { method: "GET" });
  return payload.data;
}

/**
 * Admin için onay bekleyen mağazaları listeler (`GET /api/v1/admin/stores/pending`).
 * @param {{ page?: number, limit?: number }} [params]
 */
export async function listPendingStores({ page = 1, limit = 20 } = {}) {
  const search = new URLSearchParams({ page: String(page), limit: String(limit) });
  return authorizedFetch(`${ADMIN_ENDPOINTS.pendingStores}?${search.toString()}`, {
    method: "GET",
  });
}

/**
 * Admin tarafından mağaza başvurusunu onaylar veya reddeder (`PATCH /api/v1/admin/stores/{storeId}/verify`).
 * @param {number} storeId
 * @param {{ status: "onaylandi" | "reddedildi", rejection_reason?: string, admin_note?: string }} decision
 */
export async function verifyStore(storeId, decision) {
  const payload = await authorizedFetch(ADMIN_ENDPOINTS.verifyStore(storeId), {
    method: "PATCH",
    body: JSON.stringify(decision),
  });
  return payload.data;
}
