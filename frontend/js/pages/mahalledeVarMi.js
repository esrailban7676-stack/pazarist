/**
 * Pazarist "Mahallede Var mı?" Müşteri İhtiyaç Panosu ve Teklif Karşılaştırma Denetleyicisi
 */
import {
  clearElement,
  createEl,
  formatCurrency,
  formatDateTime,
} from "../api/client.js";
import { listCategories } from "../api/catalog.js";
import {
  acceptDemandOffer,
  closeDemand,
  createDemand,
  listDemandOffers,
  listMyDemands,
} from "../api/demands.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const authNoticeEl = document.getElementById("demand-auth-notice");
const workspaceEl = document.getElementById("demand-workspace");
const myDemandsSection = document.getElementById("my-demands-section");

const stepLabelEl = document.getElementById("demand-step-label");
const stepPanels = [
  document.getElementById("demand-step-1"),
  document.getElementById("demand-step-2"),
  document.getElementById("demand-step-3"),
];
const stepPills = [
  document.getElementById("step-pill-1"),
  document.getElementById("step-pill-2"),
  document.getElementById("step-pill-3"),
];

const formEl = document.getElementById("demand-create-form");
const titleInput = document.getElementById("dm-title");
const categorySelect = document.getElementById("dm-category");
const descInput = document.getElementById("dm-description");
const cityInput = document.getElementById("dm-city");
const districtInput = document.getElementById("dm-district");
const neighborhoodInput = document.getElementById("dm-neighborhood");
const budgetInput = document.getElementById("dm-budget");
const urgencySelect = document.getElementById("dm-urgency");
const summaryBox = document.getElementById("dm-summary-box");

const demandsListEl = document.getElementById("my-demands-list");
const demandsPaginationEl = document.getElementById("my-demands-pagination");
const demandsStatusFilter = document.getElementById("my-demands-status-filter");

const offersSubtitleEl = document.getElementById("offers-panel-subtitle");
const offersSortSelect = document.getElementById("offers-sort-select");
const offersListEl = document.getElementById("offers-compare-list");
const offersPaginationEl = document.getElementById("offers-compare-pagination");

const STATUS_LABELS = Object.freeze({
  acik: { text: "Açık", className: "badge badge-vitrin" },
  karsilandi: { text: "Karşılandı", className: "badge badge-success" },
  kapali: { text: "Kapatıldı", className: "badge badge-muted" },
  suresi_doldu: { text: "Süresi Doldu", className: "badge badge-danger" },
});

const OFFER_STATUS_LABELS = Object.freeze({
  beklemede: { text: "Değerlendirmede", className: "badge badge-arka-raf" },
  kabul_edildi: { text: "Onaylandı", className: "badge badge-success" },
  reddedildi: { text: "Seçilmedi", className: "badge badge-muted" },
});

let currentStep = 1;
let demandsPage = 1;
let selectedDemand = null;
let offersPage = 1;
let loadedOffers = [];

function goToStep(step) {
  currentStep = step;
  const labels = [
    "Adım 1 / 3 — Ürün ve Kategori",
    "Adım 2 / 3 — Konum",
    "Adım 3 / 3 — Bütçe ve Aciliyet",
  ];
  if (stepLabelEl) {
    stepLabelEl.textContent = labels[step - 1];
  }
  stepPanels.forEach((panel, idx) => {
    if (panel) panel.hidden = idx + 1 !== step;
  });
  stepPills.forEach((pill, idx) => {
    if (!pill) return;
    pill.className = idx + 1 === step ? "badge badge-vitrin" : "badge badge-muted";
  });
  if (step === 3 && summaryBox) {
    const catText = categorySelect?.selectedOptions?.[0]?.textContent || "Seçili kategori";
    const urgencyText = urgencySelect?.value === "bugun_lazim" ? "Bugün Lazım" : "Normal";
    summaryBox.textContent =
      `Talep Özeti: "${titleInput.value.trim()}" (${catText}) — ` +
      `${neighborhoodInput.value.trim()}, ${districtInput.value.trim()} / ${cityInput.value.trim()} — ` +
      `Aciliyet: ${urgencyText}`;
  }
}

function validateStep1() {
  if (titleInput.value.trim().length < 5) {
    showToast("Lütfen en az 5 karakterlik bir ürün başlığı girin.", { type: "warning" });
    titleInput.focus();
    return false;
  }
  if (!categorySelect.value) {
    showToast("Lütfen bir kategori seçin.", { type: "warning" });
    categorySelect.focus();
    return false;
  }
  if (descInput.value.trim().length < 10) {
    showToast("Lütfen en az 10 karakterlik ihtiyaç açıklaması yazın.", { type: "warning" });
    descInput.focus();
    return false;
  }
  return true;
}

function validateStep2() {
  if (
    cityInput.value.trim().length < 2 ||
    districtInput.value.trim().length < 2 ||
    neighborhoodInput.value.trim().length < 2
  ) {
    showToast("Lütfen il, ilçe ve mahalle bilgilerini eksiksiz girin.", { type: "warning" });
    return false;
  }
  return true;
}

async function loadCategories() {
  try {
    const cats = await listCategories({ limit: 50 });
    clearElement(categorySelect);
    categorySelect.appendChild(createEl("option", { text: "Kategori seçin...", attrs: { value: "" } }));
    for (const c of cats) {
      categorySelect.appendChild(
        createEl("option", { text: c.name, attrs: { value: String(c.id) } })
      );
    }
  } catch {
    showToast("Kategoriler yüklenemedi.", { type: "error" });
  }
}

function sortOffers(items) {
  const mode = offersSortSelect?.value || "price";
  const copy = [...items];
  if (mode === "ready") {
    copy.sort((a, b) => a.pickup_ready_minutes - b.pickup_ready_minutes);
  } else if (mode === "neighborhood") {
    copy.sort((a, b) => {
      if (a.same_neighborhood !== b.same_neighborhood) {
        return a.same_neighborhood ? -1 : 1;
      }
      return Number(a.offered_price) - Number(b.offered_price);
    });
  } else {
    copy.sort((a, b) => Number(a.offered_price) - Number(b.offered_price));
  }
  return copy;
}

function renderOffersComparison() {
  clearElement(offersListEl);
  if (!selectedDemand) {
    renderEmptyState(offersListEl, {
      title: "Henüz talep seçilmedi",
      message: "Sol alttaki taleplerinizden birine tıklayarak gelen esnaf tekliflerini karşılaştırabilirsiniz.",
    });
    return;
  }

  const sorted = sortOffers(loadedOffers);
  if (!sorted.length) {
    renderEmptyState(offersListEl, {
      title: "Henüz teklif gelmedi",
      message: "Bölgenizdeki doğrulanmış esnaflar talebinizi inceliyor. Yeni teklif geldiğinde bildirim alacaksınız.",
    });
    return;
  }

  for (const offer of sorted) {
    const statusMeta = OFFER_STATUS_LABELS[offer.status] || OFFER_STATUS_LABELS.beklemede;
    const distanceBadge = offer.same_neighborhood
      ? createEl("span", { className: "badge badge-vitrin", text: "Aynı Mahalle" })
      : createEl("span", {
          className: "badge badge-muted",
          text: `${offer.store_neighborhood} (${offer.store_district})`,
        });

    const card = createEl("article", {
      className: "card stack",
      children: [
        createEl("div", {
          className: "cluster",
          attrs: { style: "justify-content: space-between" },
          children: [
            createEl("strong", { text: offer.store_name }),
            createEl("div", {
              className: "cluster",
              children: [
                distanceBadge,
                createEl("span", { className: statusMeta.className, text: statusMeta.text }),
              ],
            }),
          ],
        }),
        createEl("div", {
          className: "cluster",
          attrs: { style: "justify-content: space-between" },
          children: [
            createEl("span", {
              className: "product-price",
              text: formatCurrency(offer.offered_price),
            }),
            createEl("span", {
              className: "meta-text",
              text: `Hazır olma: ${offer.pickup_ready_minutes} dk`,
            }),
          ],
        }),
      ],
    });

    if (offer.product_name) {
      card.appendChild(
        createEl("p", {
          className: "meta-text",
          text: `Bağlı Ürün: ${offer.product_name} (${offer.product_visibility === "arka_raf" ? "Arka Raf" : "Ana Vitrin"})`,
        })
      );
    }

    if (offer.note) {
      card.appendChild(createEl("p", { className: "meta-text", text: `Esnaf Notu: ${offer.note}` }));
    }

    const actionRow = createEl("div", { className: "cluster" });
    actionRow.appendChild(
      createEl("a", {
        className: "btn btn-secondary btn-sm",
        text: "Mağazayı İncele",
        attrs: { href: `./magaza.html?slug=${encodeURIComponent(offer.store_slug)}` },
      })
    );

    if (selectedDemand.status === "acik" && offer.status === "beklemede") {
      const acceptBtn = createEl("button", {
        className: "btn btn-sm",
        text: "Teklifi Onayla ve Vitrine Git",
        attrs: { type: "button" },
      });
      acceptBtn.addEventListener("click", async () => {
        acceptBtn.disabled = true;
        try {
          const accepted = await acceptDemandOffer(selectedDemand.id, offer.id);
          showToast("Teklif onaylandı! Mağaza vitrinine yönlendiriliyorsunuz.", {
            type: "success",
          });
          await Promise.all([loadMyDemands(), loadOffersForDemand(selectedDemand)]);
          if (accepted?.redirect_url) {
            window.location.href = accepted.redirect_url;
          }
        } catch (err) {
          showToast(err?.message || "Teklif onaylanamadı.", { type: "error" });
          acceptBtn.disabled = false;
        }
      });
      actionRow.appendChild(acceptBtn);
    }

    card.appendChild(actionRow);
    offersListEl.appendChild(card);
  }
}

async function loadOffersForDemand(demand) {
  selectedDemand = demand;
  if (offersSubtitleEl) {
    offersSubtitleEl.textContent = `"${demand.title}" talebine gelen teklifler`;
  }
  if (offersSortSelect) {
    offersSortSelect.hidden = false;
  }
  renderSkeletonCards(offersListEl, 2);
  clearElement(offersPaginationEl);

  try {
    const res = await listDemandOffers(demand.id, { page: offersPage, limit: 20 });
    loadedOffers = res.items || [];
    renderOffersComparison();
    renderPagination(offersPaginationEl, res.pagination, (p) => {
      offersPage = p;
      loadOffersForDemand(demand);
    });
  } catch (err) {
    clearElement(offersListEl);
    showToast(err?.message || "Teklifler yüklenemedi.", { type: "error" });
  }
}

async function loadMyDemands() {
  renderSkeletonCards(demandsListEl, 3);
  clearElement(demandsPaginationEl);

  try {
    const res = await listMyDemands({
      page: demandsPage,
      limit: 10,
      status: demandsStatusFilter?.value || "",
    });
    const items = res.items || [];
    clearElement(demandsListEl);

    if (!items.length) {
      renderEmptyState(demandsListEl, {
        title: "Henüz ihtiyaç talebiniz yok",
        message: "Yukarıdaki 3 adımlı formu kullanarak mahallenizdeki esnaflara ilk talebinizi gönderin.",
      });
      return;
    }

    for (const demand of items) {
      const statusMeta = STATUS_LABELS[demand.status] || STATUS_LABELS.acik;
      const urgencyBadge =
        demand.urgency === "bugun_lazim"
          ? createEl("span", { className: "badge badge-danger", text: "Bugün Lazım" })
          : createEl("span", { className: "badge badge-muted", text: "Normal" });

      const viewOffersBtn = createEl("button", {
        className: "btn btn-sm",
        text: `Teklifleri Gör (${demand.offer_count || 0})`,
        attrs: { type: "button" },
      });
      viewOffersBtn.addEventListener("click", () => {
        offersPage = 1;
        loadOffersForDemand(demand);
      });

      const actions = createEl("div", {
        className: "cluster",
        children: [viewOffersBtn],
      });

      if (demand.status === "acik") {
        const closeBtn = createEl("button", {
          className: "btn btn-secondary btn-sm",
          text: "Talebi Kapat",
          attrs: { type: "button" },
        });
        closeBtn.addEventListener("click", async () => {
          closeBtn.disabled = true;
          try {
            await closeDemand(demand.id);
            showToast("İhtiyaç talebiniz kapatıldı.", { type: "info" });
            await loadMyDemands();
          } catch (err) {
            showToast(err?.message || "Talep kapatılamadı.", { type: "error" });
            closeBtn.disabled = false;
          }
        });
        actions.appendChild(closeBtn);
      }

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
                children: [
                  urgencyBadge,
                  createEl("span", { className: statusMeta.className, text: statusMeta.text }),
                ],
              }),
            ],
          }),
          createEl("p", { className: "meta-text", text: demand.description }),
          createEl("div", {
            className: "cluster",
            attrs: { style: "justify-content: space-between" },
            children: [
              createEl("span", {
                className: "meta-text",
                text: `${demand.neighborhood}, ${demand.district} / ${demand.city} · Bütçe: ${formatCurrency(demand.max_budget)}`,
              }),
              createEl("span", {
                className: "meta-text",
                text: `Son geçerlilik: ${formatDateTime(demand.expires_at)}`,
              }),
            ],
          }),
          actions,
        ],
      });
      demandsListEl.appendChild(card);
    }

    renderPagination(demandsPaginationEl, res.pagination, (p) => {
      demandsPage = p;
      loadMyDemands();
    });
  } catch (err) {
    clearElement(demandsListEl);
    showToast(err?.message || "İhtiyaç talepleriniz yüklenemedi.", { type: "error" });
  }
}

function bindEvents() {
  document.getElementById("dm-next-1")?.addEventListener("click", () => {
    if (validateStep1()) goToStep(2);
  });
  document.getElementById("dm-prev-2")?.addEventListener("click", () => goToStep(1));
  document.getElementById("dm-next-2")?.addEventListener("click", () => {
    if (validateStep2()) goToStep(3);
  });
  document.getElementById("dm-prev-3")?.addEventListener("click", () => goToStep(2));

  offersSortSelect?.addEventListener("change", renderOffersComparison);
  demandsStatusFilter?.addEventListener("change", () => {
    demandsPage = 1;
    loadMyDemands();
  });

  formEl?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!validateStep1()) {
      goToStep(1);
      return;
    }
    if (!validateStep2()) {
      goToStep(2);
      return;
    }
    const budget = Number(budgetInput.value);
    if (!Number.isFinite(budget) || budget <= 0) {
      showToast("Lütfen 0'dan büyük geçerli bir bütçe girin.", { type: "warning" });
      budgetInput.focus();
      return;
    }

    const submitBtn = document.getElementById("dm-submit-btn");
    submitBtn.disabled = true;
    try {
      const created = await createDemand({
        title: titleInput.value.trim(),
        description: descInput.value.trim(),
        category_id: Number(categorySelect.value),
        city: cityInput.value.trim(),
        district: districtInput.value.trim(),
        neighborhood: neighborhoodInput.value.trim(),
        max_budget: budget.toFixed(2),
        urgency: urgencySelect.value,
      });
      showToast("İhtiyaç talebiniz yayınlandı ve yakındaki esnaflara bildirildi.", {
        type: "success",
      });
      formEl.reset();
      goToStep(1);
      await loadMyDemands();
      if (created) {
        offersPage = 1;
        await loadOffersForDemand(created);
      }
    } catch (err) {
      showToast(err?.message || "İhtiyaç talebi oluşturulamadı.", { type: "error" });
    } finally {
      submitBtn.disabled = false;
    }
  });
}

async function init() {
  const user = await initNavbar({ activePage: "demands" });
  if (!user || user.role !== "musteri") {
    if (authNoticeEl) {
      authNoticeEl.hidden = false;
      if (user && user.role === "esnaf") {
        authNoticeEl.textContent =
          "Esnaf hesabıyla giriş yaptınız. Mahalledeki müşteri taleplerine teklif vermek için Esnaf Paneli > Mahalle Talepleri sekmesini kullanabilirsiniz.";
      }
    }
    return;
  }

  if (workspaceEl) workspaceEl.hidden = false;
  if (myDemandsSection) myDemandsSection.hidden = false;

  bindEvents();
  goToStep(1);
  renderOffersComparison();
  await Promise.all([loadCategories(), loadMyDemands()]);

  const params = new URLSearchParams(window.location.search);
  const targetDemandId = Number(params.get("demand_id"));
  if (targetDemandId > 0) {
    try {
      const res = await listMyDemands({ page: 1, limit: 20 });
      const found = (res.items || []).find((item) => item.id === targetDemandId);
      if (found) {
        await loadOffersForDemand(found);
      }
    } catch {
      // ignore deep link error
    }
  }
}

init();
