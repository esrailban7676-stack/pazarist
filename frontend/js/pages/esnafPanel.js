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
  listCategories,
  listMyLowStockProducts,
  listMyProducts,
} from "../api/catalog.js";
import {
  answerMerchantQuestion,
  listMerchantOrders,
  listMerchantQuestions,
  updateMerchantOrderStatus,
} from "../api/engagement.js";
import {
  createStore,
  getMyStore,
  getMyStoreAnalytics,
  getMyStoreSales,
  updateMyStore,
  updateMyStoreVisibility,
} from "../api/stores.js";
import { renderEmptyState } from "../components/emptyState.js";
import { showCampaigns, showRepairs, showReport, showStories } from "../components/merchantExtras.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createProductMedia } from "../components/productCard.js";
import { openProductForm } from "../components/productForm.js";
import { renderSales } from "../components/salesChart.js";
import { createShopFigure } from "../components/shopFigure.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { renderStoreForm } from "../components/storeForm.js";
import { showToast } from "../components/toast.js";
import { formatHours } from "../utils/storeHours.js";
import { resolveStoreCategory, themeForCategory } from "../utils/storeThemes.js";

const formSection = document.getElementById("merchant-form-section");
const formHeading = document.getElementById("merchant-form-heading");
const formBox = document.getElementById("merchant-form");
const dashboardBody = document.getElementById("merchant-dashboard-body");
const headEl = document.getElementById("merchant-head");
const verificationAlert = document.getElementById("merchant-verification-alert");
const addProductBtn = document.getElementById("mp-add-product");

const tabProductsBtn = document.getElementById("mp-tab-products");
const tabOrdersBtn = document.getElementById("mp-tab-orders");
const tabQuestionsBtn = document.getElementById("mp-tab-questions");

const sectionProducts = document.getElementById("mp-section-products");
const sectionOrders = document.getElementById("mp-section-orders");
const sectionQuestions = document.getElementById("mp-section-questions");

const productsListEl = document.getElementById("mp-products-list");
const productsPaginationEl = document.getElementById("mp-products-pagination");
const ordersListEl = document.getElementById("mp-orders-list");
const ordersPaginationEl = document.getElementById("mp-orders-pagination");
const questionsListEl = document.getElementById("mp-questions-list");
const questionsPaginationEl = document.getElementById("mp-questions-pagination");

let productsPage = 1;
let ordersPage = 1;
let questionsPage = 1;
let currentStore = null;
let categories = [];

async function loadAnalytics() {
  try {
    const [an, lowRes] = await Promise.all([
      getMyStoreAnalytics(),
      listMyLowStockProducts({ limit: 5 }),
    ]);
    const show = (id, value) => {
      document.getElementById(id).textContent = String(value ?? 0);
    };
    show("an-orders", an.pending_orders);
    show("an-views", an.view_count);
    show("an-followers", an.follower_count);
    show("an-low-stock", lowRes?.pagination?.total_items);
  } catch {
    // Özet kutuları yüklenemezse panelin geri kalanı çalışmaya devam eder
  }
}

const VERIFICATION_NOTES = {
  beklemede: ["alert alert-warning", () => "Dükkânın yönetici onayı bekliyor. Bu arada ürünlerini ekleyebilirsin, onaydan sonra herkes görür."],
  reddedildi: ["alert alert-danger", (s) => `Başvurun onaylanmadı: ${s.rejection_reason || "bilgilerini kontrol et."} Dükkânını düzenleyip kaydedersen yeniden incelenir.`],
};

function renderHead(store) {
  currentStore = store;
  const slug = resolveStoreCategory(store);
  const approved = store.verification_status === "onaylandi";
  const live = approved && store.is_published;
  headEl.style.setProperty("--shop-soft", themeForCategory(slug).soft);

  const editBtn = createEl("button", { className: "btn", text: "Dükkânımı düzenle", attrs: { type: "button" } });
  editBtn.addEventListener("click", () => showStoreForm(currentStore));
  const link = (text, href) => createEl("a", { className: "btn btn-outline", text, attrs: { href } });
  const toggleBtn = createEl("button", {
    className: "btn btn-outline",
    text: store.is_published ? "Geçici olarak kapat" : "Yeniden yayınla",
    attrs: { type: "button" },
  });
  toggleBtn.addEventListener("click", async () => {
    toggleBtn.disabled = true;
    try {
      const updated = await updateMyStoreVisibility(!store.is_published);
      showToast(updated.is_published ? "Dükkânın yayında." : "Dükkânın geçici olarak kapandı.", { type: "success" });
      renderHead(updated);
    } catch (err) {
      showToast(err.message || "Değiştirilemedi.", { type: "danger" });
      toggleBtn.disabled = false;
    }
  });

  headEl.replaceChildren(
    createShopFigure({ name: store.name, categorySlug: slug, open: !approved || store.is_published }),
    createEl("div", {
      className: "shop-head-copy",
      children: [
        createEl("h1", { text: store.name }),
        createEl("p", { text: [store.neighborhood, store.district, store.city].join(", ") }),
        formatHours(store) ? createEl("p", { text: formatHours(store) }) : null,
        createEl("div", {
          className: "cluster",
          children: [
            editBtn,
            live ? link("Müşteri gibi gör", `./magaza.html?slug=${encodeURIComponent(store.slug)}`) : null,
            live ? link("Mahalle ne arıyor?", "./var-mi.html") : null,
            live ? link("QR afişim", `./afis.html?slug=${encodeURIComponent(store.slug)}`) : null,
            approved ? toggleBtn : null,
          ],
        }),
      ],
    })
  );
  const note = VERIFICATION_NOTES[store.verification_status];
  verificationAlert.hidden = !note;
  if (note) {
    verificationAlert.className = note[0];
    verificationAlert.textContent = note[1](store);
  }
}

function showDashboard(store) {
  renderHead(store);
  formSection.hidden = true;
  dashboardBody.hidden = false;
  loadAnalytics();
  setTab(wantedTab());
}

function showStoreForm(store = null) {
  formHeading.textContent = store ? "Dükkânını düzenle" : "Dükkânını kuralım";
  dashboardBody.hidden = true;
  formSection.hidden = false;
  renderStoreForm(formBox, {
    categories,
    store,
    onCancel: store ? () => showDashboard(store) : undefined,
    onSubmit: async (values) => {
      const saved = store ? await updateMyStore(values) : await createStore(values);
      showToast(store ? "Dükkânın güncellendi." : "Dükkânın kuruldu, onaya gönderildi!", { type: "success" });
      showDashboard(saved);
      window.scrollTo(0, 0);
    },
  });
  window.scrollTo(0, 0);
}

function editProduct(product = null) {
  openProductForm({
    product,
    categories,
    defaultCategoryId: currentStore?.primary_category?.id,
    onSaved: () => {
      loadProducts();
      loadAnalytics();
    },
  });
}

const PLACE_LABELS = { vitrin: "Vitrinde", arka_raf: "Arka rafta", taslak: "Gizli", pasif: "Kapalı" };

function createProductRow(product) {
  const media = createEl("div", { className: "product-row-media", children: [createProductMedia(product)] });
  media.style.setProperty("--shop-soft", themeForCategory(product.category?.slug).soft);
  const editBtn = createEl("button", {
    className: "btn btn-outline",
    text: "Düzenle",
    attrs: { type: "button", "aria-label": `${product.name} ürününü düzenle` },
  });
  editBtn.addEventListener("click", () => editProduct(product));
  const stock = Number(product.stock_quantity);
  return createEl("article", {
    className: "product-row",
    children: [
      media,
      createEl("div", {
        className: "product-row-name",
        children: [
          createEl("strong", { text: product.name }),
          createEl("span", { text: PLACE_LABELS[product.visibility_status] || product.visibility_status }),
        ],
      }),
      createEl("strong", { text: formatCurrency(product.price) }),
      createEl("span", {
        className: `badge ${stock === 0 ? "badge-danger" : product.is_low_stock ? "badge-warning" : "badge-success"}`,
        text: stock === 0 ? "Tükendi" : `${stock} adet`,
      }),
      editBtn,
    ],
  });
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
        title: "Rafların boş",
        description: "İlk ürününü ekle, dükkânın canlansın.",
        actionLabel: "İlk ürünümü ekle",
        onAction: () => editProduct(),
      });
      return;
    }

    productsListEl.append(...items.map(createProductRow));

    renderPagination(productsPaginationEl, res.pagination, (nextPage) => {
      productsPage = nextPage;
      loadProducts();
    });
  } catch (err) {
    showToast(err.message || "Ürünler yüklenemedi.", { type: "danger" });
  }
}

/** Bir sonraki sipariş adımının düğmesi. */
const NEXT_ACTIONS = {
  onaylandi: ["Siparişi onayla", ""],
  hazirlaniyor: ["Hazırlamaya başla", ""],
  teslime_hazir: ["Hazır, haber ver", ""],
  tamamlandi: ["Teslim ettim", ""],
  iptal: ["İptal et", "btn-ghost"],
};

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
        description: "Müşteriler sipariş verdikçe burada görünür.",
      });
      return;
    }

    for (const order of items) {
      const actions = createEl("div", { className: "cluster" });
      for (const next of order.allowed_next_statuses || []) {
        const [label, look] = NEXT_ACTIONS[next] || [next, "btn-outline"];
        const button = createEl("button", { className: `btn ${look}`, text: label, attrs: { type: "button" } });
        button.addEventListener("click", async () => {
          actions.querySelectorAll("button").forEach((b) => {
            b.disabled = true;
          });
          try {
            const res = await updateMerchantOrderStatus(order.id, next);
            showToast("Sipariş güncellendi.", { type: "success" });
          } catch (err) {
            showToast(err.message || "Sipariş güncellenemedi.", { type: "danger" });
          }
          loadOrders();
          loadAnalytics();
        });
        actions.appendChild(button);
      }

      ordersListEl.appendChild(
        createEl("article", {
          className: "card stack",
          children: [
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [
                createEl("strong", {
                  text: `Sipariş #${order.id}, ${order.customer_name}: ${formatCurrency(order.total_amount)}`,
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
            createEl("p", {
              text: (order.items || []).map((i) => `${i.product_name_snapshot} × ${i.quantity}`).join(", "),
              attrs: { style: "margin:0" },
            }),
            order.delivery_address
              ? createEl("p", { className: "meta-text", text: `Teslimat adresi: ${order.delivery_address}` })
              : null,
            order.payment_method_label
              ? createEl("p", { className: "meta-text", text: `Ödeme: ${order.payment_method_label}` })
              : null,
            order.customer_note
              ? createEl("p", { className: "meta-text", text: `Müşteri notu: ${order.customer_note}` })
              : null,
            actions.childElementCount ? actions : null,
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
        description: "Müşteriler ürünlerini sorunca burada yanıtlarsın.",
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
            text: `Yanıtın: ${q.answer_text} (${q.is_public ? "Herkese Açık" : "Gizli"})`,
          })
        );
      } else {
        const answerInput = createEl("textarea", {
          className: "textarea",
          attrs: { placeholder: "Yanıtını yaz", minlength: 5 },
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
            showToast("Yanıtın müşteriye ulaştı.", { type: "success" });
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

const sectionSales = document.getElementById("mp-section-sales");

async function loadSales() {
  renderSkeletonCards(sectionSales, { count: 2, withMedia: false });
  try {
    const chart = createEl("div");
    const report = createEl("div", { className: "stack" });
    renderSales(chart, await getMyStoreSales());
    sectionSales.replaceChildren(chart, report);
    showReport(report, { storeName: currentStore?.name });
  } catch (err) {
    renderEmptyState(sectionSales, {
      title: "Satışlar yüklenemedi",
      description: err.message || "Biraz sonra tekrar dene.",
      actionLabel: "Tekrar dene",
      onAction: loadSales,
    });
  }
}

const extraTab = (id, show) => {
  const section = document.getElementById(`mp-section-${id}`);
  return [document.getElementById(`mp-tab-${id}`), section, () => show(section)];
};

const TABS = {
  urunler: [tabProductsBtn, sectionProducts, loadProducts],
  siparisler: [tabOrdersBtn, sectionOrders, loadOrders],
  sorular: [tabQuestionsBtn, sectionQuestions, loadQuestions],
  satislar: [document.getElementById("mp-tab-sales"), sectionSales, loadSales],
  kampanyalar: extraTab("campaigns", showCampaigns),
  tamir: extraTab("repairs", (box) => showRepairs(box, { categories, defaultCategoryId: currentStore?.primary_category?.id })),
  hikaye: extraTab("stories", showStories),
};

function setTab(name) {
  for (const [key, [btn, section]] of Object.entries(TABS)) {
    btn.setAttribute("aria-selected", String(key === name));
    section.hidden = key !== name;
  }
  history.replaceState(null, "", `?sekme=${name}`);
  TABS[name][2]();
}

/** Bildirimden gelen bağlantı doğrudan ilgili sekmeyi açar. */
function wantedTab() {
  const wanted = new URLSearchParams(window.location.search).get("sekme") || "";
  return Object.hasOwn(TABS, wanted) ? wanted : "urunler";
}

addProductBtn.addEventListener("click", () => editProduct());
for (const [name, [btn]] of Object.entries(TABS)) btn.addEventListener("click", () => setTab(name));

requireRoleGuard(["esnaf"]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "merchant" });
  try {
    categories = ((await listCategories({ view: "flat" })) || []).filter((c) => c.parent_id == null);
  } catch (err) {
    showToast(err.message || "Kategoriler yüklenemedi.", { type: "danger" });
  }
  try {
    showDashboard(await getMyStore());
  } catch (err) {
    if (err.status === 404) {
      showStoreForm();
      return;
    }
    formSection.hidden = false;
    formHeading.textContent = "Dükkânın yüklenemedi";
    renderEmptyState(formBox, {
      title: "Bağlantı kurulamadı",
      description: err.message || "Lütfen tekrar dene.",
      actionLabel: "Tekrar dene",
      onAction: () => window.location.reload(),
    });
  }
});
