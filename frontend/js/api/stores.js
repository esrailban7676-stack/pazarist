/**
 * Pazarist Yerel Esnaf Mağaza ve Dijital Vitrin API İstemci Yardımcıları (JavaScript ES2023+)
 *
 * - Herkese açık vitrin okuma uç noktaları (liste ve slug bazlı vitrin başlığı)
 * - Esnaf mağaza yönetimi (oluşturma, güncelleme, görünürlük ve analitik özet)
 * - Admin mağaza doğrulama kuyruğu ve onay/red işlemleri
 * - XSS riskli DOM işlemleri içermez; yalnızca güvenli JSON veri sözleşmeleri döndürür.
 */

import { ADMIN_ENDPOINTS, STORE_ENDPOINTS } from "../config.js";
import { AuthApiError, authorizedFetch, getAccessToken } from "./auth.js";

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
 * @param {{ signal?: AbortSignal, src?: string }} [options]
 */
export async function getStoreBySlug(slug, options = {}) {
  const { src, ...fetchOptions } = options;
  const query = src === "qr_vitrin" || src === "qr_arka_raf" ? `?src=${encodeURIComponent(src)}` : "";
  const payload = await fetchPublicJson(`${STORE_ENDPOINTS.bySlug(slug)}${query}`, fetchOptions);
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

function buildDateQuery(params = {}) {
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
 * Esnafın seçilen tarih aralığındaki BI genel bakış verilerini getirir.
 * @param {{ start_date?: string, end_date?: string }} [params]
 */
export async function getMerchantAnalyticsOverview(params = {}) {
  const payload = await authorizedFetch(
    `${STORE_ENDPOINTS.myAnalyticsOverview}${buildDateQuery(params)}`,
    { method: "GET" }
  );
  return payload.data;
}

/**
 * 'Arka Raftan Sergile' ürünlerinin dönüşüm ve ek gelir raporunu getirir.
 * @param {{ start_date?: string, end_date?: string }} [params]
 */
export async function getMerchantBackShelfImpact(params = {}) {
  const payload = await authorizedFetch(
    `${STORE_ENDPOINTS.myBackShelfImpact}${buildDateQuery(params)}`,
    { method: "GET" }
  );
  return payload.data;
}

/**
 * Ürün performans ve stok devir hızı içgörülerini sayfalı olarak getirir.
 * @param {{ start_date?: string, end_date?: string, insight_type?: string, page?: number, limit?: number }} [params]
 */
export async function getMerchantProductInsights(params = {}) {
  return authorizedFetch(
    `${STORE_ENDPOINTS.myProductInsights}${buildDateQuery(params)}`,
    { method: "GET" }
  );
}

/**
 * Güvenli (UTF-8 BOM + Formula Injection korumalı) CSV raporunu indirir.
 * @param {{ type: "orders" | "inventory", start_date?: string, end_date?: string }} options
 */
export async function downloadMerchantCsvReport({ type, start_date, end_date }) {
  const baseUrl =
    type === "inventory"
      ? STORE_ENDPOINTS.myInventoryCsv
      : `${STORE_ENDPOINTS.myOrdersCsv}${buildDateQuery({ start_date, end_date })}`;

  const token = getAccessToken();
  const headers = { Accept: "text/csv" };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(baseUrl, { method: "GET", headers });
  } catch {
    throw new AuthApiError("Rapor indirilirken sunucuya bağlanılamadı.", {
      status: 0,
      errorCode: "NETWORK_ERROR",
    });
  }

  if (!response.ok) {
    throw new AuthApiError("CSV raporu oluşturulamadı. Lütfen oturumunuzu ve tarih aralığını kontrol edin.", {
      status: response.status,
      errorCode: `HTTP_${response.status}`,
    });
  }

  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="([^"]+)"/i);
  const filename =
    match?.[1] || (type === "inventory" ? "pazarist-envanter.csv" : "pazarist-siparisler.csv");

  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
  return filename;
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

/**
 * Esnafın kendi mağazası için PNG/SVG QR kod afişini indirilebilir Blob olarak getirir.
 * @param {{ target?: "vitrin" | "arka_raf", format?: "png" | "svg", mode?: "poster" | "qr" }} [params]
 */
export async function fetchMyStoreQrPoster({
  target = "vitrin",
  format = "png",
  mode = "poster",
} = {}) {
  const search = new URLSearchParams({ target, format, mode });
  const token = getAccessToken();
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  const response = await fetch(`${STORE_ENDPOINTS.myQrPoster}?${search.toString()}`, {
    method: "GET",
    headers,
  });
  if (!response.ok) {
    throw new AuthApiError("QR vitrin afişi üretilemedi. Lütfen mağaza profilinizi kontrol edin.", {
      status: response.status,
      errorCode: `HTTP_${response.status}`,
    });
  }
  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="([^"]+)"/);
  const filename = match ? match[1] : `pazarist-qr-${target}.${format}`;
  return { blob, filename };
}
