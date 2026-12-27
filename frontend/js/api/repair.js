/**
 * Pazarist Tamir Rehberi ve Etki Kartı API İstemcisi
 */
import { IMPACT_ENDPOINTS, REPAIR_ENDPOINTS } from "../config.js";
import { apiDelete, apiGet, apiPatch, apiPost, buildQueryString } from "./client.js";

const AUTH = { auth: true };

export function listPublicRepairServices(params = {}, { signal } = {}) {
  return apiGet(`${REPAIR_ENDPOINTS.publicList}${buildQueryString(params)}`, { signal });
}

export function createRepairAppointment(serviceId, input) {
  return apiPost(REPAIR_ENDPOINTS.bookAppointment(serviceId), input, AUTH);
}

export function listMyRepairAppointments(params = {}) {
  return apiGet(`${REPAIR_ENDPOINTS.myAppointments}${buildQueryString(params)}`, AUTH);
}

export function listMerchantRepairServices(params = {}) {
  return apiGet(`${REPAIR_ENDPOINTS.merchantServices}${buildQueryString(params)}`, AUTH);
}

export function saveMerchantRepairService(serviceId, input) {
  return serviceId
    ? apiPatch(REPAIR_ENDPOINTS.merchantServiceById(serviceId), input, AUTH)
    : apiPost(REPAIR_ENDPOINTS.merchantServices, input, AUTH);
}

export function deleteMerchantRepairService(serviceId) {
  return apiDelete(REPAIR_ENDPOINTS.merchantServiceById(serviceId), AUTH);
}

export function listMerchantRepairAppointments(params = {}) {
  return apiGet(`${REPAIR_ENDPOINTS.merchantAppointments}${buildQueryString(params)}`, AUTH);
}

export function updateRepairAppointmentStatus(appointmentId, input) {
  return apiPatch(REPAIR_ENDPOINTS.merchantAppointmentStatus(appointmentId), input, AUTH);
}

export async function getCustomerImpact() {
  return (await apiGet(IMPACT_ENDPOINTS.me, AUTH)).data;
}

export async function getMerchantImpact() {
  return (await apiGet(IMPACT_ENDPOINTS.merchantMe, AUTH)).data;
}
