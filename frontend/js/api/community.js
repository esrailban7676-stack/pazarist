/**
 * Pazarist Askıda Mahalle ve Yerel Topluluk Koleksiyonları API İstemcisi
 */
import { apiRequest } from "./client.js";

export async function listAskidaItems({
  city = "",
  district = "",
  neighborhood = "",
  page = 1,
  limit = 12,
} = {}) {
  const params = new URLSearchParams();
  if (city) params.set("city", city);
  if (district) params.set("district", district);
  if (neighborhood) params.set("neighborhood", neighborhood);
  params.set("page", String(page));
  params.set("limit", String(limit));
  return apiRequest(`/askida?${params.toString()}`, { auth: false });
}

export async function suspendProduct({ product_id, quantity = 1, is_anonymous = true }) {
  return apiRequest("/askida", {
    method: "POST",
    body: {
      product_id: Number(product_id),
      quantity: Number(quantity),
      is_anonymous: Boolean(is_anonymous),
    },
  });
}

export async function claimAskidaItem(itemId) {
  return apiRequest(`/askida/${Number(itemId)}/claim`, {
    method: "POST",
  });
}

export async function redeemAskidaCode(claimCode) {
  return apiRequest("/stores/me/askida/redeem", {
    method: "POST",
    body: { claim_code: String(claimCode || "").trim().toUpperCase() },
  });
}

export async function listCollections({
  city = "",
  district = "",
  page = 1,
  limit = 6,
} = {}) {
  const params = new URLSearchParams();
  if (city) params.set("city", city);
  if (district) params.set("district", district);
  params.set("page", String(page));
  params.set("limit", String(limit));
  return apiRequest(`/collections?${params.toString()}`, { auth: false });
}

export async function getCollectionDetail(slug) {
  return apiRequest(`/collections/${encodeURIComponent(slug)}`, { auth: false });
}
