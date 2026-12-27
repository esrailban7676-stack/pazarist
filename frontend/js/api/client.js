/**
 * Pazarist Merkezi API İstemcisi ve XSS-Güvenli DOM Yardımcıları (JavaScript ES2023+)
 *
 * - Tüm korumalı isteklerde otomatik JWT Bearer başlığı ekler.
 * - 401 Yetkisiz yanıtında HttpOnly Refresh Token ile tek seferlik yenileme dener.
 * - Ağ/sunucu hatalarını anlaşılır Türkçe mesajlara dönüştürür.
 * - Kullanıcı kaynaklı tüm verileri yalnızca `textContent` ile DOM'a yazar (XSS koruması).
 */

import { API_BASE_URL } from "../config.js";
import {
  AuthApiError,
  clearSessionState,
  getAccessToken,
  getSessionUser,
  refreshSession,
} from "./auth.js";

const STATUS_FALLBACK_MESSAGES = Object.freeze({
  400: "Gönderilen bilgiler geçersiz. Alanları kontrol edip tekrar dene.",
  401: "Oturumun kapanmış. Tekrar giriş yap.",
  403: "Bu işlem için yetkin yok.",
  404: "Aradığın kayıt bulunamadı.",
  409: "İşlem mevcut kayıtlarla çakışıyor. Bilgilerini kontrol et.",
  422: "Yazdığın bilgilerde bir sorun var.",
  429: "Çok fazla istek gönderildi. Biraz bekleyip tekrar dene.",
  500: "Sunucu tarafında beklenmeyen bir hata oluştu. Biraz sonra tekrar dene.",
});

let pendingRefreshPromise = null;

async function refreshOnce() {
  if (!pendingRefreshPromise) {
    pendingRefreshPromise = refreshSession().finally(() => {
      pendingRefreshPromise = null;
    });
  }
  return pendingRefreshPromise;
}

/**
 * URL sorgu parametrelerini güvenli biçimde oluşturur.
 * @param {Record<string, unknown>} [params]
 */
export function buildQueryString(params = {}) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

/**
 * Merkezi fetch sarmalayıcısı.
 * @param {string} urlOrPath
 * @param {RequestInit & { auth?: boolean, retryOn401?: boolean }} [options]
 */
export async function apiRequest(urlOrPath, options = {}) {
  const {
    auth = false,
    retryOn401 = true,
    headers: customHeaders = {},
    signal,
    ...rest
  } = options;

  const url = urlOrPath.startsWith("http") ? urlOrPath : `${API_BASE_URL}${urlOrPath}`;
  const headers = new Headers(customHeaders);
  headers.set("Accept", "application/json");

  if (rest.body && !(rest.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (auth) {
    let token = getAccessToken();
    if (!token) {
      try {
        await refreshOnce();
        token = getAccessToken();
      } catch {
        token = null;
      }
    }
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  let response;
  try {
    response = await fetch(url, {
      ...rest,
      headers,
      signal,
      credentials: "include",
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw err;
    }
    throw new AuthApiError(
      "Sunucuya ulaşılamadı. Bağlantını kontrol edip tekrar dene.",
      { status: 0, errorCode: "NETWORK_ERROR" }
    );
  }

  if (response.status === 401 && auth && retryOn401) {
    try {
      await refreshOnce();
      return await apiRequest(url, { ...options, retryOn401: false });
    } catch {
      clearSessionState();
    }
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok || !payload?.success) {
    const firstDetail =
      Array.isArray(payload?.details) && payload.details.length > 0
        ? payload.details[0]?.message
        : null;
    const message =
      firstDetail ||
      payload?.message ||
      STATUS_FALLBACK_MESSAGES[response.status] ||
      "İşlem tamamlanamadı. Biraz sonra tekrar dene.";

    throw new AuthApiError(message, {
      status: response.status,
      errorCode: payload?.error_code || `HTTP_${response.status}`,
      details: Array.isArray(payload?.details) ? payload.details : [],
    });
  }

  return payload;
}

export function apiGet(urlOrPath, options = {}) {
  return apiRequest(urlOrPath, { ...options, method: "GET" });
}

export function apiPost(urlOrPath, body, options = {}) {
  return apiRequest(urlOrPath, {
    ...options,
    method: "POST",
    body: body instanceof FormData ? body : JSON.stringify(body ?? {}),
  });
}

export function apiPatch(urlOrPath, body, options = {}) {
  return apiRequest(urlOrPath, {
    ...options,
    method: "PATCH",
    body: body instanceof FormData ? body : JSON.stringify(body ?? {}),
  });
}

export function apiPut(urlOrPath, body, options = {}) {
  return apiRequest(urlOrPath, {
    ...options,
    method: "PUT",
    body: body instanceof FormData ? body : JSON.stringify(body ?? {}),
  });
}

export function apiDelete(urlOrPath, options = {}) {
  return apiRequest(urlOrPath, { ...options, method: "DELETE" });
}

/**
 * Sayfa açılışında HttpOnly Refresh Token çerezi varsa oturumu sessizce yükler.
 * @returns {Promise<Record<string, unknown> | null>}
 */
export async function initSession() {
  const existing = getSessionUser();
  if (existing && getAccessToken()) {
    return existing;
  }
  try {
    const data = await refreshOnce();
    return data?.user ?? getSessionUser();
  } catch {
    clearSessionState();
    return null;
  }
}

/**
 * Rol bazlı sayfa koruması: yetkisiz rolde uygun sayfaya yönlendirir.
 * @param {string[]} allowedRoles
 * @param {string} [redirectUrl="./giris.html"]
 */
export async function requireRoleGuard(allowedRoles, redirectUrl = "./giris.html") {
  const user = await initSession();
  if (!user) {
    const next = encodeURIComponent(window.location.pathname + window.location.search);
    window.location.replace(`${redirectUrl}?next=${next}`);
    return null;
  }
  if (Array.isArray(allowedRoles) && allowedRoles.length > 0 && !allowedRoles.includes(user.role)) {
    if (user.role === "esnaf") {
      window.location.replace("./esnaf-panel.html");
    } else if (user.role === "admin") {
      window.location.replace("./admin-panel.html");
    } else {
      window.location.replace("./index.html");
    }
    return null;
  }
  return user;
}

/* --------------------------------------------------------------------------
 * XSS-Güvenli DOM Oluşturma ve Biçimlendirme Yardımcıları
 * -------------------------------------------------------------------------- */

/**
 * Kullanıcı metinlerini yalnızca textContent olarak atayan güvenli öğe oluşturucu.
 * @param {keyof HTMLElementTagNameMap} tag
 * @param {{ className?: string, text?: string | number | null, attrs?: Record<string, string | number | boolean | null | undefined>, children?: Array<Node | string | null | undefined> }} [opts]
 */
export function createEl(tag, opts = {}) {
  const el = document.createElement(tag);
  if (opts.className) {
    el.className = opts.className;
  }
  if (opts.text !== undefined && opts.text !== null) {
    el.textContent = String(opts.text);
  }
  if (opts.attrs) {
    for (const [key, val] of Object.entries(opts.attrs)) {
      if (val === undefined || val === null || val === false) continue;
      if (val === true) {
        el.setAttribute(key, "");
      } else {
        el.setAttribute(key, String(val));
      }
    }
  }
  if (Array.isArray(opts.children)) {
    for (const child of opts.children) {
      if (child === null || child === undefined) continue;
      if (typeof child === "string") {
        el.appendChild(document.createTextNode(child));
      } else {
        el.appendChild(child);
      }
    }
  }
  return el;
}

/**
 * Bir kapsayıcı öğenin içeriğini güvenli biçimde temizler.
 * @param {Element | null} container
 */
export function clearElement(container) {
  if (!container) return;
  while (container.firstChild) {
    container.removeChild(container.firstChild);
  }
}

/**
 * Para birimini TL olarak biçimlendirir.
 * @param {number | string} amount
 */
export function formatCurrency(amount) {
  const num = Number(amount);
  if (!Number.isFinite(num)) return "0,00 TL";
  return `${num.toLocaleString("tr-TR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} TL`;
}

/**
 * API tarihini okur. Sunucu UTC saklar; saat dilimi eki yoksa UTC kabul edilir.
 * @param {string} isoStr
 */
export function parseApiDate(isoStr) {
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/i.test(isoStr);
  return new Date(isoStr.includes("T") && !hasZone ? `${isoStr}Z` : isoStr);
}

/**
 * ISO tarih dizesini Türkçe okunabilir biçime çevirir.
 * @param {string | null | undefined} isoStr
 */
export function formatDateTime(isoStr) {
  if (!isoStr) return "-";
  const date = parseApiDate(isoStr);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString("tr-TR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/**
 * Göreli veya kök-göreli `/uploads/...` yolunu tam backend URL'sine çevirir.
 * @param {string | null | undefined} path
 */
export function resolveMediaUrl(path) {
  if (!path || typeof path !== "string") return "";
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  if (path.startsWith("/")) return `${API_BASE_URL}${path}`;
  return `${API_BASE_URL}/${path}`;
}
