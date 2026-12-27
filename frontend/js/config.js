/**
 * Pazarist Ön Yüz Temel Yapılandırması (JavaScript ES2023+)
 */
/** Site hangi adla açıldıysa (127.0.0.1 ya da localhost) API de aynı adla çağrılır; yoksa oturum çerezi gitmez. */
const LOCAL_HOSTS = ["127.0.0.1", "localhost"];
export const API_BASE_URL = LOCAL_HOSTS.includes(window.location.hostname)
  ? `http://${window.location.hostname}:8000`
  : window.location.origin;
export const HEALTH_ENDPOINT = `${API_BASE_URL}/api/v1/health`;

export const AUTH_ENDPOINTS = Object.freeze({
  register: `${API_BASE_URL}/api/v1/auth/register`,
  login: `${API_BASE_URL}/api/v1/auth/login`,
  refresh: `${API_BASE_URL}/api/v1/auth/refresh`,
  logout: `${API_BASE_URL}/api/v1/auth/logout`,
  me: `${API_BASE_URL}/api/v1/auth/me`,
  password: `${API_BASE_URL}/api/v1/auth/password`,
  forgot: `${API_BASE_URL}/api/v1/auth/forgot-password`,
  reset: `${API_BASE_URL}/api/v1/auth/reset-password`,
});

export const ADMIN_ENDPOINTS = Object.freeze({
  summary: `${API_BASE_URL}/api/v1/admin/summary`,
  messages: `${API_BASE_URL}/api/v1/admin/messages`,
  readMessage: (messageId) =>
    `${API_BASE_URL}/api/v1/admin/messages/${encodeURIComponent(messageId)}/read`,
  users: `${API_BASE_URL}/api/v1/admin/users`,
  userStatus: (userId) => `${API_BASE_URL}/api/v1/admin/users/${encodeURIComponent(userId)}/status`,
  pendingStores: `${API_BASE_URL}/api/v1/admin/stores/pending`,
  verifyStore: (storeId) =>
    `${API_BASE_URL}/api/v1/admin/stores/${encodeURIComponent(storeId)}/verify`,
  categories: `${API_BASE_URL}/api/v1/admin/categories`,
  categoryById: (categoryId) =>
    `${API_BASE_URL}/api/v1/admin/categories/${encodeURIComponent(categoryId)}`,
  deleteReview: (reviewId) =>
    `${API_BASE_URL}/api/v1/admin/reviews/${encodeURIComponent(reviewId)}`,
});

export const STORE_ENDPOINTS = Object.freeze({
  list: `${API_BASE_URL}/api/v1/stores`,
  create: `${API_BASE_URL}/api/v1/stores`,
  me: `${API_BASE_URL}/api/v1/stores/me`,
  myVisibility: `${API_BASE_URL}/api/v1/stores/me/visibility`,
  mySales: `${API_BASE_URL}/api/v1/stores/me/sales`,
  myAnalytics: `${API_BASE_URL}/api/v1/stores/me/analytics`,
  myStalePrices: `${API_BASE_URL}/api/v1/stores/me/products/stale-prices`,
  confirmPrice: (productId) =>
    `${API_BASE_URL}/api/v1/stores/me/products/${encodeURIComponent(productId)}/confirm-price`,
  myQrPoster: `${API_BASE_URL}/api/v1/stores/me/qr-poster`,
  myAnalyticsOverview: `${API_BASE_URL}/api/v1/stores/me/analytics/overview`,
  myBackShelfImpact: `${API_BASE_URL}/api/v1/stores/me/analytics/back-shelf-impact`,
  myProductInsights: `${API_BASE_URL}/api/v1/stores/me/analytics/product-insights`,
  myOrdersCsv: `${API_BASE_URL}/api/v1/stores/me/reports/orders.csv`,
  myInventoryCsv: `${API_BASE_URL}/api/v1/stores/me/reports/inventory.csv`,
  myOrders: `${API_BASE_URL}/api/v1/stores/me/orders`,
  myOrderStatus: (orderId) =>
    `${API_BASE_URL}/api/v1/stores/me/orders/${encodeURIComponent(orderId)}/status`,
  myQuestions: `${API_BASE_URL}/api/v1/stores/me/questions`,
  answerQuestion: (questionId) =>
    `${API_BASE_URL}/api/v1/stores/me/questions/${encodeURIComponent(questionId)}/answer`,
  bySlug: (slug) => `${API_BASE_URL}/api/v1/stores/${encodeURIComponent(slug)}`,
  productsBySlug: (slug) => `${API_BASE_URL}/api/v1/stores/${encodeURIComponent(slug)}/products`,
  reviewsBySlug: (slug) => `${API_BASE_URL}/api/v1/stores/${encodeURIComponent(slug)}/reviews`,
  bundlesBySlug: (slug) => `${API_BASE_URL}/api/v1/stores/${encodeURIComponent(slug)}/bundles`,
  myCoupons: `${API_BASE_URL}/api/v1/stores/me/coupons`,
  deactivateCoupon: (couponId) =>
    `${API_BASE_URL}/api/v1/stores/me/coupons/${encodeURIComponent(couponId)}/deactivate`,
  myBundles: `${API_BASE_URL}/api/v1/stores/me/bundles`,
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
  priceHistory: (productId) =>
    `${API_BASE_URL}/api/v1/products/${encodeURIComponent(productId)}/price-history`,
  questions: (productId) =>
    `${API_BASE_URL}/api/v1/products/${encodeURIComponent(productId)}/questions`,
  stockAlert: (productId) =>
    `${API_BASE_URL}/api/v1/products/${encodeURIComponent(productId)}/stock-alert`,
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

export const SMART_FILTER_ENDPOINTS = Object.freeze({
  evaluate: `${API_BASE_URL}/api/v1/smart-filter/evaluate`,
  history: `${API_BASE_URL}/api/v1/smart-filter/history`,
  summary: `${API_BASE_URL}/api/v1/smart-filter/summary`,
});

export const WAITLIST_ENDPOINTS = Object.freeze({
  list: `${API_BASE_URL}/api/v1/waitlist`,
  create: `${API_BASE_URL}/api/v1/waitlist`,
  decision: (itemId) => `${API_BASE_URL}/api/v1/waitlist/${encodeURIComponent(itemId)}/decision`,
  byId: (itemId) => `${API_BASE_URL}/api/v1/waitlist/${encodeURIComponent(itemId)}`,
});

export const BUDGET_ENDPOINTS = Object.freeze({
  upsert: `${API_BASE_URL}/api/v1/budget/me`,
  status: `${API_BASE_URL}/api/v1/budget/me/status`,
  savingsReport: `${API_BASE_URL}/api/v1/budget/me/savings-report`,
});

export const CART_ENDPOINTS = Object.freeze({
  get: `${API_BASE_URL}/api/v1/cart`,
  addItem: `${API_BASE_URL}/api/v1/cart/items`,
  itemById: (itemId) => `${API_BASE_URL}/api/v1/cart/items/${encodeURIComponent(itemId)}`,
  applyCoupon: `${API_BASE_URL}/api/v1/cart/apply-coupon`,
});

export const ORDER_ENDPOINTS = Object.freeze({
  create: `${API_BASE_URL}/api/v1/orders`,
  myList: `${API_BASE_URL}/api/v1/orders/me`,
  byId: (orderId) => `${API_BASE_URL}/api/v1/orders/${encodeURIComponent(orderId)}`,
  cancel: (orderId) => `${API_BASE_URL}/api/v1/orders/${encodeURIComponent(orderId)}/cancel`,
  review: (orderId) => `${API_BASE_URL}/api/v1/orders/${encodeURIComponent(orderId)}/review`,
});

export const NOTIFICATION_ENDPOINTS = Object.freeze({
  list: `${API_BASE_URL}/api/v1/notifications`,
  unreadCount: `${API_BASE_URL}/api/v1/notifications/unread-count`,
  readAll: `${API_BASE_URL}/api/v1/notifications/read-all`,
  readOne: (notificationId) =>
    `${API_BASE_URL}/api/v1/notifications/${encodeURIComponent(notificationId)}/read`,
});

export const FAVORITE_ENDPOINTS = Object.freeze({
  cards: `${API_BASE_URL}/api/v1/favorites`,
  stores: `${API_BASE_URL}/api/v1/favorites/stores`,
  storeById: (storeId) => `${API_BASE_URL}/api/v1/favorites/stores/${encodeURIComponent(storeId)}`,
  products: `${API_BASE_URL}/api/v1/favorites/products`,
  productById: (productId) =>
    `${API_BASE_URL}/api/v1/favorites/products/${encodeURIComponent(productId)}`,
});

export const QUESTION_ENDPOINTS = Object.freeze({
  myList: `${API_BASE_URL}/api/v1/questions/me`,
});

export const DEMAND_ENDPOINTS = Object.freeze({
  list: `${API_BASE_URL}/api/v1/demands`,
  mine: `${API_BASE_URL}/api/v1/demands/me`,
  offers: (demandId) => `${API_BASE_URL}/api/v1/demands/${encodeURIComponent(demandId)}/offers`,
  myOffer: (demandId) => `${API_BASE_URL}/api/v1/demands/${encodeURIComponent(demandId)}/offers/mine`,
  accept: (demandId, offerId) =>
    `${API_BASE_URL}/api/v1/demands/${encodeURIComponent(demandId)}/offers/${encodeURIComponent(offerId)}/accept`,
  close: (demandId) => `${API_BASE_URL}/api/v1/demands/${encodeURIComponent(demandId)}/close`,
});

export const CONTACT_ENDPOINTS = Object.freeze({
  create: `${API_BASE_URL}/api/v1/contact`,
});

export const SAVINGS_ENDPOINTS = Object.freeze({
  get: `${API_BASE_URL}/api/v1/savings`,
  goal: `${API_BASE_URL}/api/v1/savings/goal`,
});

export const ASKIDA_ENDPOINTS = Object.freeze({
  list: `${API_BASE_URL}/api/v1/askida`,
  claim: (itemId) => `${API_BASE_URL}/api/v1/askida/${encodeURIComponent(itemId)}/claim`,
  redeem: `${API_BASE_URL}/api/v1/stores/me/askida/redeem`,
});

export const COLLECTION_ENDPOINTS = Object.freeze({
  list: `${API_BASE_URL}/api/v1/collections`,
  bySlug: (slug) => `${API_BASE_URL}/api/v1/collections/${encodeURIComponent(slug)}`,
  adminCreate: `${API_BASE_URL}/api/v1/admin/collections`,
  adminAddItem: (collectionId) =>
    `${API_BASE_URL}/api/v1/admin/collections/${encodeURIComponent(collectionId)}/items`,
});

export const STORY_ENDPOINTS = Object.freeze({
  featured: `${API_BASE_URL}/api/v1/stories/featured`,
  byStore: (slug) => `${API_BASE_URL}/api/v1/stores/${encodeURIComponent(slug)}/stories`,
  mine: `${API_BASE_URL}/api/v1/stores/me/stories`,
  mineById: (storyId) => `${API_BASE_URL}/api/v1/stores/me/stories/${encodeURIComponent(storyId)}`,
});

export const PROFILE_ENDPOINTS = Object.freeze({
  neighborSummary: `${API_BASE_URL}/api/v1/profile/me/neighbor-summary`,
});

export const REPAIR_ENDPOINTS = Object.freeze({
  publicList: `${API_BASE_URL}/api/v1/repair-services`,
  bookAppointment: (serviceId) =>
    `${API_BASE_URL}/api/v1/repair-services/${encodeURIComponent(serviceId)}/appointments`,
  myAppointments: `${API_BASE_URL}/api/v1/repair-appointments/me`,
  merchantServices: `${API_BASE_URL}/api/v1/stores/me/repair-services`,
  merchantServiceById: (serviceId) =>
    `${API_BASE_URL}/api/v1/stores/me/repair-services/${encodeURIComponent(serviceId)}`,
  merchantAppointments: `${API_BASE_URL}/api/v1/stores/me/repair-appointments`,
  merchantAppointmentStatus: (appointmentId) =>
    `${API_BASE_URL}/api/v1/stores/me/repair-appointments/${encodeURIComponent(appointmentId)}/status`,
});

export const IMPACT_ENDPOINTS = Object.freeze({
  me: `${API_BASE_URL}/api/v1/impact/me`,
  merchantMe: `${API_BASE_URL}/api/v1/stores/me/impact`,
});
