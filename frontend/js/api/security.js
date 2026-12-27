/**
 * Pazarist Güvenlik, İçerik Şikâyeti, Moderasyon, Denetim Kayıtları ve KVKK API İstemcisi
 */
import { API_BASE_URL } from "../config.js";
import { apiRequest, buildQueryString } from "./client.js";

/**
 * İçerik şikâyeti (ürün, yorum veya mağaza) oluşturur.
 * @param {{ target_type: string, target_id: number, reason_code: string, description?: string }} payload
 */
export function submitContentReport(payload) {
  return apiRequest(`${API_BASE_URL}/api/v1/reports`, {
    method: "POST",
    auth: true,
    body: JSON.stringify(payload),
  });
}

/**
 * Admin moderasyon kuyruğundaki şikâyetleri listeler.
 * @param {{ page?: number, limit?: number, status?: string, target_type?: string }} [params]
 */
export function listAdminReports(params = {}) {
  return apiRequest(`${API_BASE_URL}/api/v1/admin/reports${buildQueryString(params)}`, {
    auth: true,
  });
}

/**
 * Admin tarafından şikâyeti çözümler (içeriği pasife al veya reddet).
 * @param {number} reportId
 * @param {{ action: "pasife_al" | "reddet", resolution_note?: string }} payload
 */
export function resolveAdminReport(reportId, payload) {
  return apiRequest(`${API_BASE_URL}/api/v1/admin/reports/${reportId}/resolve`, {
    method: "PATCH",
    auth: true,
    body: JSON.stringify(payload),
  });
}

/**
 * Admin için denetim kayıtlarını (audit_logs) listeler.
 * @param {{ page?: number, limit?: number, action?: string, actor_user_id?: number, date_from?: string, date_to?: string }} [params]
 */
export function listAdminAuditLogs(params = {}) {
  return apiRequest(`${API_BASE_URL}/api/v1/admin/audit-logs${buildQueryString(params)}`, {
    auth: true,
  });
}

/**
 * KVKK kapsamında kullanıcının kişisel verilerini JSON olarak dışa aktarır.
 */
export function exportMyPrivacyData() {
  return apiRequest(`${API_BASE_URL}/api/v1/privacy/me/export`, {
    auth: true,
  });
}

/**
 * Mevcut parola teyidiyle hesabı KVKK uyumlu biçimde anonimleştirir.
 * @param {{ current_password: string }} payload
 */
export function deleteMyAccount(payload) {
  return apiRequest(`${API_BASE_URL}/api/v1/privacy/me/delete-account`, {
    method: "POST",
    auth: true,
    body: JSON.stringify(payload),
  });
}
