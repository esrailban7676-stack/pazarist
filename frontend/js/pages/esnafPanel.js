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
  createStore,
  getMyStore,
  getMyStoreAnalytics,
  updateMyStoreVisibility,
} from "../api/stores.js";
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

const sectionProducts = document.getElementById("mp-section-products");
const sectionOrders = document.getElementById("mp-section-orders");
const sectionQuestions = document.getElementById("mp-section-questions");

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

let productsPage = 1;
let ordersPage = 1;
let questionsPage = 1;
let currentStore = null;

async function loadAnalytics() {
  try {
    const [an, lowRes] = await Promise.all([
      getMyStoreAnalytics(),
      listMyLowStockProducts({ limit: 5 }),
    ]);
    document.getElementById("an-views").textContent = String(an.view_count ?? 0);
    document.getElementById("an-products").textContent = `${an.vitrin_product_count ?? 0} / ${an.arka_raf_product_count ?? 0}`;
    document.getElementById("an-orders").textContent = String(an.pending_order_count ?? 0);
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

function setTab(tab) {
  tabProductsBtn?.setAttribute("aria-selected", String(tab === "products"));
  tabOrdersBtn?.setAttribute("aria-selected", String(tab === "orders"));
  tabQuestionsBtn?.setAttribute("aria-selected", String(tab === "questions"));

  sectionProducts.hidden = tab !== "products";
  sectionOrders.hidden = tab !== "orders";
  sectionQuestions.hidden = tab !== "questions";

  if (tab === "products") loadProducts();
  else if (tab === "orders") loadOrders();
  else loadQuestions();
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

tabProductsBtn?.addEventListener("click", () => setTab("products"));
tabOrdersBtn?.addEventListener("click", () => setTab("orders"));
tabQuestionsBtn?.addEventListener("click", () => setTab("questions"));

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
