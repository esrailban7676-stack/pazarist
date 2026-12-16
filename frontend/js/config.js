/**
 * Pazarist Ön Yüz Temel Yapılandırması (JavaScript ES2023+)
 */
export const API_BASE_URL = "http://127.0.0.1:8000";
export const HEALTH_ENDPOINT = `${API_BASE_URL}/api/v1/health`;

export const AUTH_ENDPOINTS = Object.freeze({
  register: `${API_BASE_URL}/api/v1/auth/register`,
  login: `${API_BASE_URL}/api/v1/auth/login`,
  refresh: `${API_BASE_URL}/api/v1/auth/refresh`,
  logout: `${API_BASE_URL}/api/v1/auth/logout`,
  me: `${API_BASE_URL}/api/v1/auth/me`,
  password: `${API_BASE_URL}/api/v1/auth/password`,
});

export const ADMIN_ENDPOINTS = Object.freeze({
  users: `${API_BASE_URL}/api/v1/admin/users`,
  userStatus: (userId) => `${API_BASE_URL}/api/v1/admin/users/${encodeURIComponent(userId)}/status`,
  pendingStores: `${API_BASE_URL}/api/v1/admin/stores/pending`,
  verifyStore: (storeId) =>
    `${API_BASE_URL}/api/v1/admin/stores/${encodeURIComponent(storeId)}/verify`,
  categories: `${API_BASE_URL}/api/v1/admin/categories`,
  categoryById: (categoryId) =>
    `${API_BASE_URL}/api/v1/admin/categories/${encodeURIComponent(categoryId)}`,
});

export const STORE_ENDPOINTS = Object.freeze({
  list: `${API_BASE_URL}/api/v1/stores`,
  create: `${API_BASE_URL}/api/v1/stores`,
  me: `${API_BASE_URL}/api/v1/stores/me`,
  myVisibility: `${API_BASE_URL}/api/v1/stores/me/visibility`,
  myAnalytics: `${API_BASE_URL}/api/v1/stores/me/analytics`,
  bySlug: (slug) => `${API_BASE_URL}/api/v1/stores/${encodeURIComponent(slug)}`,
  productsBySlug: (slug) => `${API_BASE_URL}/api/v1/stores/${encodeURIComponent(slug)}/products`,
});

export const CATEGORY_ENDPOINTS = Object.freeze({
  list: `${API_BASE_URL}/api/v1/categories`,
});

export const LOCATION_ENDPOINTS = Object.freeze({
  cities: `${API_BASE_URL}/api/v1/locations/cities`,
  districts: `${API_BASE_URL}/api/v1/locations/districts`,
  neighborhoods: `${API_BASE_URL}/api/v1/locations/neighborhoods`,
});

export const DISCOVER_ENDPOINTS = Object.freeze({
  stores: `${API_BASE_URL}/api/v1/discover/stores`,
});

export const SEARCH_ENDPOINTS = Object.freeze({
  products: `${API_BASE_URL}/api/v1/search/products`,
});

export const PRODUCT_ENDPOINTS = Object.freeze({
  publicById: (productId) => `${API_BASE_URL}/api/v1/products/${encodeURIComponent(productId)}`,
  myList: `${API_BASE_URL}/api/v1/stores/me/products`,
  myCreate: `${API_BASE_URL}/api/v1/stores/me/products`,
  myLowStock: `${API_BASE_URL}/api/v1/stores/me/products/low-stock`,
  myById: (productId) =>
    `${API_BASE_URL}/api/v1/stores/me/products/${encodeURIComponent(productId)}`,
  myVisibility: (productId) =>
    `${API_BASE_URL}/api/v1/stores/me/products/${encodeURIComponent(productId)}/visibility`,
  myStock: (productId) =>
    `${API_BASE_URL}/api/v1/stores/me/products/${encodeURIComponent(productId)}/stock`,
  myImages: (productId) =>
    `${API_BASE_URL}/api/v1/stores/me/products/${encodeURIComponent(productId)}/images`,
  myImageById: (productId, imageId) =>
    `${API_BASE_URL}/api/v1/stores/me/products/${encodeURIComponent(productId)}/images/${encodeURIComponent(imageId)}`,
  myImageCover: (productId, imageId) =>
    `${API_BASE_URL}/api/v1/stores/me/products/${encodeURIComponent(productId)}/images/${encodeURIComponent(imageId)}/cover`,
});
