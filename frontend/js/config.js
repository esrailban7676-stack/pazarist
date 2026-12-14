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
});
