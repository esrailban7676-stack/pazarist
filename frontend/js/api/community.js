/**
 * Pazarist Mahalle API İstemcisi: Var mı?, favoriler, kumbara, Askıda Mahalle ve seçkiler
 */
import {
  ASKIDA_ENDPOINTS,
  COLLECTION_ENDPOINTS,
  DEMAND_ENDPOINTS,
  FAVORITE_ENDPOINTS,
  SAVINGS_ENDPOINTS,
} from "../config.js";
import { apiDelete, apiGet, apiPatch, apiPost, apiPut, buildQueryString } from "./client.js";

const AUTH = { auth: true };

/* --- Mahallede var mı? --- */

/** Açık talepler; giriş yapılmışsa kullanıcının görmeye yetkili olduğu teklifler de gelir. */
export function listDemands(params = {}, { signedIn = false } = {}) {
  return apiGet(`${DEMAND_ENDPOINTS.list}${buildQueryString(params)}`, { auth: signedIn });
}

export function listMyDemands(params = {}) {
  return apiGet(`${DEMAND_ENDPOINTS.mine}${buildQueryString(params)}`, AUTH);
}

export function createDemand(input) {
  return apiPost(DEMAND_ENDPOINTS.list, input, AUTH);
}

export function submitOffer(demandId, input) {
  return apiPost(DEMAND_ENDPOINTS.offers(demandId), input, AUTH);
}

export function updateMyOffer(demandId, input) {
  return apiPut(DEMAND_ENDPOINTS.myOffer(demandId), input, AUTH);
}

export function acceptOffer(demandId, offerId) {
  return apiPatch(DEMAND_ENDPOINTS.accept(demandId, offerId), {}, AUTH);
}

export function closeDemand(demandId) {
  return apiPatch(DEMAND_ENDPOINTS.close(demandId), {}, AUTH);
}

/* --- Favori dükkânlar --- */

export function listFavorites(params = {}) {
  return apiGet(`${FAVORITE_ENDPOINTS.cards}${buildQueryString(params)}`, AUTH);
}

/** Müşterinin takip ettiği dükkânların kimlikleri (kalpleri doldurmak için). */
export async function getFavoriteIds(user) {
  if (user?.role !== "musteri") return new Set();
  try {
    const res = await listFavorites({ limit: 50 });
    return new Set((res.items || []).map((s) => s.id));
  } catch {
    return new Set();
  }
}

export function setFavorite(storeId, isFavorite) {
  const url = FAVORITE_ENDPOINTS.storeById(storeId);
  return isFavorite ? apiPost(url, {}, AUTH) : apiDelete(url, AUTH);
}

/* --- Tasarruf kumbarası --- */

export async function getSavings() {
  return (await apiGet(SAVINGS_ENDPOINTS.get, AUTH)).data;
}

export async function setSavingsGoal(input) {
  return (await apiPut(SAVINGS_ENDPOINTS.goal, input, AUTH)).data;
}

/* --- Askıda Mahalle --- */

export function listAskidaItems(params = {}) {
  return apiGet(`${ASKIDA_ENDPOINTS.list}${buildQueryString(params)}`);
}

export function suspendProduct(input) {
  return apiPost(ASKIDA_ENDPOINTS.list, input, AUTH);
}

export function claimAskidaItem(itemId) {
  return apiPost(ASKIDA_ENDPOINTS.claim(itemId), {}, AUTH);
}

export function redeemAskidaCode(claimCode) {
  return apiPost(ASKIDA_ENDPOINTS.redeem, { claim_code: claimCode.trim().toUpperCase() }, AUTH);
}

/* --- Mahalle seçkileri --- */

export function listCollections(params = {}) {
  return apiGet(`${COLLECTION_ENDPOINTS.list}${buildQueryString(params)}`);
}

export async function getCollectionDetail(slug) {
  return (await apiGet(COLLECTION_ENDPOINTS.bySlug(slug))).data;
}

export function adminCreateCollection(input) {
  return apiPost(COLLECTION_ENDPOINTS.adminCreate, input, AUTH);
}

export function adminAddCollectionItem(collectionId, input) {
  return apiPost(COLLECTION_ENDPOINTS.adminAddItem(collectionId), input, AUTH);
}
