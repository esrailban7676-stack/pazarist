/**
 * Pazarist Şeffaf Fiyat Geçmişi, Sadakat Kuponları ve Arka Raf Fırsat Paketleri API İstemcisi
 */
import { CART_ENDPOINTS, PRODUCT_ENDPOINTS, STORE_ENDPOINTS } from "../config.js";
import { apiGet, apiPatch, apiPost, buildQueryString } from "./client.js";

export async function getProductPriceHistory(productId) {
  const res = await apiGet(PRODUCT_ENDPOINTS.priceHistory(productId));
  return res.data;
}

export async function applyCartCoupon({ code, store_id = null }) {
  const body = { code: String(code || "").trim() };
  if (store_id) body.store_id = Number(store_id);
  const res = await apiPost(CART_ENDPOINTS.applyCoupon, body, { auth: true });
  return res.data;
}

export async function listStoreBundles(slug, { page = 1, limit = 12 } = {}) {
  return apiGet(`${STORE_ENDPOINTS.bundlesBySlug(slug)}${buildQueryString({ page, limit })}`);
}

export async function createMyCoupon(payload) {
  const res = await apiPost(STORE_ENDPOINTS.myCoupons, payload, { auth: true });
  return res;
}

export async function listMyCoupons({ page = 1, limit = 20, active_only = null } = {}) {
  return apiGet(`${STORE_ENDPOINTS.myCoupons}${buildQueryString({ page, limit, active_only })}`, {
    auth: true,
  });
}

export async function deactivateMyCoupon(couponId) {
  const res = await apiPatch(STORE_ENDPOINTS.deactivateCoupon(couponId), {}, { auth: true });
  return res;
}

export async function createMyBundle(payload) {
  const res = await apiPost(STORE_ENDPOINTS.myBundles, payload, { auth: true });
  return res;
}

export async function listMyBundles({ page = 1, limit = 20 } = {}) {
  return apiGet(`${STORE_ENDPOINTS.myBundles}${buildQueryString({ page, limit })}`, {
    auth: true,
  });
}

export async function deactivateMyBundle(bundleId) {
  const res = await apiPatch(STORE_ENDPOINTS.deactivateBundle(bundleId), {}, { auth: true });
  return res;
}
