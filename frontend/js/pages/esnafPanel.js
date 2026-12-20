/**
 * Pazarist Esnaf Yönetim ve Analitik Paneli Denetleyicisi
 */
import {
  clearElement,
  createEl,
  formatCurrency,
  formatDateTime,
  requireRoleGuard,
} from "../api/client.js";
import {
  createProduct,
  listCategories,
  listMyLowStockProducts,
  listMyProducts,
  updateMyProductStock,
  updateMyProductVisibility,
  uploadProductImage,
} from "../api/catalog.js";
import {
  answerMerchantQuestion,
  listMerchantOrders,
  listMerchantQuestions,
  updateMerchantOrderStatus,
} from "../api/engagement.js";
import {
  createMerchantBundle,
  createMerchantCoupon,
  deactivateMerchantCoupon,
  listMerchantBundles,
  listMerchantCoupons,
} from "../api/promotions.js";
  listMerchantNearbyDemands,
  submitMerchantOffer,
} from "../api/demands.js";
import {
  createStore,
  downloadMerchantCsvReport,
  getMerchantAnalyticsOverview,
  getMerchantBackShelfImpact,
  getMerchantProductInsights,
  getMyStore,
  getMyStoreAnalytics,
  updateMyStoreVisibility,
} from "../api/stores.js";
import {
  createMyStory,
  deleteMyStory,
  listMyStories,
  updateMyStory,
  uploadStoryImage,
} from "../api/stories.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderMerchantImpactCard } from "../components/impactCard.js";
import {
  createMerchantRepairService,
  deleteMerchantRepairService,
  getMerchantImpact,
  listMerchantRepairAppointments,
  listMerchantRepairServices,
  updateRepairAppointmentStatus,
} from "../api/repair.js";
import { renderPagination } from "../components/pagination.js";
import { renderQrPosterCard } from "../components/qrPosterCard.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const subtitleEl = document.getElementById("merchant-store-subtitle");
const storeActionsEl = document.getElementById("merchant-store-actions");
const createStoreSection = document.getElementById("merchant-create-store-section");
const createStoreForm = document.getElementById("create-store-form");
const dashboardBody = document.getElementById("merchant-dashboard-body");
const verificationAlert = document.getElementById("merchant-verification-alert");

const tabProductsBtn = document.getElementById("mp-tab-products");
const tabOrdersBtn = document.getElementById("mp-tab-orders");
const tabQuestionsBtn = document.getElementById("mp-tab-questions");
const tabStoriesBtn = document.getElementById("mp-tab-stories");
const tabQrBtn = document.getElementById("mp-tab-qr");
const tabPromotionsBtn = document.getElementById("mp-tab-promotions");
const tabAnalyticsBtn = document.getElementById("mp-tab-analytics");
const tabDemandsBtn = document.getElementById("mp-tab-demands");

const sectionProducts = document.getElementById("mp-section-products");
const sectionOrders = document.getElementById("mp-section-orders");
const sectionQuestions = document.getElementById("mp-section-questions");
const sectionStories = document.getElementById("mp-section-stories");
const sectionQr = document.getElementById("mp-section-qr");
const qrPosterRoot = document.getElementById("mp-qr-poster-root");
let lastAnalytics = null;

const createStoryForm = document.getElementById("create-story-form");
const storiesListEl = document.getElementById("mp-stories-list");
const storiesPaginationEl = document.getElementById("mp-stories-pagination");
const sectionPromotions = document.getElementById("mp-section-promotions");

const createCouponForm = document.getElementById("create-coupon-form");
const createBundleForm = document.getElementById("create-bundle-form");
const bdProductCheckboxes = document.getElementById("bd-product-checkboxes");
const couponsListEl = document.getElementById("mp-coupons-list");
const bundlesListEl = document.getElementById("mp-bundles-list");
const sectionAnalytics = document.getElementById("mp-section-analytics");
const sectionDemands = document.getElementById("mp-section-demands");

const npForm = document.getElementById("create-product-form");
const npCategory = document.getElementById("np-category");
const npImageInput = document.getElementById("np-image");
const npPreviewWrap = document.getElementById("np-preview-wrap");
const npPreviewImg = document.getElementById("np-preview-img");

const productsListEl = document.getElementById("mp-products-list");
const productsPaginationEl = document.getElementById("mp-products-pagination");
const ordersListEl = document.getElementById("mp-orders-list");
const ordersPaginationEl = document.getElementById("mp-orders-pagination");
const questionsListEl = document.getElementById("mp-questions-list");
const questionsPaginationEl = document.getElementById("mp-questions-pagination");
const demandsListEl = document.getElementById("mp-demands-list");
const demandsPaginationEl = document.getElementById("mp-demands-pagination");
const demandsNeighborhoodOnly = document.getElementById("mp-demands-neighborhood-only");

const anStartInput = document.getElementById("an-start-date");
const anEndInput = document.getElementById("an-end-date");
const anApplyRangeBtn = document.getElementById("an-apply-range-btn");
const anExportOrdersBtn = document.getElementById("an-export-orders-csv");
const anExportInventoryBtn = document.getElementById("an-export-inventory-csv");
const anPrintPdfBtn = document.getElementById("an-print-pdf-btn");
const anInsightFilter = document.getElementById("an-insight-filter");
const anChartContainer = document.getElementById("an-revenue-chart");
const anInsightsListEl = document.getElementById("an-insights-list");
const anInsightsPaginationEl = document.getElementById("an-insights-pagination");

let productsPage = 1;
let ordersPage = 1;
let questionsPage = 1;
let storiesPage = 1;
let insightsPage = 1;
let demandsPage = 1;
let currentStore = null;

async function loadAnalytics() {
  try {
    const [an, lowRes] = await Promise.all([
      getMyStoreAnalytics(),
      listMyLowStockProducts({ limit: 5 }),
    ]);
    lastAnalytics = an;
    document.getElementById("an-views").textContent = String(an.view_count ?? 0);
    document.getElementById("an-products").textContent = `${an.showcase_product_count ?? an.vitrin_product_count ?? 0} / ${an.back_shelf_product_count ?? an.arka_raf_product_count ?? 0}`;
    document.getElementById("an-orders").textContent = String(an.pending_orders ?? an.pending_order_count ?? 0);
    document.getElementById("an-rating").textContent = Number(an.average_rating ?? 0).toFixed(1);
    const lowCount = lowRes?.pagination?.total_items ?? (lowRes?.items?.length || 0);
    document.getElementById("an-low-stock").textContent = `Kritik stok: ${lowCount} ürün`;
  } catch {
    // ignore
  }
}

function renderStoreHeaderControls(store) {
  clearElement(storeActionsEl);
  if (subtitleEl) {
    subtitleEl.textContent = `${store.name} (${store.district}, ${store.city}) — Durum: ${store.verification_badge || store.verification_status}`;
  }

  if (store.verification_status === "beklemede") {
    verificationAlert.className = "alert alert-warning";
    verificationAlert.textContent =
      "Mağazanız yönetici doğrulaması bekliyor. Onaylandıktan sonra müşterilere açık yayınlanacaktır.";
    verificationAlert.hidden = false;
  } else if (store.verification_status === "reddedildi") {
    verificationAlert.className = "alert alert-danger";
    verificationAlert.textContent = `Mağaza başvurunuz reddedildi: ${store.rejection_reason || "Bilgilerinizi güncelleyip yeniden gönderebilirsiniz."}`;
    verificationAlert.hidden = false;
  } else {
    verificationAlert.hidden = true;
  }

  const toggleBtn = createEl("button", {
    className: store.is_published ? "btn btn-outline btn-sm" : "btn btn-secondary btn-sm",
    text: store.is_published ? "Vitrini Kapalı Moda Al" : "Vitrini Yayına Al",
    attrs: { type: "button" },
  });
  toggleBtn.addEventListener("click", async () => {
    try {
      const updated = await updateMyStoreVisibility(!store.is_published);
      currentStore = updated;
      showToast(
        updated.is_published ? "Vitrininiz yayına alındı." : "Vitrininiz kapalı moda alındı.",
        { type: "success" }
      );
      renderStoreHeaderControls(updated);
    } catch (err) {
      showToast(err.message || "Vitrin görünürlüğü değiştirilemedi.", { type: "danger" });
    }
  });
  storeActionsEl.appendChild(toggleBtn);

  if (store.slug) {
    storeActionsEl.appendChild(
      createEl("a", {
        className: "btn btn-sm",
        text: "Vitrini Görüntüle",
        attrs: { href: `./magaza.html?slug=${encodeURIComponent(store.slug)}` },
      })
    );
  }
}

async function loadProducts() {
  renderSkeletonCards(productsListEl, { count: 4, withMedia: false });
  try {
    const res = await listMyProducts({ page: productsPage, limit: 10 });
    const items = res.items || [];
    clearElement(productsListEl);

    if (items.length === 0) {
      clearElement(productsPaginationEl);
      renderEmptyState(productsListEl, {
        title: "Henüz ürün eklemediniz",
        description: "Yukarıdaki formu kullanarak Ana Vitrin veya Arka Raf ürününüzü ekleyebilirsiniz.",
      });
      return;
    }

    for (const product of items) {
      const visSelect = createEl("select", {
        className: "select",
        attrs: { "aria-label": `${product.name} görünürlük durumu` },
        children: [
          createEl("option", { text: "Ana Vitrin", attrs: { value: "vitrin" } }),
          createEl("option", { text: "Arka Raftan Sergile", attrs: { value: "arka_raf" } }),
          createEl("option", { text: "Taslak", attrs: { value: "taslak" } }),
        ],
      });
      visSelect.value = product.visibility_status;
      visSelect.addEventListener("change", async () => {
        try {
          await updateMyProductVisibility(product.id, visSelect.value);
          showToast("Ürün görünürlüğü güncellendi.", { type: "success" });
          loadAnalytics();
        } catch (err) {
          showToast(err.message || "Görünürlük güncellenemedi.", { type: "danger" });
          visSelect.value = product.visibility_status;
        }
      });

      const stockInput = createEl("input", {
        className: "input",
        attrs: {
          type: "number",
          min: 0,
          value: String(product.stock_quantity),
          style: "width:96px",
          "aria-label": `${product.name} stok adedi`,
        },
      });
      const stockBtn = createEl("button", {
        className: "btn btn-outline btn-sm",
        text: "Stok Kaydet",
        attrs: { type: "button" },
      });
      stockBtn.addEventListener("click", async () => {
        try {
          await updateMyProductStock(product.id, { stock_quantity: Number(stockInput.value) });
          showToast("Stok güncellendi.", { type: "success" });
          loadAnalytics();
        } catch (err) {
          showToast(err.message || "Stok güncellenemedi.", { type: "danger" });
        }
      });

      productsListEl.appendChild(
        createEl("article", {
          className: "card",
          children: [
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [
                createEl("div", {
                  children: [
                    createEl("strong", { text: product.name }),
                    createEl("p", {
                      className: "meta-text",
                      text: `${formatCurrency(product.price)} · Stok: ${product.stock_quantity}`,
                    }),
                  ],
                }),
                createEl("div", {
                  className: "cluster",
                  children: [visSelect, stockInput, stockBtn],
                }),
              ],
            }),
          ],
        })
      );
    }

    renderPagination(productsPaginationEl, res.pagination, (nextPage) => {
      productsPage = nextPage;
      loadProducts();
    });
  } catch (err) {
    showToast(err.message || "Ürünler yüklenemedi.", { type: "danger" });
  }
}

async function loadOrders() {
  renderSkeletonCards(ordersListEl, { count: 4, withMedia: false });
  try {
    const res = await listMerchantOrders({ page: ordersPage, limit: 10 });
    const items = res.items || [];
    clearElement(ordersListEl);

    if (items.length === 0) {
      clearElement(ordersPaginationEl);
      renderEmptyState(ordersListEl, {
        title: "Henüz mağaza siparişi yok",
        description: "Müşteriler sipariş verdikçe burada listelenecektir.",
      });
      return;
    }

    for (const order of items) {
      const statusSelect = createEl("select", {
        className: "select",
        attrs: { "aria-label": `Sipariş #${order.id} durumu` },
        children: [
          createEl("option", { text: "Onay Bekliyor", attrs: { value: "beklemede" } }),
          createEl("option", { text: "Onayla", attrs: { value: "onaylandi" } }),
          createEl("option", { text: "Hazırlanıyor", attrs: { value: "hazirlaniyor" } }),
          createEl("option", { text: "Teslime Hazır", attrs: { value: "teslime_hazir" } }),
          createEl("option", { text: "Tamamlandı", attrs: { value: "tamamlandi" } }),
          createEl("option", { text: "İptal Et", attrs: { value: "iptal" } }),
        ],
      });
      statusSelect.value = order.status;

      const saveBtn = createEl("button", {
        className: "btn btn-sm",
        text: "Durumu Güncelle",
        attrs: { type: "button" },
      });
      saveBtn.addEventListener("click", async () => {
        try {
          const uRes = await updateMerchantOrderStatus(order.id, statusSelect.value);
          showToast(uRes.message || "Sipariş durumu güncellendi.", { type: "success" });
          loadOrders();
          loadAnalytics();
        } catch (err) {
          showToast(err.message || "Durum güncellenemedi.", { type: "danger" });
        }
      });

      ordersListEl.appendChild(
        createEl("article", {
          className: "card stack",
          children: [
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [
                createEl("strong", {
                  text: `Sipariş #${order.id} — ${formatCurrency(order.total_amount)}`,
                }),
                createEl("span", {
                  className: "badge badge-info",
                  text: order.status_label || order.status,
                }),
              ],
            }),
            createEl("p", {
              className: "meta-text",
              text: `Tarih: ${formatDateTime(order.created_at)}${order.pickup_code ? ` · Gel-Al Kodu: ${order.pickup_code}` : ""}`,
            }),
            createEl("div", { className: "cluster", children: [statusSelect, saveBtn] }),
          ],
        })
      );
    }

    renderPagination(ordersPaginationEl, res.pagination, (nextPage) => {
      ordersPage = nextPage;
      loadOrders();
    });
  } catch (err) {
    showToast(err.message || "Siparişler yüklenemedi.", { type: "danger" });
  }
}

async function loadQuestions() {
  renderSkeletonCards(questionsListEl, { count: 4, withMedia: false });
  try {
    const res = await listMerchantQuestions({ page: questionsPage, limit: 10 });
    const items = res.items || [];
    clearElement(questionsListEl);

    if (items.length === 0) {
      clearElement(questionsPaginationEl);
      renderEmptyState(questionsListEl, {
        title: "Henüz ürün sorusu yok",
        description: "Müşteriler ürünleriniz hakkında soru sorduğunda burada yanıtlayabilirsiniz.",
      });
      return;
    }

    for (const q of items) {
      const children = [
        createEl("div", {
          className: "cluster",
          children: [
            createEl("strong", { text: q.product_name }),
            createEl("span", {
              className: q.status === "yanitlandi" ? "badge badge-success" : "badge badge-warning",
              text: q.status === "yanitlandi" ? "Yanıtlandı" : "Yanıt Bekliyor",
            }),
          ],
        }),
        createEl("p", { text: `Müşteri Sorusu: ${q.question_text}`, attrs: { style: "margin:0" } }),
      ];

      if (q.status === "yanitlandi") {
        children.push(
          createEl("p", {
            className: "meta-text",
            text: `Yanıtınız: ${q.answer_text} (${q.is_public ? "Herkese Açık" : "Gizli"})`,
          })
        );
      } else {
        const answerInput = createEl("textarea", {
          className: "textarea",
          attrs: { placeholder: "Yanıtınızı yazın (en az 5 karakter)...", minlength: 5 },
        });
        const publicChk = createEl("input", { attrs: { type: "checkbox", checked: true } });
        const sendBtn = createEl("button", {
          className: "btn btn-sm",
          text: "Yanıtı Gönder",
          attrs: { type: "button" },
        });
        sendBtn.addEventListener("click", async () => {
          const text = answerInput.value.trim();
          if (text.length < 5) {
            showToast("Yanıt en az 5 karakter olmalıdır.", { type: "warning" });
            return;
          }
          try {
            const aRes = await answerMerchantQuestion(q.id, {
              answer_text: text,
              is_public: Boolean(publicChk.checked),
            });
            showToast(aRes.message || "Yanıt kaydedildi.", { type: "success" });
            loadQuestions();
          } catch (err) {
            showToast(err.message || "Yanıt gönderilemedi.", { type: "danger" });
          }
        });
        children.push(
          answerInput,
          createEl("label", {
            className: "checkbox-row",
            children: [publicChk, document.createTextNode("Ürün sayfasında herkese açık yayınla")],
          }),
          sendBtn
        );
      }

      questionsListEl.appendChild(createEl("article", { className: "card stack", children }));
    }

    renderPagination(questionsPaginationEl, res.pagination, (nextPage) => {
      questionsPage = nextPage;
      loadQuestions();
    });
  } catch (err) {
    showToast(err.message || "Sorular yüklenemedi.", { type: "danger" });
  }
}

async function loadStories() {
  if (!storiesListEl) return;
  renderSkeletonCards(storiesListEl, 2);
  try {
    const res = await listMyStories({ page: storiesPage, limit: 10 });
    const items = res.items || [];
    clearElement(storiesListEl);
    if (items.length === 0) {
      clearElement(storiesPaginationEl);
      renderEmptyState(storiesListEl, {
        title: "Henüz zanaat hikâyesi eklemediniz",
        description: "Yukarıdaki formdan dükkânınızın veya arka raftaki bir ürünün hikâyesini paylaşın.",
function formatIsoDate(d) {
  return d.toISOString().slice(0, 10);
}

function applyDatePreset(preset) {
  const today = new Date();
  const endStr = formatIsoDate(today);
  let startDate = new Date(today);

  if (preset === "7d") {
    startDate.setDate(today.getDate() - 6);
  } else if (preset === "30d") {
    startDate.setDate(today.getDate() - 29);
  } else if (preset === "month") {
    startDate = new Date(today.getFullYear(), today.getMonth(), 1);
  } else {
    return;
  }

  if (anStartInput) anStartInput.value = formatIsoDate(startDate);
  if (anEndInput) anEndInput.value = endStr;
}

function renderRevenueSvgChart(points) {
  if (!anChartContainer) return;
  clearElement(anChartContainer);

  const hasActivity = Array.isArray(points) && points.some((p) => Number(p.revenue) > 0 || p.order_count > 0);
  if (!Array.isArray(points) || points.length === 0 || !hasActivity) {
    renderEmptyState(anChartContainer, {
      icon: "📊",
      title: "Seçilen Dönemde Sipariş Verisi Yok",
      description: "Bu tarih aralığında tamamlanmış sipariş veya ciro kaydı oluştuğunda günlük trend grafiği burada görüntülenecektir.",
    });
    return;
  }

  const svgNS = "http://www.w3.org/2000/svg";
  const width = Math.max(520, points.length * 22);
  const height = 220;
  const padLeft = 56;
  const padRight = 18;
  const padTop = 20;
  const padBottom = 34;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;

  const maxRev = Math.max(1, ...points.map((p) => Number(p.revenue || 0)));
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("class", "bi-svg-chart");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Günlük ciro trend grafiği");

  const axisLine = document.createElementNS(svgNS, "line");
  axisLine.setAttribute("x1", String(padLeft));
  axisLine.setAttribute("y1", String(padTop + chartH));
  axisLine.setAttribute("x2", String(width - padRight));
  axisLine.setAttribute("y2", String(padTop + chartH));
  axisLine.setAttribute("stroke", "#cbd5e1");
  axisLine.setAttribute("stroke-width", "1");
  svg.appendChild(axisLine);

  const maxLabel = document.createElementNS(svgNS, "text");
  maxLabel.setAttribute("x", String(padLeft - 6));
  maxLabel.setAttribute("y", String(padTop + 10));
  maxLabel.setAttribute("text-anchor", "end");
  maxLabel.setAttribute("font-size", "10");
  maxLabel.setAttribute("fill", "#64748b");
  maxLabel.textContent = `${Math.round(maxRev)} ₺`;
  svg.appendChild(maxLabel);

  const barStep = chartW / points.length;
  const barWidth = Math.max(6, Math.min(28, barStep * 0.65));

  points.forEach((pt, idx) => {
    const rev = Number(pt.revenue || 0);
    const barH = (rev / maxRev) * chartH;
    const x = padLeft + idx * barStep + (barStep - barWidth) / 2;
    const y = padTop + chartH - barH;

    const rect = document.createElementNS(svgNS, "rect");
    rect.setAttribute("x", x.toFixed(1));
    rect.setAttribute("y", y.toFixed(1));
    rect.setAttribute("width", barWidth.toFixed(1));
    rect.setAttribute("height", Math.max(2, barH).toFixed(1));
    rect.setAttribute("rx", "3");
    rect.setAttribute("fill", rev > 0 ? "#1f6feb" : "#e2e8f0");

    const title = document.createElementNS(svgNS, "title");
    title.textContent = `${pt.date}: ${formatCurrency(rev)} (${pt.order_count} sipariş)`;
    rect.appendChild(title);
    svg.appendChild(rect);

    if (points.length <= 15 || idx === 0 || idx === points.length - 1 || idx % Math.ceil(points.length / 6) === 0) {
      const label = document.createElementNS(svgNS, "text");
      label.setAttribute("x", (x + barWidth / 2).toFixed(1));
      label.setAttribute("y", String(height - 10));
      label.setAttribute("text-anchor", "middle");
      label.setAttribute("font-size", "10");
      label.setAttribute("fill", "#64748b");
      label.textContent = String(pt.date).slice(5);
      svg.appendChild(label);
    }
  });

  anChartContainer.appendChild(svg);
}

const INSIGHT_TAG_LABELS = {
  en_cok_satan: { label: "En Çok Satan", cls: "badge badge-success" },
  fiyat_gozden_gecir: { label: "Fiyat/Açıklama İncele", cls: "badge badge-warning" },
  kritik_stok_hizi: { label: "Kritik Stok Hızı", cls: "badge badge-danger" },
};

async function loadBiAnalytics() {
  if (!anStartInput?.value || !anEndInput?.value) {
    applyDatePreset("30d");
  }
  const start_date = anStartInput?.value || undefined;
  const end_date = anEndInput?.value || undefined;
  const insight_type = anInsightFilter?.value || "all";

  if (start_date && end_date && start_date > end_date) {
    showToast("Başlangıç tarihi bitiş tarihinden büyük olamaz.", { type: "warning" });
    return;
  }

  if (anInsightsListEl) {
    clearElement(anInsightsListEl);
    anInsightsListEl.appendChild(renderSkeletonCards(3));
  }

  try {
    const [overview, backShelf, insightsRes] = await Promise.all([
      getMerchantAnalyticsOverview({ start_date, end_date }),
      getMerchantBackShelfImpact({ start_date, end_date }),
      getMerchantProductInsights({ start_date, end_date, insight_type, page: insightsPage, limit: 10 }),
    ]);

    document.getElementById("bi-revenue").textContent = formatCurrency(overview.total_revenue);
    document.getElementById("bi-avg-basket").textContent = `Ort. Sepet: ${formatCurrency(overview.average_basket_amount)}`;
    document.getElementById("bi-orders").textContent = String(overview.order_count ?? 0);
    document.getElementById("bi-delivery-mix").textContent =
      `Gel-Al: %${overview.pickup_ratio_percent} · Teslimat: %${overview.local_delivery_ratio_percent}`;
    document.getElementById("bi-qr-scans").textContent = String(overview.qr_scan_count ?? 0);
    document.getElementById("bi-backshelf-revenue").textContent = formatCurrency(backShelf.back_shelf_revenue);
    document.getElementById("bi-backshelf-conv").textContent =
      `Dönüşüm: %${backShelf.conversion_rate_percent} · Pay: %${backShelf.revenue_share_percent}`;

    const trendSummary = document.getElementById("bi-trend-summary");
    if (trendSummary) {
      trendSummary.textContent = `${overview.start_date} – ${overview.end_date}`;
    }
    const printStoreName = document.getElementById("an-print-store-name");
    const printPeriod = document.getElementById("an-print-period");
    if (printStoreName) printStoreName.textContent = `${overview.store_name} — Dönem Performans Raporu`;
    if (printPeriod) printPeriod.textContent = `Rapor Dönemi: ${overview.start_date} – ${overview.end_date}`;

    renderRevenueSvgChart(overview.daily_trend || []);

    clearElement(anInsightsListEl);
    clearElement(anInsightsPaginationEl);
    const items = insightsRes?.items || [];
    if (!items.length) {
      renderEmptyState(anInsightsListEl, {
        icon: "📦",
        title: "Ürün İçgörüsü Bulunamadı",
        description: "Seçilen tarih aralığı ve filtre için görüntülenecek ürün performans verisi yok.",
async function loadNearbyDemands() {
  if (!demandsListEl) return;
  renderSkeletonCards(demandsListEl, 3);
  clearElement(demandsPaginationEl);

  try {
    const [demandsRes, productsRes] = await Promise.all([
      listMerchantNearbyDemands({
        page: demandsPage,
        limit: 10,
        neighborhood_only: Boolean(demandsNeighborhoodOnly?.checked),
      }),
      listMyProducts({ page: 1, limit: 50 }),
    ]);

    const items = demandsRes.items || [];
    const storeProducts = (productsRes.items || []).filter(
      (p) => p.visibility_status === "vitrin" || p.visibility_status === "arka_raf"
    );

    clearElement(demandsListEl);
    if (!items.length) {
      renderEmptyState(demandsListEl, {
        title: "Açık mahalle talebi bulunmuyor",
        message: "Bölgenizdeki müşteriler yeni bir ürün aradığında burada görünecektir.",
      });
      return;
    }

    for (const story of items) {
      const toggleBtn = createEl("button", {
        className: "btn btn-outline btn-sm",
        text: story.is_published ? "Taslağa Al" : "Yayınla",
        attrs: { type: "button" },
      });
      toggleBtn.addEventListener("click", async () => {
        try {
          await updateMyStory(story.id, { is_published: !story.is_published });
          showToast(
            story.is_published ? "Hikâye taslağa alındı." : "Hikâye vitrinde yayınlandı.",
            { type: "success" }
          );
          loadStories();
        } catch (err) {
          showToast(err.message || "Hikâye güncellenemedi.", { type: "danger" });
        }
      });

      const delBtn = createEl("button", {
        className: "btn btn-outline btn-sm",
        text: "Sil",
        attrs: { type: "button" },
      });
      delBtn.addEventListener("click", async () => {
        try {
          await deleteMyStory(story.id);
          showToast("Zanaat hikâyesi silindi.", { type: "info" });
          loadStories();
        } catch (err) {
          showToast(err.message || "Hikâye silinemedi.", { type: "danger" });
        }
      });

      const children = [
        createEl("div", {
          className: "cluster",
          attrs: { style: "justify-content:space-between; align-items:center" },
          children: [
            createEl("strong", { text: story.title }),
            createEl("span", {
              className: story.is_published ? "badge badge-success" : "badge",
              text: story.is_published ? "Yayında" : "Taslak",
            }),
          ],
        }),
        createEl("p", { text: story.story_text, attrs: { style: "margin:0" } }),
      ];

      if (story.care_tip) {
        children.push(
          createEl("p", {
            className: "meta-text",
            text: `Bakım Önerisi: ${story.care_tip}`,
            attrs: { style: "margin:0" },
          })
        );
      }

      children.push(
        createEl("div", {
          className: "cluster",
          children: [toggleBtn, delBtn],
        })
      );

      storiesListEl.appendChild(createEl("article", { className: "card stack", children }));
    }

    renderPagination(storiesPaginationEl, res.pagination, (nextPage) => {
      storiesPage = nextPage;
      loadStories();
    });
  } catch (err) {
    clearElement(storiesListEl);
    showToast(err.message || "Zanaat hikâyeleri yüklenemedi.", { type: "danger" });
  }
}

createStoryForm?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("st-submit-btn");
  btn.disabled = true;
  try {
    const yearsRaw = document.getElementById("st-years").value;
    const story = await createMyStory({
      title: document.getElementById("st-title").value.trim(),
      story_text: document.getElementById("st-text").value.trim(),
      care_tip: document.getElementById("st-care").value.trim() || null,
      years_of_craft: yearsRaw !== "" ? Number(yearsRaw) : null,
      is_published: Boolean(document.getElementById("st-published").checked),
    });

    const imageInput = document.getElementById("st-image");
    const file = imageInput?.files?.[0];
    if (file && story?.id) {
      await uploadStoryImage(story.id, file);
    }

    createStoryForm.reset();
    showToast("Zanaat hikâyeniz başarıyla kaydedildi.", { type: "success" });
    storiesPage = 1;
    loadStories();
  } catch (err) {
    showToast(err.message || "Hikâye kaydedilemedi.", { type: "danger" });
  } finally {
    btn.disabled = false;
  }
});

async function loadPromotions() {
  if (bdProductCheckboxes) {
    clearElement(bdProductCheckboxes);
    try {
      const prodRes = await listMyProducts({ page: 1, limit: 50 });
      const activeProds = (prodRes.items || []).filter(
        (p) => (p.visibility_status === "vitrin" || p.visibility_status === "arka_raf") && Number(p.stock_quantity) > 0
      );
      if (activeProds.length < 2) {
        bdProductCheckboxes.appendChild(
          createEl("p", {
            className: "meta-text",
            text: "Fırsat paketi için stokta ve yayında en az 2 ürününüz olmalıdır.",
          })
        );
      } else {
        for (const p of activeProds) {
          const chk = createEl("input", {
            attrs: { type: "checkbox", name: "bd-products", value: String(p.id) },
          });
          bdProductCheckboxes.appendChild(
            createEl("label", {
              className: "checkbox-row",
              children: [
                chk,
                document.createTextNode(`${p.name} (${formatCurrency(p.price)} · Stok: ${p.stock_quantity})`),
              ],
            })
          );
        }
      }
    } catch {
      // ignore
    }
  }

  if (couponsListEl) {
    clearElement(couponsListEl);
    try {
      const res = await listMerchantCoupons({ page: 1, limit: 20 });
      const items = res.items || [];
      if (items.length === 0) {
        renderEmptyState(couponsListEl, {
          title: "Henüz kupon tanımlamadınız",
          description: "Müşterilerinize özel sadakat kuponları oluşturabilirsiniz.",
        });
      } else {
        for (const coupon of items) {
          const valLabel =
            coupon.discount_type === "yuzde"
              ? `%${coupon.discount_value}`
              : formatCurrency(coupon.discount_value);
          const children = [
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [
                createEl("strong", { text: `${coupon.code} — ${valLabel} İndirim` }),
                createEl("span", {
                  className: coupon.is_active ? "badge badge-success" : "badge badge-danger",
                  text: coupon.is_active ? "Aktif" : "Pasif",
                }),
              ],
            }),
            createEl("p", {
              className: "meta-text",
              text: `Kullanım: ${coupon.used_count} / ${coupon.usage_limit ?? "Sınırsız"} · Min. Sepet: ${formatCurrency(coupon.min_cart_amount)} · Bitiş: ${formatDateTime(coupon.expires_at)}`,
            }),
          ];
          if (coupon.is_active) {
            const deactBtn = createEl("button", {
              className: "btn btn-outline btn-sm",
              text: "Pasife Al",
              attrs: { type: "button" },
            });
            deactBtn.addEventListener("click", async () => {
              try {
                await deactivateMerchantCoupon(coupon.id);
                showToast(`'${coupon.code}' kuponu pasife alındı.`, { type: "info" });
                loadPromotions();
              } catch (err) {
                showToast(err.message || "Kupon pasife alınamadı.", { type: "danger" });
              }
            });
            children.push(createEl("div", { className: "cluster", children: [deactBtn] }));
          }
          couponsListEl.appendChild(createEl("article", { className: "card stack", children }));
        }
      }
    } catch (err) {
      showToast(err.message || "Kuponlar yüklenemedi.", { type: "danger" });
    }
  }

  if (bundlesListEl) {
    clearElement(bundlesListEl);
    try {
      const bRes = await listMerchantBundles({ page: 1, limit: 20 });
      const bItems = bRes.items || [];
      if (bItems.length === 0) {
        renderEmptyState(bundlesListEl, {
          title: "Henüz fırsat paketi oluşturmadınız",
          description: "Arka raftaki 2-4 ürünü avantajlı fiyatla birleştirebilirsiniz.",
        });
      } else {
        for (const bundle of bItems) {
          bundlesListEl.appendChild(
            createEl("article", {
              className: "card bundle-card stack",
              children: [
                createEl("div", {
                  className: "cluster",
                  attrs: { style: "justify-content:space-between" },
                  children: [
                    createEl("strong", { text: bundle.title }),
                    createEl("span", {
                      className: bundle.is_in_stock ? "badge badge-discount" : "badge badge-danger",
                      text: bundle.is_in_stock
                        ? `%${bundle.savings_percent} Avantaj · Stok: ${bundle.available_stock}`
                        : "Stok Yetersiz",
                    }),
                  ],
                }),
                createEl("p", {
                  className: "meta-text",
                  text: `Paket Fiyatı: ${formatCurrency(bundle.bundle_price)} (Tekil Toplam: ${formatCurrency(bundle.normal_total_price)})`,
                }),
              ],
            })
          );
        }
      }
    } catch (err) {
      showToast(err.message || "Fırsat paketleri yüklenemedi.", { type: "danger" });
    }
    const wrap = createEl("div", { className: "bi-insight-table-wrap" });
    const table = createEl("table", { className: "bi-insight-table" });
    const thead = createEl("thead");
    const headRow = createEl("tr", {
      children: [
        createEl("th", { text: "Ürün" }),
        createEl("th", { text: "Konum" }),
        createEl("th", { text: "Görüntülenme" }),
        createEl("th", { text: "Satış / Ciro" }),
        createEl("th", { text: "Stok / Tükenme" }),
        createEl("th", { text: "Öneri & Etiketler" }),
      ],
    });
    thead.appendChild(headRow);
    table.appendChild(thead);

    const tbody = createEl("tbody");
    for (const item of items) {
      const tagChips = (item.insight_tags || []).map((t) => {
        const meta = INSIGHT_TAG_LABELS[t] || { label: t, cls: "badge" };
        return createEl("span", { className: meta.cls, text: meta.label });
      });

      const runwayText =
        item.estimated_days_to_stockout !== null && item.estimated_days_to_stockout !== undefined
          ? `${item.stock_quantity} adet (~${item.estimated_days_to_stockout} gün)`
          : `${item.stock_quantity} adet`;

      const recChildren = [...tagChips];
      if (item.recommendation) {
        recChildren.push(createEl("p", { className: "text-muted", text: item.recommendation }));
      }

      tbody.appendChild(
        createEl("tr", {
          children: [
            createEl("td", { text: item.name }),
            createEl("td", { text: item.visibility_status === "arka_raf" ? "Arka Raf" : "Ana Vitrin" }),
            createEl("td", { text: `${item.period_views} (%${item.conversion_rate_percent})` }),
            createEl("td", { text: `${item.units_sold} adet · ${formatCurrency(item.revenue)}` }),
            createEl("td", { text: runwayText }),
            createEl("td", { children: [createEl("div", { className: "cluster", children: recChildren })] }),
          ],
        })
      );
    }
    table.appendChild(tbody);
    wrap.appendChild(table);
    anInsightsListEl.appendChild(wrap);

    renderPagination(anInsightsPaginationEl, insightsRes.pagination, (nextPage) => {
      insightsPage = nextPage;
      loadBiAnalytics();
    });
  } catch (err) {
    clearElement(anInsightsListEl);
    showToast(err.message || "Analitik verileri yüklenemedi.", { type: "danger" });
    for (const demand of items) {
      const nbBadge = demand.same_neighborhood
        ? createEl("span", { className: "badge badge-vitrin", text: "Aynı Mahalle" })
        : createEl("span", { className: "badge badge-muted", text: demand.neighborhood });

      const urgencyBadge =
        demand.urgency === "bugun_lazim"
          ? createEl("span", { className: "badge badge-danger", text: "Bugün Lazım" })
          : createEl("span", { className: "badge badge-muted", text: "Normal" });

      const card = createEl("article", {
        className: "card stack",
        children: [
          createEl("div", {
            className: "cluster",
            attrs: { style: "justify-content: space-between" },
            children: [
              createEl("strong", { text: demand.title }),
              createEl("div", {
                className: "cluster",
                children: [nbBadge, urgencyBadge],
              }),
            ],
          }),
          createEl("p", { className: "meta-text", text: demand.description }),
          createEl("p", {
            className: "meta-text",
            text: `Kategori: ${demand.category_name || "-"} · Maks. Bütçe: ${formatCurrency(demand.max_budget)} · Son: ${formatDateTime(demand.expires_at)}`,
          }),
        ],
      });

      if (demand.already_offered) {
        card.appendChild(
          createEl("span", {
            className: "badge badge-success",
            text: "Bu talebe teklifiniz iletildi",
          })
        );
      } else {
        const productSelect = createEl("select", { className: "select" });
        productSelect.appendChild(
          createEl("option", {
            text: "Özel stok (ürün bağlamadan teklif ver)",
            attrs: { value: "" },
          })
        );
        for (const p of storeProducts) {
          const visLabel = p.visibility_status === "arka_raf" ? "Arka Raf" : "Ana Vitrin";
          productSelect.appendChild(
            createEl("option", {
              text: `${p.name} (${visLabel} · ${formatCurrency(p.price)})`,
              attrs: { value: String(p.id) },
            })
          );
        }

        const priceInput = createEl("input", {
          className: "input",
          attrs: {
            type: "number",
            step: "0.01",
            min: "1",
            required: true,
            placeholder: "Teklif Fiyatı (TL)",
            value: String(demand.max_budget),
          },
        });
        const readyInput = createEl("input", {
          className: "input",
          attrs: {
            type: "number",
            min: "5",
            max: "2880",
            required: true,
            value: "30",
            placeholder: "Hazır olma (dk)",
          },
        });
        const noteInput = createEl("input", {
          className: "input",
          attrs: {
            type: "text",
            maxlength: "500",
            placeholder: "Arka raf stok durumu veya teslim notu...",
          },
        });

        productSelect.addEventListener("change", () => {
          const selected = storeProducts.find((p) => String(p.id) === productSelect.value);
          if (selected) {
            priceInput.value = String(selected.price);
          }
        });

        const offerBtn = createEl("button", {
          className: "btn btn-sm",
          text: "Teklif Gönder",
          attrs: { type: "submit" },
        });

        const offerForm = createEl("form", {
          className: "grid-3",
          children: [
            createEl("div", {
              className: "form-group",
              children: [
                createEl("label", { className: "form-label", text: "Ürün Bağla (Opsiyonel)" }),
                productSelect,
              ],
            }),
            createEl("div", {
              className: "form-group",
              children: [
                createEl("label", { className: "form-label", text: "Teklif Fiyatı (TL)" }),
                priceInput,
              ],
            }),
            createEl("div", {
              className: "form-group",
              children: [
                createEl("label", { className: "form-label", text: "Hazır Olma (dk)" }),
                readyInput,
              ],
            }),
            createEl("div", {
              className: "form-group",
              attrs: { style: "grid-column: 1 / -1" },
              children: [
                createEl("label", { className: "form-label", text: "Stok / Teslimat Notu" }),
                noteInput,
              ],
            }),
            createEl("div", {
              attrs: { style: "grid-column: 1 / -1" },
              children: [offerBtn],
            }),
          ],
        });

        offerForm.addEventListener("submit", async (e) => {
          e.preventDefault();
          offerBtn.disabled = true;
          try {
            await submitMerchantOffer(demand.id, {
              product_id: productSelect.value ? Number(productSelect.value) : null,
              offered_price: Number(priceInput.value).toFixed(2),
              pickup_ready_minutes: Number(readyInput.value),
              note: noteInput.value.trim() || null,
            });
            showToast("Teklifiniz müşteriye başarıyla iletildi!", { type: "success" });
            await loadNearbyDemands();
          } catch (err) {
            showToast(err?.message || "Teklif gönderilemedi.", { type: "danger" });
            offerBtn.disabled = false;
          }
        });

        card.appendChild(offerForm);
      }

      demandsListEl.appendChild(card);
    }

    renderPagination(demandsPaginationEl, demandsRes.pagination, (p) => {
      demandsPage = p;
      loadNearbyDemands();
    });
  } catch (err) {
    clearElement(demandsListEl);
    showToast(err?.message || "Mahalle talepleri yüklenemedi.", { type: "danger" });
  }
}

function setTab(tab) {
  tabProductsBtn?.setAttribute("aria-selected", String(tab === "products"));
  tabOrdersBtn?.setAttribute("aria-selected", String(tab === "orders"));
  tabQuestionsBtn?.setAttribute("aria-selected", String(tab === "questions"));
  tabStoriesBtn?.setAttribute("aria-selected", String(tab === "stories"));
  tabQrBtn?.setAttribute("aria-selected", String(tab === "qr"));
  tabPromotionsBtn?.setAttribute("aria-selected", String(tab === "promotions"));
  tabAnalyticsBtn?.setAttribute("aria-selected", String(tab === "analytics"));
  tabDemandsBtn?.setAttribute("aria-selected", String(tab === "demands"));
  tabRepairBtn?.setAttribute("aria-selected", String(tab === "repair"));

  sectionProducts.hidden = tab !== "products";
  sectionOrders.hidden = tab !== "orders";
  sectionQuestions.hidden = tab !== "questions";
  if (sectionStories) sectionStories.hidden = tab !== "stories";
  if (sectionQr) sectionQr.hidden = tab !== "qr";
  if (sectionPromotions) sectionPromotions.hidden = tab !== "promotions";
  if (sectionAnalytics) sectionAnalytics.hidden = tab !== "analytics";
  if (sectionDemands) sectionDemands.hidden = tab !== "demands";
  if (sectionRepair) sectionRepair.hidden = tab !== "repair";

  if (tab === "products") loadProducts();
  else if (tab === "orders") loadOrders();
  else if (tab === "stories") loadStories();
  else if (tab === "promotions") loadPromotions();
  else if (tab === "analytics") loadBiAnalytics();
  else if (tab === "demands") loadNearbyDemands();
  else if (tab === "repair") loadRepairPanel();
  else if (tab === "qr" && qrPosterRoot) {
    renderQrPosterCard(qrPosterRoot, {
      slug: currentStore?.slug,
      qrVitrinScans: lastAnalytics?.qr_vitrin_scans ?? 0,
      qrArkaRafScans: lastAnalytics?.qr_arka_raf_scans ?? 0,
    });
  } else loadQuestions();
}

npImageInput?.addEventListener("change", () => {
  const file = npImageInput.files?.[0];
  if (!file) {
    npPreviewWrap.hidden = true;
    return;
  }
  npPreviewImg.src = URL.createObjectURL(file);
  npPreviewWrap.hidden = false;
});

npForm?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const submitBtn = document.getElementById("np-submit-btn");
  submitBtn.disabled = true;
  submitBtn.textContent = "Kaydediliyor...";
  try {
    const product = await createProduct({
      name: document.getElementById("np-name").value.trim(),
      category_id: Number(npCategory.value),
      price: Number(document.getElementById("np-price").value),
      stock_quantity: Number(document.getElementById("np-stock").value),
      visibility_status: document.getElementById("np-visibility").value,
    });
    const file = npImageInput?.files?.[0];
    if (file && product?.id) {
      await uploadProductImage(product.id, { file, altText: product.name, isCover: true });
    }
    showToast("Ürün başarıyla eklendi.", { type: "success" });
    npForm.reset();
    npPreviewWrap.hidden = true;
    loadProducts();
    loadAnalytics();
  } catch (err) {
    showToast(err.message || "Ürün eklenemedi.", { type: "danger" });
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Ürünü Kaydet";
  }
});

createStoreForm?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("cs-submit-btn");
  btn.disabled = true;
  try {
    const store = await createStore({
      name: document.getElementById("cs-name").value.trim(),
      tagline: document.getElementById("cs-tagline").value.trim() || null,
      city: document.getElementById("cs-city").value.trim(),
      district: document.getElementById("cs-district").value.trim(),
      neighborhood: document.getElementById("cs-neighborhood").value.trim(),
      working_hours: document.getElementById("cs-hours").value.trim() || null,
      address: document.getElementById("cs-address").value.trim(),
      offers_pickup: Boolean(document.getElementById("cs-pickup").checked),
      offers_local_delivery: Boolean(document.getElementById("cs-delivery").checked),
    });
    currentStore = store;
    createStoreSection.hidden = true;
    dashboardBody.hidden = false;
    renderStoreHeaderControls(store);
    showToast("Mağaza başvurunuz oluşturuldu!", { type: "success" });
    setTab("products");
    loadAnalytics();
  } catch (err) {
    showToast(err.message || "Mağaza oluşturulamadı.", { type: "danger" });
    btn.disabled = false;
  }
});

createCouponForm?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("cp-submit-btn");
  btn.disabled = true;
  try {
    const days = Math.max(1, Number(document.getElementById("cp-days").value || 14));
    const startsAt = new Date();
    const expiresAt = new Date(startsAt.getTime() + days * 24 * 60 * 60 * 1000);
    const usageRaw = document.getElementById("cp-usage-limit").value;
    await createMerchantCoupon({
      code: document.getElementById("cp-code").value.trim().toUpperCase(),
      title: document.getElementById("cp-title").value.trim() || null,
      discount_type: document.getElementById("cp-type").value,
      discount_value: Number(document.getElementById("cp-value").value),
      min_cart_amount: Number(document.getElementById("cp-min-cart").value || 0),
      usage_limit: usageRaw ? Number(usageRaw) : null,
      per_user_limit: Number(document.getElementById("cp-per-user").value || 1),
      starts_at: startsAt.toISOString(),
      expires_at: expiresAt.toISOString(),
    });
    showToast("Sadakat kuponu başarıyla yayınlandı!", { type: "success" });
    createCouponForm.reset();
    loadPromotions();
  } catch (err) {
    showToast(err.message || "Kupon oluşturulamadı.", { type: "danger" });
  } finally {
    btn.disabled = false;
  }
});

createBundleForm?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const checked = Array.from(
    document.querySelectorAll('input[name="bd-products"]:checked')
  ).map((el) => ({ product_id: Number(el.value), quantity: 1 }));
  if (checked.length < 2 || checked.length > 4) {
    showToast("Fırsat paketi için en az 2, en fazla 4 ürün seçmelisiniz.", { type: "warning" });
    return;
  }
  const btn = document.getElementById("bd-submit-btn");
  btn.disabled = true;
  try {
    await createMerchantBundle({
      title: document.getElementById("bd-title").value.trim(),
      description: document.getElementById("bd-desc").value.trim() || null,
      bundle_price: Number(document.getElementById("bd-price").value),
      items: checked,
    });
    showToast("Arka Raf Fırsat Paketi oluşturuldu!", { type: "success" });
    createBundleForm.reset();
    loadPromotions();
  } catch (err) {
    showToast(err.message || "Fırsat paketi oluşturulamadı.", { type: "danger" });
  } finally {
    btn.disabled = false;
  }
});

tabProductsBtn?.addEventListener("click", () => setTab("products"));
tabOrdersBtn?.addEventListener("click", () => setTab("orders"));
tabQuestionsBtn?.addEventListener("click", () => setTab("questions"));
tabStoriesBtn?.addEventListener("click", () => setTab("stories"));
tabQrBtn?.addEventListener("click", () => setTab("qr"));
tabPromotionsBtn?.addEventListener("click", () => setTab("promotions"));
tabAnalyticsBtn?.addEventListener("click", () => setTab("analytics"));

document.querySelectorAll(".an-preset-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const preset = btn.getAttribute("data-preset");
    if (preset && preset !== "custom") {
      applyDatePreset(preset);
      insightsPage = 1;
      loadBiAnalytics();
    }
  });
});

anApplyRangeBtn?.addEventListener("click", () => {
  insightsPage = 1;
  loadBiAnalytics();
});

anInsightFilter?.addEventListener("change", () => {
  insightsPage = 1;
  loadBiAnalytics();
});

anExportOrdersBtn?.addEventListener("click", async () => {
  anExportOrdersBtn.disabled = true;
  const prevText = anExportOrdersBtn.textContent;
  anExportOrdersBtn.textContent = "Hazırlanıyor...";
  try {
    const filename = await downloadMerchantCsvReport({
      type: "orders",
      start_date: anStartInput?.value || undefined,
      end_date: anEndInput?.value || undefined,
    });
    showToast(`Sipariş raporu indirildi: ${filename}`, { type: "success" });
  } catch (err) {
    showToast(err.message || "Sipariş CSV raporu indirilemedi.", { type: "danger" });
  } finally {
    anExportOrdersBtn.disabled = false;
    anExportOrdersBtn.textContent = prevText;
  }
});

anExportInventoryBtn?.addEventListener("click", async () => {
  anExportInventoryBtn.disabled = true;
  const prevText = anExportInventoryBtn.textContent;
  anExportInventoryBtn.textContent = "Hazırlanıyor...";
  try {
    const filename = await downloadMerchantCsvReport({ type: "inventory" });
    showToast(`Envanter raporu indirildi: ${filename}`, { type: "success" });
  } catch (err) {
    showToast(err.message || "Envanter CSV raporu indirilemedi.", { type: "danger" });
  } finally {
    anExportInventoryBtn.disabled = false;
    anExportInventoryBtn.textContent = prevText;
  }
});

anPrintPdfBtn?.addEventListener("click", () => {
  window.print();
});
tabDemandsBtn?.addEventListener("click", () => setTab("demands"));
demandsNeighborhoodOnly?.addEventListener("change", () => {
  demandsPage = 1;
  loadNearbyDemands();
});

requireRoleGuard(["esnaf"]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "merchant" });

  try {
    const cats = await listCategories({ view: "flat" });
    const mrCategory = document.getElementById("mr-category");
    for (const c of cats || []) {
      npCategory.appendChild(createEl("option", { text: c.name, attrs: { value: String(c.id) } }));
      if (mrCategory) {
        mrCategory.appendChild(createEl("option", { text: c.name, attrs: { value: String(c.id) } }));
      }
    }
  } catch {
    // ignore
  }

  try {
    const store = await getMyStore();
    currentStore = store;
    createStoreSection.hidden = true;
    dashboardBody.hidden = false;
    renderStoreHeaderControls(store);
    loadAnalytics();
    const initialTab = new URLSearchParams(window.location.search).get("tab");
    if (initialTab === "demands" || initialTab === "orders" || initialTab === "questions") {
      setTab(initialTab);
    } else {
      setTab("products");
    }
    loadMerchantImpactAndRepairs();
    setTab("products");
  } catch {
    createStoreSection.hidden = false;
    dashboardBody.hidden = true;
  }
});

async function loadMerchantImpactAndRepairs() {
  const impactEl = document.getElementById("mp-impact-section");
  const servicesEl = document.getElementById("mp-repair-services-list");
  const apptsEl = document.getElementById("mp-repair-appointments-list");

  try {
    const impactRes = await getMerchantImpact();
    if (impactRes?.data && impactEl) {
      renderMerchantImpactCard(impactEl, impactRes.data);
    }
  } catch {
    // ignore
  }

  if (servicesEl) {
    clearElement(servicesEl);
    try {
      const res = await listMerchantRepairServices({ page: 1, limit: 20 });
      const items = res.items || [];
      if (items.length === 0) {
        renderEmptyState(servicesEl, {
          title: "Henüz tamir hizmeti tanımlamadınız",
          description: "Yukarıdaki formu kullanarak ilk tamir veya bakım hizmetinizi ekleyin.",
        });
      } else {
        for (const svc of items) {
          const card = createEl("article", { className: "card stack" });
          card.appendChild(
            createEl("div", {
              className: "row-between",
              children: [
                createEl("strong", { text: svc.title }),
                createEl("span", {
                  className: "badge badge-arka-raf",
                  text: `${svc.estimated_min_price}–${svc.estimated_max_price} TL`,
                }),
              ],
            })
          );
          card.appendChild(
            createEl("p", {
              className: "text-muted",
              text: `${svc.category_name} · Tahmini ${svc.turnaround_days} gün`,
              attrs: { style: "margin:0" },
            })
          );
          const delBtn = createEl("button", {
            className: "btn btn-outline btn-sm",
            text: "Hizmeti Kaldır",
            attrs: { type: "button" },
          });
          delBtn.addEventListener("click", async () => {
            try {
              await deleteMerchantRepairService(svc.id);
              showToast("Tamir hizmeti kaldırıldı.", { type: "info" });
              loadMerchantImpactAndRepairs();
            } catch (err) {
              showToast(err.message || "Hizmet silinemedi.", { type: "danger" });
            }
          });
          card.appendChild(delBtn);
          servicesEl.appendChild(card);
        }
      }
    } catch {
      // ignore
    }
  }

  if (apptsEl) {
    clearElement(apptsEl);
    try {
      const res = await listMerchantRepairAppointments({ page: 1, limit: 20 });
      const items = res.items || [];
      if (items.length === 0) {
        renderEmptyState(apptsEl, {
          title: "Gelen tamir randevusu yok",
          description: "Müşteriler randevu talep ettiğinde burada onaylayıp yönetebilirsiniz.",
        });
      } else {
        for (const appt of items) {
          const card = createEl("article", { className: "card stack" });
          card.appendChild(
            createEl("div", {
              className: "row-between",
              children: [
                createEl("strong", { text: `${appt.service_title} — ${appt.customer_name}` }),
                createEl("span", { className: "badge badge-info", text: appt.status_label }),
              ],
            })
          );
          card.appendChild(createEl("p", { text: appt.item_description, attrs: { style: "margin:0" } }));
          card.appendChild(
            createEl("p", {
              className: "text-muted",
              text: `Tarih: ${appt.preferred_date}`,
              attrs: { style: "margin:0" },
            })
          );

          if (appt.status === "talep_edildi" || appt.status === "onaylandi") {
            const btnRow = createEl("div", { className: "row-gap" });
            if (appt.status === "talep_edildi") {
              const approveBtn = createEl("button", {
                className: "btn btn-outline btn-sm",
                text: "Onayla",
                attrs: { type: "button" },
              });
              approveBtn.addEventListener("click", async () => {
                try {
                  await updateRepairAppointmentStatus(appt.id, { status: "onaylandi" });
                  showToast("Randevu onaylandı.", { type: "success" });
                  loadMerchantImpactAndRepairs();
                } catch (err) {
                  showToast(err.message || "İşlem başarısız.", { type: "danger" });
                }
              });
              btnRow.appendChild(approveBtn);
            }
            const doneBtn = createEl("button", {
              className: "btn btn-primary btn-sm",
              text: "Tamamlandı İşaretle",
              attrs: { type: "button" },
            });
            doneBtn.addEventListener("click", async () => {
              try {
                await updateRepairAppointmentStatus(appt.id, { status: "tamamlandi" });
                showToast("Tamir işlemi tamamlandı olarak kaydedildi.", { type: "success" });
                loadMerchantImpactAndRepairs();
              } catch (err) {
                showToast(err.message || "İşlem başarısız.", { type: "danger" });
              }
            });
            btnRow.appendChild(doneBtn);
            card.appendChild(btnRow);
          }
          apptsEl.appendChild(card);
        }
      }
    } catch {
      // ignore
    }
  }
}

document.getElementById("mp-repair-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("mr-submit-btn");
  btn.disabled = true;
  try {
    await createMerchantRepairService({
      title: document.getElementById("mr-title").value.trim(),
      category_id: Number(document.getElementById("mr-category").value),
      turnaround_days: Number(document.getElementById("mr-days").value),
      estimated_min_price: Number(document.getElementById("mr-min-price").value),
      estimated_max_price: Number(document.getElementById("mr-max-price").value),
      description: document.getElementById("mr-desc").value.trim() || null,
      is_active: true,
    });
    showToast("Tamir hizmetiniz yerel rehbere eklendi.", { type: "success" });
    e.target.reset();
    await loadMerchantImpactAndRepairs();
  } catch (err) {
    showToast(err.message || "Tamir hizmeti eklenemedi.", { type: "danger" });
  } finally {
    btn.disabled = false;
  }
});
