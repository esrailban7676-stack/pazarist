/**
 * Pazarist Ürün Kataloğu, Kategori Hiyerarşisi, Stok Takibi ve Görsel Yükleme API İstemcisi (ES2023+)
 *
 * - Herkese açık kategori ağacı/düz listesi, mağaza ürünleri ve ürün detayı
 * - Esnaf ürün CRUD, Ana Vitrin <-> Arka Raftan Sergile görünürlük geçişi, stok ve WebP görsel yönetimi
 * - Admin kategori CRUD
 * - XSS riskli DOM işlemleri içermez; responsive WebP kart verilerini doğrudan döndürür.
 */

import {
  ADMIN_ENDPOINTS,
  API_BASE_URL,
  CATEGORY_ENDPOINTS,
  PRODUCT_ENDPOINTS,
  STORE_ENDPOINTS,
} from "../config.js";
import { AuthApiError, authorizedFetch } from "./auth.js";

/**
 * @param {string} url
 * @param {{ signal?: AbortSignal }} [options]
 */
async function fetchPublicJson(url, { signal } = {}) {
  let response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw err;
    }
    throw new AuthApiError(
      "Sunucuya bağlanılamadı. İnternet bağlantınızı veya backend servisini kontrol edip tekrar deneyin.",
      { status: 0, errorCode: "NETWORK_ERROR" }
    );
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok || !payload?.success) {
    throw new AuthApiError(
      payload?.message || "Katalog bilgileri alınamadı. Lütfen daha sonra tekrar deneyin.",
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
 * Kök-göreli `/uploads/...` görsel yolunu tam URL'ye dönüştürür ve responsive `srcset` metni üretir.
 * @param {{ thumb_url?: string, card_url?: string, detail_url?: string, alt_text?: string } | null} image
 */
export function buildResponsiveImageProps(image, fallbackAlt = "Ürün görseli") {
  if (!image) {
    return null;
  }
  const toFull = (path) =>
    typeof path === "string" && path.startsWith("/") ? `${API_BASE_URL}${path}` : path || "";
  const thumb = toFull(image.thumb_url);
  const card = toFull(image.card_url);
  const detail = toFull(image.detail_url);
  return {
    src: card || thumb || detail,
    srcset: `${thumb} 320w, ${card} 640w, ${detail} 1200w`,
    sizes: "(max-width: 640px) 320px, (max-width: 1024px) 640px, 1200px",
    alt: image.alt_text || fallbackAlt,
    loading: "lazy",
    decoding: "async",
  };
}

function buildQuerySuffix(params = {}) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

/** Aktif kategorileri ağaç (`tree`) veya düz liste (`flat`) olarak getirir. */
export async function listCategories({ view = "tree", signal } = {}) {
  const payload = await fetchPublicJson(
    `${CATEGORY_ENDPOINTS.list}${buildQuerySuffix({ view })}`,
    { signal }
  );
  return payload.data;
}

/** Herkese açık yayındaki mağaza ürünlerini sayfalı ve görünürlük filtreli listeler. */
export async function listPublicStoreProducts(slug, params = {}) {
  const { signal, ...query } = params;
  return fetchPublicJson(
    `${STORE_ENDPOINTS.productsBySlug(slug)}${buildQuerySuffix(query)}`,
    { signal }
  );
}

/** Herkese açık tekil ürün detayını getirir. */
export async function getPublicProduct(productId, options = {}) {
  const payload = await fetchPublicJson(PRODUCT_ENDPOINTS.publicById(productId), options);
  return payload.data;
}

/** Esnafın kendi ürünlerini sayfalı listeler. */
export async function listMyProducts(params = {}) {
  const { signal, ...query } = params;
  return authorizedFetch(`${PRODUCT_ENDPOINTS.myList}${buildQuerySuffix(query)}`, {
    method: "GET",
    signal,
  });
}

/** Esnafın kritik stok veya tükenen ürünlerini listeler. */
export async function listMyLowStockProducts(params = {}) {
  const { signal, ...query } = params;
  return authorizedFetch(`${PRODUCT_ENDPOINTS.myLowStock}${buildQuerySuffix(query)}`, {
    method: "GET",
    signal,
  });
}

/** Esnaf için yeni ürün ekler. */
export async function createProduct(productInput) {
  const payload = await authorizedFetch(PRODUCT_ENDPOINTS.myCreate, {
    method: "POST",
    body: JSON.stringify(productInput),
  });
  return payload.data;
}

/** Esnafın kendi ürününü günceller. */
export async function updateMyProduct(productId, patchInput) {
  const payload = await authorizedFetch(PRODUCT_ENDPOINTS.myById(productId), {
    method: "PATCH",
    body: JSON.stringify(patchInput),
  });
  return payload.data;
}

/** Ürünü tek tıkla Ana Vitrin <-> Arka Raftan Sergile <-> Taslak arasında taşır. */
export async function updateMyProductVisibility(productId, visibilityStatus, shelfNote) {
  const body = { visibility_status: visibilityStatus };
  if (shelfNote !== undefined) {
    body.shelf_note = shelfNote;
  }
  const payload = await authorizedFetch(PRODUCT_ENDPOINTS.myVisibility(productId), {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  return payload.data;
}

/** Ürün stoğunu doğrudan atama veya delta (+/-) ile günceller. */
export async function updateMyProductStock(productId, stockInput) {
  const payload = await authorizedFetch(PRODUCT_ENDPOINTS.myStock(productId), {
    method: "PATCH",
    body: JSON.stringify(stockInput),
  });
  return payload.data;
}

/** Esnafın kendi ürününü güvenli biçimde (soft-delete) kaldırır. */
export async function deleteMyProduct(productId) {
  const payload = await authorizedFetch(PRODUCT_ENDPOINTS.myById(productId), {
    method: "DELETE",
  });
  return payload.data;
}

/** Ürüne güvenli WebP görsel yükler (`multipart/form-data`, maks. 5 MB). */
export async function uploadProductImage(productId, { file, altText = "", isCover = false, displayOrder = null }) {
  const formData = new FormData();
  formData.append("file", file);
  if (altText) {
    formData.append("alt_text", altText);
  }
  formData.append("is_cover", String(Boolean(isCover)));
  if (displayOrder !== null && displayOrder !== undefined) {
    formData.append("display_order", String(displayOrder));
  }
  const payload = await authorizedFetch(PRODUCT_ENDPOINTS.myImages(productId), {
    method: "POST",
    body: formData,
  });
  return payload.data;
}

/** Belirli bir ürün görselini kapak görseli olarak işaretler. */
export async function setProductCoverImage(productId, imageId) {
  const payload = await authorizedFetch(PRODUCT_ENDPOINTS.myImageCover(productId, imageId), {
    method: "PATCH",
  });
  return payload.data;
}

/** Ürün görselini siler. */
export async function deleteProductImage(productId, imageId) {
  const payload = await authorizedFetch(PRODUCT_ENDPOINTS.myImageById(productId, imageId), {
    method: "DELETE",
  });
  return payload.data;
}

/** Admin yeni kategori oluşturur. */
export async function adminCreateCategory(categoryInput) {
  const payload = await authorizedFetch(ADMIN_ENDPOINTS.categories, {
    method: "POST",
    body: JSON.stringify(categoryInput),
  });
  return payload.data;
}

/** Admin mevcut kategoriyi günceller. */
export async function adminUpdateCategory(categoryId, patchInput) {
  const payload = await authorizedFetch(ADMIN_ENDPOINTS.categoryById(categoryId), {
    method: "PATCH",
    body: JSON.stringify(patchInput),
  });
  return payload.data;
}

/** Admin kategoriyi pasife alır. */
export async function adminDeactivateCategory(categoryId) {
  const payload = await authorizedFetch(ADMIN_ENDPOINTS.categoryById(categoryId), {
    method: "DELETE",
  });
  return payload.data;
}
