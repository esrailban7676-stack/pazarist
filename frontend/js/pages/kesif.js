/**
 * Pazarist Konum Bazlı Keşif ve Ürün Arama Denetleyicisi
 * - En az 300 ms debounce + AbortController ile canlı arama
 */
import { clearElement, createEl } from "../api/client.js";
import { listCategories } from "../api/catalog.js";
import { addCartItem } from "../api/engagement.js";
import {
  createLiveProductSearcher,
  createLiveStoreDiscoverer,
  listCities,
  listDistricts,
  listNeighborhoods,
  removeFilterChip,
} from "../api/search.js";
import { renderCollectionStrip } from "../components/collectionStrip.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createProductCard } from "../components/productCard.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { createStoreCard } from "../components/storeCard.js";
import { showToast } from "../components/toast.js";

const tabProductsBtn = document.getElementById("tab-btn-products");
const tabStoresBtn = document.getElementById("tab-btn-stores");
const productOnlyFilters = document.getElementById("product-only-filters");

const qInput = document.getElementById("filter-q");
const citySelect = document.getElementById("filter-city");
const districtSelect = document.getElementById("filter-district");
const neighborhoodSelect = document.getElementById("filter-neighborhood");
const categorySelect = document.getElementById("filter-category");
const visibilitySelect = document.getElementById("filter-visibility");
const minPriceInput = document.getElementById("filter-min-price");
const maxPriceInput = document.getElementById("filter-max-price");
const sortSelect = document.getElementById("filter-sort");
const inStockCheckbox = document.getElementById("filter-in-stock");
const deliverySelect = document.getElementById("filter-delivery");
const resetBtn = document.getElementById("filter-reset-btn");

const activeChipsEl = document.getElementById("active-chips");
const resultsSummaryEl = document.getElementById("results-summary");
const resultsGrid = document.getElementById("results-grid");
const paginationEl = document.getElementById("results-pagination");
const collectionsGrid = document.getElementById("kesif-collections-grid");

const urlParams = new URLSearchParams(window.location.search);
let activeTab = urlParams.get("tab") === "stores" ? "stores" : "products";
let currentUser = null;

let state = {
  q: urlParams.get("q") || "",
  city: urlParams.get("city") || "",
  district: urlParams.get("district") || "",
  neighborhood: urlParams.get("neighborhood") || "",
  category_id: urlParams.get("category_id") || "",
  visibility: urlParams.get("visibility") || "all",
  min_price: urlParams.get("min_price") || "",
  max_price: urlParams.get("max_price") || "",
  sort: urlParams.get("sort") || "newest",
  in_stock_only: urlParams.get("in_stock_only") === "true",
  delivery_type: urlParams.get("delivery_type") || "",
  page: Number(urlParams.get("page")) || 1,
  limit: 12,
};

const productSearcher = createLiveProductSearcher({
  onLoading: (loading) => {
    if (loading && activeTab === "products") {
      renderSkeletonCards(resultsGrid, { count: 6, withMedia: true });
    }
  },
  onSuccess: (res) => {
    if (activeTab !== "products") return;
    renderProductResults(res);
  },
  onError: (err) => {
    if (activeTab !== "products") return;
    showToast(err.message || "Ürünler aranamadı.", { type: "danger" });
    renderEmptyState(resultsGrid, {
      title: "Arama sırasında bir sorun oluştu",
      description: err.message || "Lütfen filtrelerinizi kontrol edip tekrar deneyin.",
      actionLabel: "Tekrar Dene",
      onAction: triggerSearch,
    });
  },
});

const storeDiscoverer = createLiveStoreDiscoverer({
  onLoading: (loading) => {
    if (loading && activeTab === "stores") {
      renderSkeletonCards(resultsGrid, { count: 6, withMedia: false });
    }
  },
  onSuccess: (res) => {
    if (activeTab !== "stores") return;
    renderStoreResults(res);
  },
  onError: (err) => {
    if (activeTab !== "stores") return;
    showToast(err.message || "Mağazalar listelenemedi.", { type: "danger" });
    renderEmptyState(resultsGrid, {
      title: "Mağazalar yüklenemedi",
      description: err.message || "Lütfen bağlantınızı kontrol edip tekrar deneyin.",
      actionLabel: "Tekrar Dene",
      onAction: triggerSearch,
    });
  },
});

async function handleAddToCart(product) {
  if (!currentUser) {
    showToast("Sepete eklemek için giriş yapmalısınız.", { type: "warning" });
    window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname)}`;
    return;
  }
  if (currentUser.role !== "musteri") {
    showToast("Yalnızca müşteri hesapları sepete ürün ekleyebilir.", { type: "warning" });
    return;
  }
  try {
    const res = await addCartItem(product.id, 1);
    showToast(res.message || "Ürün sepete eklendi.", { type: "success" });
  } catch (err) {
    showToast(err.message || "Sepete eklenemedi.", { type: "danger" });
  }
}

function renderProductResults(res) {
  const items = res.items || [];
  const meta = res.pagination || null;
  clearElement(resultsGrid);

  if (resultsSummaryEl) {
    const total = meta?.total_items ?? items.length;
    resultsSummaryEl.textContent = `${total} ürün bulundu.`;
  }

  if (items.length === 0) {
    clearElement(paginationEl);
    renderEmptyState(resultsGrid, {
      title: "Kriterlere uygun ürün bulunamadı",
      description:
        "Arama kelimesini değiştirebilir veya konum/fiyat filtrelerini genişletebilirsiniz.",
      actionLabel: "Filtreleri Temizle",
      onAction: resetFilters,
    });
    return;
  }

  for (const product of items) {
    resultsGrid.appendChild(createProductCard(product, { onAddToCart: handleAddToCart }));
  }

  renderPagination(paginationEl, meta, (nextPage) => {
    state.page = nextPage;
    triggerSearch();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
}

function renderStoreResults(res) {
  const items = res.items || [];
  const meta = res.pagination || null;
  clearElement(resultsGrid);

  if (resultsSummaryEl) {
    const total = meta?.total_items ?? items.length;
    resultsSummaryEl.textContent = `${total} doğrulanmış yerel esnaf bulundu.`;
  }

  if (items.length === 0) {
    clearElement(paginationEl);
    renderEmptyState(resultsGrid, {
      title: "Bu konumda mağaza bulunamadı",
      description: "İl, ilçe veya teslimat seçeneği filtresini değiştirerek tekrar arayabilirsiniz.",
      actionLabel: "Filtreleri Temizle",
      onAction: resetFilters,
    });
    return;
  }

  for (const store of items) {
    resultsGrid.appendChild(createStoreCard(store));
  }

  renderPagination(paginationEl, meta, (nextPage) => {
    state.page = nextPage;
    triggerSearch();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
}

function renderChips() {
  clearElement(activeChipsEl);
  const chips = [];
  if (state.q) chips.push({ key: "q", label: `Arama: "${state.q}"` });
  if (state.city) chips.push({ key: "city", label: `İl: ${state.city}` });
  if (state.district) chips.push({ key: "district", label: `İlçe: ${state.district}` });
  if (state.neighborhood) chips.push({ key: "neighborhood", label: `Mahalle: ${state.neighborhood}` });
  if (activeTab === "products") {
    if (state.visibility && state.visibility !== "all") {
      chips.push({
        key: "visibility",
        label: state.visibility === "vitrin" ? "Ana Vitrin" : "Arka Raftan Sergile",
      });
    }
    if (state.min_price || state.max_price) {
      chips.push({
        key: "price_range",
        label: `Fiyat: ${state.min_price || 0} - ${state.max_price || "∞"} TL`,
      });
    }
    if (state.in_stock_only) {
      chips.push({ key: "in_stock_only", label: "Yalnızca Stoktakiler" });
    }
  }
  if (state.delivery_type) {
    chips.push({
      key: "delivery_type",
      label: state.delivery_type === "gel_al" ? "Gel-Al" : "Yerel Teslimat",
    });
  }

  for (const chip of chips) {
    const btn = createEl("button", {
      className: "chip",
      text: `${chip.label} ×`,
      attrs: { type: "button", "aria-label": `${chip.label} filtresini kaldır` },
    });
    btn.addEventListener("click", () => {
      state = removeFilterChip(state, chip.key);
      syncInputsFromState();
      triggerSearch();
    });
    activeChipsEl.appendChild(btn);
  }
}

function syncInputsFromState() {
  if (qInput) qInput.value = state.q;
  if (citySelect) citySelect.value = state.city;
  if (districtSelect) {
    districtSelect.value = state.district;
    districtSelect.disabled = !state.city;
  }
  if (neighborhoodSelect) {
    neighborhoodSelect.value = state.neighborhood;
    neighborhoodSelect.disabled = !state.district;
  }
  if (categorySelect) categorySelect.value = state.category_id;
  if (visibilitySelect) visibilitySelect.value = state.visibility;
  if (minPriceInput) minPriceInput.value = state.min_price;
  if (maxPriceInput) maxPriceInput.value = state.max_price;
  if (sortSelect) sortSelect.value = state.sort;
  if (inStockCheckbox) inStockCheckbox.checked = Boolean(state.in_stock_only);
  if (deliverySelect) deliverySelect.value = state.delivery_type;
}

function triggerSearch() {
  renderChips();
  if (activeTab === "products") {
    storeDiscoverer.cancel();
    productSearcher.search({
      q: state.q,
      city: state.city,
      district: state.district,
      neighborhood: state.neighborhood,
      category_id: state.category_id || undefined,
      visibility: state.visibility,
      min_price: state.min_price || undefined,
      max_price: state.max_price || undefined,
      sort: state.sort,
      in_stock_only: state.in_stock_only ? true : undefined,
      delivery_type: state.delivery_type || undefined,
      page: state.page,
      limit: state.limit,
    });
  } else {
    productSearcher.cancel();
    storeDiscoverer.discover({
      q: state.q,
      city: state.city,
      district: state.district,
      neighborhood: state.neighborhood,
      delivery_type: state.delivery_type || undefined,
      page: state.page,
      limit: state.limit,
    });
  }
}

function resetFilters() {
  state = {
    q: "",
    city: "",
    district: "",
    neighborhood: "",
    category_id: "",
    visibility: "all",
    min_price: "",
    max_price: "",
    sort: "newest",
    in_stock_only: false,
    delivery_type: "",
    page: 1,
    limit: 12,
  };
  populateSelect(districtSelect, [], "Tüm İlçeler");
  populateSelect(neighborhoodSelect, [], "Tüm Mahalleler");
  syncInputsFromState();
  triggerSearch();
}

function populateSelect(selectEl, items, defaultLabel, getVal = (x) => x, getLabel = (x) => x) {
  if (!selectEl) return;
  clearElement(selectEl);
  selectEl.appendChild(createEl("option", { text: defaultLabel, attrs: { value: "" } }));
  for (const item of items) {
    selectEl.appendChild(
      createEl("option", { text: String(getLabel(item)), attrs: { value: String(getVal(item)) } })
    );
  }
}

function setTab(nextTab) {
  activeTab = nextTab;
  tabProductsBtn?.setAttribute("aria-selected", String(nextTab === "products"));
  tabStoresBtn?.setAttribute("aria-selected", String(nextTab === "stores"));
  if (productOnlyFilters) {
    productOnlyFilters.hidden = nextTab !== "products";
  }
  state.page = 1;
  triggerSearch();
}

async function initReferences() {
  try {
    const [cities, categories] = await Promise.all([
      listCities(),
      listCategories({ view: "flat" }),
    ]);
    populateSelect(citySelect, cities || [], "Tüm İller");
    populateSelect(
      categorySelect,
      categories || [],
      "Tüm Kategoriler",
      (c) => c.id,
      (c) => c.name
    );
    syncInputsFromState();
  } catch {
    // Sessiz geç — kullanıcı yine arama yapabilir
  }
}

citySelect?.addEventListener("change", async () => {
  state.city = citySelect.value;
  state.district = "";
  state.neighborhood = "";
  state.page = 1;
  populateSelect(districtSelect, [], "Tüm İlçeler");
  populateSelect(neighborhoodSelect, [], "Tüm Mahalleler");
  districtSelect.disabled = !state.city;
  neighborhoodSelect.disabled = true;

  if (state.city) {
    try {
      const districts = await listDistricts(state.city);
      populateSelect(districtSelect, districts || [], "Tüm İlçeler");
    } catch {
      // ignore
    }
  }
  triggerSearch();
});

districtSelect?.addEventListener("change", async () => {
  state.district = districtSelect.value;
  state.neighborhood = "";
  state.page = 1;
  populateSelect(neighborhoodSelect, [], "Tüm Mahalleler");
  neighborhoodSelect.disabled = !state.district;

  if (state.city && state.district) {
    try {
      const neighborhoods = await listNeighborhoods(state.city, state.district);
      populateSelect(neighborhoodSelect, neighborhoods || [], "Tüm Mahalleler");
    } catch {
      // ignore
    }
  }
  triggerSearch();
});

neighborhoodSelect?.addEventListener("change", () => {
  state.neighborhood = neighborhoodSelect.value;
  state.page = 1;
  triggerSearch();
});

qInput?.addEventListener("input", () => {
  state.q = qInput.value.trim();
  state.page = 1;
  triggerSearch();
});

categorySelect?.addEventListener("change", () => {
  state.category_id = categorySelect.value;
  state.page = 1;
  triggerSearch();
});

visibilitySelect?.addEventListener("change", () => {
  state.visibility = visibilitySelect.value;
  state.page = 1;
  triggerSearch();
});

minPriceInput?.addEventListener("input", () => {
  state.min_price = minPriceInput.value;
  state.page = 1;
  triggerSearch();
});

maxPriceInput?.addEventListener("input", () => {
  state.max_price = maxPriceInput.value;
  state.page = 1;
  triggerSearch();
});

sortSelect?.addEventListener("change", () => {
  state.sort = sortSelect.value;
  state.page = 1;
  triggerSearch();
});

inStockCheckbox?.addEventListener("change", () => {
  state.in_stock_only = inStockCheckbox.checked;
  state.page = 1;
  triggerSearch();
});

deliverySelect?.addEventListener("change", () => {
  state.delivery_type = deliverySelect.value;
  state.page = 1;
  triggerSearch();
});

resetBtn?.addEventListener("click", resetFilters);
tabProductsBtn?.addEventListener("click", () => setTab("products"));
tabStoresBtn?.addEventListener("click", () => setTab("stores"));

initNavbar({ activePage: "discover" }).then(async (user) => {
  currentUser = user;
  await initReferences();
  setTab(activeTab);
  renderCollectionStrip(collectionsGrid, { city: state.city, district: state.district });
});
