/**
 * Pazarist Akıllı Ürün Süzgeci, 72 Saat Bekleme Listesi, Sepet, Sipariş,
 * Değerlendirme, Soru-Cevap ve Bildirim API İstemcisi (ES2023+)
 */

import {
  CART_ENDPOINTS,
  FAVORITE_ENDPOINTS,
  NOTIFICATION_ENDPOINTS,
  ORDER_ENDPOINTS,
  PRODUCT_ENDPOINTS,
  QUESTION_ENDPOINTS,
  SMART_FILTER_ENDPOINTS,
  STORE_ENDPOINTS,
  WAITLIST_ENDPOINTS,
} from "../config.js";
import { getAccessToken } from "./auth.js";
import { apiDelete, apiGet, apiPatch, apiPost, buildQueryString } from "./client.js";

/* --- Akıllı Ürün Süzgeci & 72 Saat Bekleme Listesi --- */

export async function evaluateSmartFilter(input) {
  const res = await apiPost(SMART_FILTER_ENDPOINTS.evaluate, input, { auth: true });
  return res.data;
}

export async function listSmartFilterHistory({ page = 1, limit = 20 } = {}) {
  return apiGet(`${SMART_FILTER_ENDPOINTS.history}${buildQueryString({ page, limit })}`, {
    auth: true,
  });
}

export async function getSmartFilterSummary() {
  const res = await apiGet(SMART_FILTER_ENDPOINTS.summary, { auth: true });
  return res.data;
}

export async function addToWaitlist({ product_id, score_id = null, note = null }) {
  const body = { product_id };
  if (score_id) body.score_id = score_id;
  if (note) body.note = note;
  const res = await apiPost(WAITLIST_ENDPOINTS.create, body, { auth: true });
  return res.data;
}

export async function listWaitlist({ page = 1, limit = 20, status = "" } = {}) {
  return apiGet(`${WAITLIST_ENDPOINTS.list}${buildQueryString({ page, limit, status })}`, {
    auth: true,
  });
}

export async function decideWaitlistItem(itemId, decision) {
  const res = await apiPatch(WAITLIST_ENDPOINTS.decision(itemId), { decision }, { auth: true });
  return res.data;
}

export async function deleteWaitlistItem(itemId) {
  const res = await apiDelete(WAITLIST_ENDPOINTS.byId(itemId), { auth: true });
  return res.data;
}

/* --- Sepet & Sipariş --- */

export async function getMyCart() {
  const res = await apiGet(CART_ENDPOINTS.get, { auth: true });
  return res.data;
}

export async function addCartItem(productId, quantity = 1) {
  const res = await apiPost(
    CART_ENDPOINTS.addItem,
    { product_id: Number(productId), quantity: Number(quantity) },
    { auth: true }
  );
  return res;
}

export async function updateCartItem(itemId, quantity) {
  const res = await apiPatch(
    CART_ENDPOINTS.itemById(itemId),
    { quantity: Number(quantity) },
    { auth: true }
  );
  return res.data;
}

export async function deleteCartItem(itemId) {
  const res = await apiDelete(CART_ENDPOINTS.itemById(itemId), { auth: true });
  return res.data;
}

export async function createOrder(orderInput) {
  const res = await apiPost(ORDER_ENDPOINTS.create, orderInput, { auth: true });
  return res;
}

export async function listMyOrders({ page = 1, limit = 20, status = "" } = {}) {
  return apiGet(`${ORDER_ENDPOINTS.myList}${buildQueryString({ page, limit, status })}`, {
    auth: true,
  });
}

export async function cancelMyOrder(orderId) {
  const res = await apiPatch(ORDER_ENDPOINTS.cancel(orderId), {}, { auth: true });
  return res;
}

export async function listMerchantOrders({ page = 1, limit = 20, status = "" } = {}) {
  return apiGet(`${STORE_ENDPOINTS.myOrders}${buildQueryString({ page, limit, status })}`, {
    auth: true,
  });
}

export async function updateMerchantOrderStatus(orderId, status) {
  const res = await apiPatch(
    STORE_ENDPOINTS.myOrderStatus(orderId),
    { status },
    { auth: true }
  );
  return res;
}

/* --- Değerlendirmeler, Soru-Cevap ve Bildirimler --- */

export async function createOrderReview(orderId, { rating, comment }) {
  const res = await apiPost(
    ORDER_ENDPOINTS.review(orderId),
    { rating: Number(rating), comment },
    { auth: true }
  );
  return res;
}

export async function listStoreReviews(slug, { page = 1, limit = 10, rating = "" } = {}) {
  return apiGet(
    `${STORE_ENDPOINTS.reviewsBySlug(slug)}${buildQueryString({ page, limit, rating })}`
  );
}

export async function listProductQuestions(productId, { page = 1, limit = 10 } = {}) {
  return apiGet(`${PRODUCT_ENDPOINTS.questions(productId)}${buildQueryString({ page, limit })}`);
}

export async function askProductQuestion(productId, questionText) {
  const res = await apiPost(
    PRODUCT_ENDPOINTS.questions(productId),
    { question_text: questionText },
    { auth: true }
  );
  return res;
}

export async function listMyQuestions({ page = 1, limit = 20 } = {}) {
  return apiGet(`${QUESTION_ENDPOINTS.myList}${buildQueryString({ page, limit })}`, {
    auth: true,
  });
}

export async function listMerchantQuestions({ page = 1, limit = 20, status = "" } = {}) {
  return apiGet(`${STORE_ENDPOINTS.myQuestions}${buildQueryString({ page, limit, status })}`, {
    auth: true,
  });
}

export async function answerMerchantQuestion(questionId, { answer_text, is_public = true }) {
  const res = await apiPatch(
    STORE_ENDPOINTS.answerQuestion(questionId),
    { answer_text, is_public },
    { auth: true }
  );
  return res;
}

export async function listNotifications({ page = 1, limit = 20, unread_only = false } = {}) {
  return apiGet(
    `${NOTIFICATION_ENDPOINTS.list}${buildQueryString({
      page,
      limit,
      unread_only: unread_only ? "true" : "",
    })}`,
    { auth: true }
  );
}

export async function getUnreadNotificationCount() {
  const res = await apiGet(NOTIFICATION_ENDPOINTS.unreadCount, { auth: true });
  return res.data?.unread_count ?? 0;
}

export async function markNotificationRead(notificationId) {
  const res = await apiPatch(NOTIFICATION_ENDPOINTS.readOne(notificationId), {}, { auth: true });
  return res.data;
}

export async function markAllNotificationsRead() {
  const res = await apiPatch(NOTIFICATION_ENDPOINTS.readAll, {}, { auth: true });
  return res;
}

/* --- Favori Mağazalar, Favori Ürünler, Stok Bildirimi & QR Afiş --- */

export async function addFavoriteStore(storeId) {
  return apiPost(FAVORITE_ENDPOINTS.storeById(storeId), {}, { auth: true });
}

export async function removeFavoriteStore(storeId) {
  return apiDelete(FAVORITE_ENDPOINTS.storeById(storeId), { auth: true });
}

export async function listFavoriteStores({ page = 1, limit = 20 } = {}) {
  return apiGet(`${FAVORITE_ENDPOINTS.stores}${buildQueryString({ page, limit })}`, {
    auth: true,
  });
}

export async function addFavoriteProduct(productId) {
  return apiPost(FAVORITE_ENDPOINTS.productById(productId), {}, { auth: true });
}

export async function removeFavoriteProduct(productId) {
  return apiDelete(FAVORITE_ENDPOINTS.productById(productId), { auth: true });
}

export async function listFavoriteProducts({ page = 1, limit = 20 } = {}) {
  return apiGet(`${FAVORITE_ENDPOINTS.products}${buildQueryString({ page, limit })}`, {
    auth: true,
  });
}

export async function requestStockAlert(productId) {
  return apiPost(PRODUCT_ENDPOINTS.stockAlert(productId), {}, { auth: true });
}

export async function fetchMerchantQrPoster({ target = "vitrin", format = "png" } = {}) {
  const token = getAccessToken();
  const url = `${STORE_ENDPOINTS.myQrPoster}${buildQueryString({ target, format })}`;
  const res = await fetch(url, {
    method: "GET",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    credentials: "include",
  });
  if (!res.ok) {
    throw new Error("QR vitrin afişi oluşturulamadı. Lütfen tekrar deneyin.");
  }
  const blob = await res.blob();
  const ext = format === "svg" ? "svg" : "png";
  const filename = `pazarist-${target}-qr.${ext}`;
  return { blob, filename };
}
