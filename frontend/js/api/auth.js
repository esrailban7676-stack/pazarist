/**
 * Pazarist Kimlik Doğrulama API İstemci Yardımcıları (JavaScript ES2023+)
 *
 * Güvenlik ilkeleri:
 * - Access Token yalnızca modül belleğinde (in-memory) tutulur; Refresh Token
 *   sunucu tarafından HttpOnly + SameSite=Lax çerezinde yönetilir (`credentials: "include"`).
 * - XSS riski taşıyan localStorage ham HTML basımı veya innerHTML kullanımı kesinlikle yoktur.
 * - Tüm sunucu hataları standart Türkçe ErrorResponse sözleşmesiyle AuthApiError olarak fırlatılır.
 */

import { API_BASE_URL, AUTH_ENDPOINTS } from "../config.js";

/** @type {{ accessToken: string | null, user: Record<string, unknown> | null }} */
const sessionState = {
  accessToken: null,
  user: null,
};

export class AuthApiError extends Error {
  /**
   * @param {string} message
   * @param {{ status?: number, errorCode?: string, details?: Array<{ field: string, message: string }> }} [meta]
   */
  constructor(message, { status = 0, errorCode = "REQUEST_ERROR", details = [] } = {}) {
    super(message);
    this.name = "AuthApiError";
    this.status = status;
    this.errorCode = errorCode;
    this.details = details;
  }
}

/**
 * Bellekteki geçerli Access Token değerini döndürür.
 * @returns {string | null}
 */
export function getAccessToken() {
  return sessionState.accessToken;
}

/**
 * Bellekteki doğrulanmış kullanıcı profil özetinin salt-okunur kopyasını döndürür.
 * @returns {Record<string, unknown> | null}
 */
export function getSessionUser() {
  return sessionState.user ? { ...sessionState.user } : null;
}

/**
 * Oturum durumunu bellekte güvenli biçimde temizler.
 */
export function clearSessionState() {
  sessionState.accessToken = null;
  sessionState.user = null;
}

/**
 * @param {string | null} accessToken
 * @param {Record<string, unknown> | null} user
 */
function setSessionState(accessToken, user) {
  sessionState.accessToken = typeof accessToken === "string" && accessToken ? accessToken : null;
  sessionState.user = user && typeof user === "object" ? { ...user } : null;
}

/**
 * @param {Response} response
 */
async function parseJsonSafe(response) {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

/**
 * @param {string} url
 * @param {RequestInit & { includeAuth?: boolean }} [options]
 */
async function requestAuthJson(url, options = {}) {
  const { includeAuth = false, headers: customHeaders = {}, ...rest } = options;

  const headers = new Headers(customHeaders);
  headers.set("Accept", "application/json");
  if (rest.body && !(rest.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (includeAuth && sessionState.accessToken) {
    headers.set("Authorization", `Bearer ${sessionState.accessToken}`);
  }

  let response;
  try {
    response = await fetch(url, {
      ...rest,
      headers,
      credentials: "include",
    });
  } catch {
    throw new AuthApiError(
      "Sunucuya ulaşılamadı. Bağlantını kontrol edip tekrar dene.",
      { status: 0, errorCode: "NETWORK_ERROR" }
    );
  }

  const payload = await parseJsonSafe(response);
  if (!response.ok || !payload?.success) {
    throw new AuthApiError(
      payload?.message || "İşlem tamamlanamadı. Bilgilerini kontrol edip tekrar dene.",
      {
        status: response.status,
        errorCode: payload?.error_code || `HTTP_${response.status}`,
        details: Array.isArray(payload?.details) ? payload.details : [],
      }
    );
  }

  return payload;
}

/**
 * Yeni Müşteri veya Esnaf hesabı oluşturur (`POST /api/v1/auth/register`).
 * @param {{ email: string, password: string, full_name: string, phone?: string | null, role?: "musteri" | "esnaf", terms_accepted?: boolean }} input
 */
export async function registerUser({ email, password, full_name, phone = null, role = "musteri", terms_accepted = false }) {
  const body = { email, password, full_name, role, terms_accepted };
  if (phone) {
    body.phone = phone;
  }
  const payload = await requestAuthJson(AUTH_ENDPOINTS.register, {
    method: "POST",
    body: JSON.stringify(body),
  });
  return payload.data;
}

/**
 * Kullanıcı girişi yapar ve oturum durumunu bellekte saklar (`POST /api/v1/auth/login`).
 * @param {{ email: string, password: string, code?: string }} credentials - `code` yalnızca iki aşamalı girişte
 */
export async function loginUser({ email, password, code }) {
  const payload = await requestAuthJson(AUTH_ENDPOINTS.login, {
    method: "POST",
    body: JSON.stringify(code ? { email, password, code } : { email, password }),
  });
  setSessionState(payload.data?.access_token ?? null, payload.data?.user ?? null);
  return payload.data;
}

/**
 * HttpOnly çerezdeki Refresh Token ile oturumu yeniler (`POST /api/v1/auth/refresh`).
 */
export async function refreshSession() {
  const payload = await requestAuthJson(AUTH_ENDPOINTS.refresh, {
    method: "POST",
    body: JSON.stringify({}),
  });
  setSessionState(payload.data?.access_token ?? null, payload.data?.user ?? null);
  return payload.data;
}

/**
 * Oturumu sunucu tarafında sonlandırır ve bellek durumunu temizler (`POST /api/v1/auth/logout`).
 */
export async function logoutUser() {
  try {
    if (sessionState.accessToken) {
      await requestAuthJson(AUTH_ENDPOINTS.logout, {
        method: "POST",
        includeAuth: true,
        body: JSON.stringify({}),
      });
    }
  } finally {
    clearSessionState();
  }
}

/**
 * Aktif kullanıcının profil bilgilerini getirir (`GET /api/v1/auth/me`).
 */
export async function getCurrentUser() {
  const payload = await requestAuthJson(AUTH_ENDPOINTS.me, {
    method: "GET",
    includeAuth: true,
  });
  if (payload.data) {
    sessionState.user = { ...payload.data };
  }
  return payload.data;
}

/**
 * Oturum açmış kullanıcının parolasını değiştirir ve mevcut oturumu kapatır (`PATCH /api/v1/auth/password`).
 * @param {{ current_password: string, new_password: string }} input
 */
export async function changePassword({ current_password, new_password }) {
  const payload = await authorizedFetch(AUTH_ENDPOINTS.password, {
    method: "PATCH",
    body: JSON.stringify({ current_password, new_password }),
  });
  clearSessionState();
  return payload;
}

/** Kullanıcının ad ve telefonunu günceller (`PATCH /api/v1/auth/me`). */
export async function updateProfile({ full_name, phone }) {
  const payload = await authorizedFetch(AUTH_ENDPOINTS.me, {
    method: "PATCH",
    body: JSON.stringify({ full_name, phone }),
  });
  sessionState.user = { ...payload.data };
  return payload.data;
}

/** Parola yenileme kodu ister (`POST /api/v1/auth/forgot-password`). */
export function requestPasswordReset(email) {
  return requestAuthJson(AUTH_ENDPOINTS.forgot, { method: "POST", body: JSON.stringify({ email }) });
}

/** Kodla yeni parola belirler (`POST /api/v1/auth/reset-password`). */
export async function resetPassword({ email, code, new_password }) {
  const payload = await requestAuthJson(AUTH_ENDPOINTS.reset, {
    method: "POST",
    body: JSON.stringify({ email, code, new_password }),
  });
  clearSessionState();
  return payload;
}

/**
 * Korumalı API uç noktalarına Authorization Bearer başlığıyla istek atar;
 * 401 durumunda bir kez otomatik oturum yenileme (refresh) dener.
 *
 * @param {string} path - `/api/v1/...` göreli yolu veya tam URL
 * @param {RequestInit} [options]
 */
export async function authorizedFetch(path, options = {}) {
  const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
  try {
    return await requestAuthJson(url, { ...options, includeAuth: true });
  } catch (err) {
    if (err instanceof AuthApiError && err.status === 401) {
      await refreshSession();
      return requestAuthJson(url, { ...options, includeAuth: true });
    }
    throw err;
  }
}
