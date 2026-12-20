/**
 * Pazarist Yerel Tamir Rehberi ve Sürdürülebilirlik Etki Kartı API İstemcisi
 */
import { IMPACT_ENDPOINTS, REPAIR_ENDPOINTS } from "../config.js";
import { apiFetch } from "./client.js";

function buildQuery(params = {}) {
  const qs = new URLSearchParams();
  for (const [key, val] of Object.entries(params)) {
    if (val !== undefined && val !== null && String(val).trim() !== "") {
      qs.set(key, String(val));
    }
  }
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export async function listPublicRepairServices(params = {}, options = {}) {
  return apiFetch(`${REPAIR_ENDPOINTS.publicList}${buildQuery(params)}`, {
    signal: options.signal,
  });
}

export async function createRepairAppointment(serviceId, payload) {
  return apiFetch(REPAIR_ENDPOINTS.bookAppointment(serviceId), {
    method: "POST",
    auth: true,
    body: JSON.stringify(payload),
  });
}

export async function listMyRepairAppointments(params = {}) {
  return apiFetch(`${REPAIR_ENDPOINTS.myAppointments}${buildQuery(params)}`, {
    auth: true,
  });
}

export async function listMerchantRepairServices(params = {}) {
  return apiFetch(`${REPAIR_ENDPOINTS.merchantServices}${buildQuery(params)}`, {
    auth: true,
  });
}

export async function createMerchantRepairService(payload) {
  return apiFetch(REPAIR_ENDPOINTS.merchantServices, {
    method: "POST",
    auth: true,
    body: JSON.stringify(payload),
  });
}

export async function updateMerchantRepairService(serviceId, payload) {
  return apiFetch(REPAIR_ENDPOINTS.merchantServiceById(serviceId), {
    method: "PATCH",
    auth: true,
    body: JSON.stringify(payload),
  });
}

export async function deleteMerchantRepairService(serviceId) {
  return apiFetch(REPAIR_ENDPOINTS.merchantServiceById(serviceId), {
    method: "DELETE",
    auth: true,
  });
}

export async function listMerchantRepairAppointments(params = {}) {
  return apiFetch(`${REPAIR_ENDPOINTS.merchantAppointments}${buildQuery(params)}`, {
    auth: true,
  });
}

export async function updateRepairAppointmentStatus(appointmentId, payload) {
  return apiFetch(REPAIR_ENDPOINTS.merchantAppointmentStatus(appointmentId), {
    method: "PATCH",
    auth: true,
    body: JSON.stringify(payload),
  });
}

export async function getCustomerImpact() {
  return apiFetch(IMPACT_ENDPOINTS.me, { auth: true });
}

export async function getMerchantImpact() {
  return apiFetch(IMPACT_ENDPOINTS.merchantMe, { auth: true });
}
