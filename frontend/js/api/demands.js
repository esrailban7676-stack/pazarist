/**
 * Pazarist "Mahallede Var mı?" Ters Talep ve Esnaf Teklif Eşleştirme API İstemcisi (ES2023+)
 */

import { DEMAND_ENDPOINTS } from "../config.js";
import { apiGet, apiPatch, apiPost, buildQueryString } from "./client.js";

export async function createDemand(payload) {
  const res = await apiPost(DEMAND_ENDPOINTS.create, payload, { auth: true });
  return res.data;
}

export async function listMyDemands({ page = 1, limit = 20, status = "" } = {}) {
  return apiGet(`${DEMAND_ENDPOINTS.myList}${buildQueryString({ page, limit, status })}`, {
    auth: true,
  });
}

export async function closeDemand(demandId) {
  const res = await apiPatch(DEMAND_ENDPOINTS.close(demandId), {}, { auth: true });
  return res.data;
}

export async function listDemandOffers(demandId, { page = 1, limit = 20 } = {}) {
  return apiGet(
    `${DEMAND_ENDPOINTS.offers(demandId)}${buildQueryString({ page, limit })}`,
    { auth: true }
  );
}

export async function acceptDemandOffer(demandId, offerId) {
  const res = await apiPatch(
    DEMAND_ENDPOINTS.acceptOffer(demandId, offerId),
    {},
    { auth: true }
  );
  return res.data;
}

export async function listMerchantNearbyDemands({
  page = 1,
  limit = 20,
  neighborhood_only = false,
} = {}) {
  return apiGet(
    `${DEMAND_ENDPOINTS.merchantNearby}${buildQueryString({
      page,
      limit,
      neighborhood_only: neighborhood_only ? "true" : "",
    })}`,
    { auth: true }
  );
}

export async function submitMerchantOffer(demandId, payload) {
  const res = await apiPost(DEMAND_ENDPOINTS.offers(demandId), payload, { auth: true });
  return res.data;
}
