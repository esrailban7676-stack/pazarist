/**
 * Pazarist Fiyat Geçmişi, Kupon ve Fırsat Paketi API İstemcisi
 */
import { CART_ENDPOINTS, PRODUCT_ENDPOINTS, STORE_ENDPOINTS } from "../config.js";
import { apiGet, apiPatch, apiPost, buildQueryString } from "./client.js";

const AUTH = { auth: true };

/** Ürünün son 30 günlük fiyat geçmişi ve indirim denetimi. */
export async function getProductPriceHistory(productId) {
  return (await apiGet(PRODUCT_ENDPOINTS.priceHistory(productId))).data;
}

/** Kuponu sunucuda dener; indirimi sunucu hesaplar. */
export async function applyCouponToCart({ code, store_id = null }) {
  return (await apiPost(CART_ENDPOINTS.applyCoupon, { code, store_id }, AUTH)).data;
}

export function createMerchantCoupon(input) {
  return apiPost(STORE_ENDPOINTS.myCoupons, input, AUTH);
}

export function listMerchantCoupons(params = {}) {
  return apiGet(`${STORE_ENDPOINTS.myCoupons}${buildQueryString(params)}`, AUTH);
}

export function deactivateMerchantCoupon(couponId) {
  return apiPatch(STORE_ENDPOINTS.deactivateCoupon(couponId), {}, AUTH);
}

export function createMerchantBundle(input) {
  return apiPost(STORE_ENDPOINTS.myBundles, input, AUTH);
}

export function listMerchantBundles(params = {}) {
  return apiGet(`${STORE_ENDPOINTS.myBundles}${buildQueryString(params)}`, AUTH);
}

export function listPublicStoreBundles(slug, params = {}) {
  return apiGet(`${STORE_ENDPOINTS.bundlesBySlug(slug)}${buildQueryString(params)}`);
}
