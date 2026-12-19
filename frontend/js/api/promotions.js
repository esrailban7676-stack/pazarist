/**
 * Pazarist Kampanya, Şeffaf Fiyat Geçmişi, Sadakat Kuponları ve Arka Raf Fırsat Paketleri API İstemcisi
 */
import { CART_ENDPOINTS, PRODUCT_ENDPOINTS, STORE_ENDPOINTS } from "../config.js";
import { AuthApiError, authorizedFetch } from "./auth.js";

async function parseJsonOrThrow(response, fallbackMessage) {
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (!response.ok || !payload?.success) {
    throw new AuthApiError(payload?.message || fallbackMessage, {
      status: response.status,
      errorCode: payload?.error_code || `HTTP_${response.status}`,
      details: Array.isArray(payload?.details) ? payload.details : [],
    });
  }
  return payload;
}

/** Ürünün son 30 gün şeffaf fiyat geçmişini ve sahte indirim denetimini getirir. */
export async function getProductPriceHistory(productId, { signal } = {}) {
  const response = await fetch(PRODUCT_ENDPOINTS.priceHistory(productId), {
    method: "GET",
    headers: { Accept: "application/json" },
    signal,
  });
  const payload = await parseJsonOrThrow(
    response,
    "Ürün fiyat geçmişi alınamadı. Lütfen daha sonra tekrar deneyin."
  );
  return payload.data;
}

/** Sepete kupon kodu uygular ve sunucu tarafında indirim hesaplar. */
export async function applyCouponToCart({ code, store_id = null }) {
  const response = await authorizedFetch(CART_ENDPOINTS.applyCoupon, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code, store_id }),
  });
  const payload = await parseJsonOrThrow(
    response,
    "Kupon kodu uygulanamadı. Kodu kontrol edip tekrar deneyin."
  );
  return payload.data;
}

/** Esnafın kendi mağazası için sadakat kuponu oluşturur. */
export async function createMerchantCoupon(body) {
  const response = await authorizedFetch(STORE_ENDPOINTS.myCoupons, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await parseJsonOrThrow(response, "Sadakat kuponu oluşturulamadı.");
  return payload.data;
}

/** Esnafın kendi mağazasındaki kuponları sayfalı listeler. */
export async function listMerchantCoupons({ page = 1, limit = 20 } = {}) {
  const url = `${STORE_ENDPOINTS.myCoupons}?page=${encodeURIComponent(page)}&limit=${encodeURIComponent(limit)}`;
  const response = await authorizedFetch(url, { method: "GET" });
  const payload = await parseJsonOrThrow(response, "Kupon listesi alınamadı.");
  return { items: payload.items || [], pagination: payload.pagination };
}

/** Esnafın kendi kuponunu pasife alır. */
export async function deactivateMerchantCoupon(couponId) {
  const response = await authorizedFetch(STORE_ENDPOINTS.deactivateCoupon(couponId), {
    method: "PATCH",
  });
  const payload = await parseJsonOrThrow(response, "Kupon pasife alınamadı.");
  return payload.data;
}

/** Esnafın Arka Raf Fırsat Paketi oluşturmasını sağlar. */
export async function createMerchantBundle(body) {
  const response = await authorizedFetch(STORE_ENDPOINTS.myBundles, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await parseJsonOrThrow(response, "Fırsat paketi oluşturulamadı.");
  return payload.data;
}

/** Esnafın kendi mağazasındaki fırsat paketlerini sayfalı listeler. */
export async function listMerchantBundles({ page = 1, limit = 20 } = {}) {
  const url = `${STORE_ENDPOINTS.myBundles}?page=${encodeURIComponent(page)}&limit=${encodeURIComponent(limit)}`;
  const response = await authorizedFetch(url, { method: "GET" });
  const payload = await parseJsonOrThrow(response, "Fırsat paketleri alınamadı.");
  return { items: payload.items || [], pagination: payload.pagination };
}

/** Herkese açık mağaza fırsat paketlerini listeler. */
export async function listPublicStoreBundles(slug, { page = 1, limit = 12, signal } = {}) {
  const url = `${STORE_ENDPOINTS.bundlesBySlug(slug)}?page=${encodeURIComponent(page)}&limit=${encodeURIComponent(limit)}`;
  const response = await fetch(url, {
    method: "GET",
    headers: { Accept: "application/json" },
    signal,
  });
  const payload = await parseJsonOrThrow(response, "Mağaza fırsat paketleri alınamadı.");
  return { items: payload.items || [], pagination: payload.pagination };
}
