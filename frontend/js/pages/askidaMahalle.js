/**
 * Pazarist Askıda Mahalle Sosyal Dayanışma Sayfası Denetleyicisi
 */
import { clearElement, createEl, formatPrice } from "../api/client.js";
import {
  claimAskidaItem,
  listAskidaItems,
  redeemAskidaCode,
  suspendProduct,
} from "../api/community.js";
import { listCities, listDistricts, listNeighborhoods, searchProducts } from "../api/search.js";
import { renderEmptyState } from "../components/emptyState.js";
import { closeModal, openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const citySelect = document.getElementById("askida-city");
const districtSelect = document.getElementById("askida-district");
const neighborhoodSelect = document.getElementById("askida-neighborhood");
const askidaGrid = document.getElementById("askida-grid");
const paginationEl = document.getElementById("askida-pagination");
const openDonateBtn = document.getElementById("open-donate-modal-btn");

const summaryPoolsEl = document.getElementById("summary-active-pools");
const summaryUnitsEl = document.getElementById("summary-available-units");
const summarySharedEl = document.getElementById("summary-shared-units");

const merchantRedeemSection = document.getElementById("merchant-redeem-section");
const merchantRedeemForm = document.getElementById("merchant-redeem-form");
const redeemCodeInput = document.getElementById("redeem-code-input");

let currentUser = null;
const state = {
  city: "",
  district: "",
  neighborhood: "",
  page: 1,
  limit: 12,
};

function populateSelect(selectEl, items, defaultLabel) {
  clearElement(selectEl);
  selectEl.appendChild(createEl("option", { text: defaultLabel, attrs: { value: "" } }));
  for (const item of items) {
    selectEl.appendChild(createEl("option", { text: item, attrs: { value: item } }));
  }
}

async function handleClaim(item) {
  if (!currentUser) {
    showToast("Askıdan ürün talep etmek için giriş yapmalısınız.", { type: "warning" });
    window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname)}`;
    return;
  }

  try {
    const res = await claimAskidaItem(item.id);
    const data = res.data;
    openModal({
      title: "Tek Kullanımlık Teslim Kodunuz Hazır",
      body: [
        createEl("p", {
          className: "meta-text",
          text: `${data.product.name} — ${data.store.name}`,
        }),
        createEl("div", {
          className: "card stack",
          children: [
            createEl("span", { className: "meta-text", text: "Mağaza Teslim Kodunuz:" }),
            createEl("strong", {
              text: data.claim_code,
              attrs: { style: "font-size: 1.5rem; letter-spacing: 0.08em;" },
            }),
            createEl("p", {
              className: "meta-text",
              text: data.store.address
                ? `Adres: ${data.store.address} (${data.store.neighborhood}, ${data.store.district})`
                : `Konum: ${data.store.neighborhood}, ${data.store.district} / ${data.store.city}`,
            }),
          ],
        }),
        createEl("p", { className: "meta-text", text: data.instructions }),
      ],
    });
    showToast("Teslim kodunuz oluşturuldu.", { type: "success" });
    await loadAskidaItems();
  } catch (err) {
    showToast(err.message || "Askıda ürün talebi oluşturulamadı.", { type: "danger" });
  }
}

async function openDonateModal() {
  if (!currentUser) {
    showToast("Askıya ürün bırakmak için giriş yapmalısınız.", { type: "warning" });
    window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname)}`;
    return;
  }

  let suspendableProducts = [];
  try {
    const res = await searchProducts({
      city: state.city || undefined,
      in_stock_only: true,
      limit: 50,
      page: 1,
    });
    suspendableProducts = (res.items || []).filter((p) => p.is_suspendable);
  } catch (err) {
    showToast(err.message || "Askıya uygun ürünler yüklenemedi.", { type: "danger" });
    return;
  }

  if (suspendableProducts.length === 0) {
    openModal({
      title: "Askıya Uygun Ürün Bulunamadı",
      body: [
        createEl("p", {
          className: "meta-text",
          text: "Seçili bölgede esnaflar tarafından askıya uygun işaretlenmiş stoklu ürün bulunmuyor.",
        }),
      ],
    });
    return;
  }

  const productSelect = createEl("select", { className: "select", attrs: { id: "donate-product" } });
  for (const prod of suspendableProducts) {
    productSelect.appendChild(
      createEl("option", {
        text: `${prod.name} — ${prod.store_name || ""} (${formatPrice(prod.price)}, Stok: ${prod.stock_quantity})`,
        attrs: { value: String(prod.id) },
      })
    );
  }

  const qtyInput = createEl("input", {
    className: "input",
    attrs: { id: "donate-qty", type: "number", min: "1", max: "20", value: "1", required: "true" },
  });

  const anonCheckbox = createEl("input", {
    attrs: { id: "donate-anon", type: "checkbox", checked: "true" },
  });

  const submitBtn = createEl("button", {
    className: "btn",
    text: "Askıya Bırak",
    attrs: { type: "submit" },
  });

  const form = createEl("form", {
    className: "stack",
    children: [
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", {
            className: "form-label",
            text: "Askıya Bırakılacak Ürün",
            attrs: { for: "donate-product" },
          }),
          productSelect,
        ],
      }),
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", {
            className: "form-label",
            text: "Adet (1–20)",
            attrs: { for: "donate-qty" },
          }),
          qtyInput,
        ],
      }),
      createEl("label", {
        className: "checkbox-row",
        children: [anonCheckbox, createEl("span", { text: "Bağışımı anonim olarak paylaş" })],
      }),
      submitBtn,
    ],
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    submitBtn.disabled = true;
    try {
      const res = await suspendProduct({
        product_id: Number(productSelect.value),
        quantity: Number(qtyInput.value || 1),
        is_anonymous: anonCheckbox.checked,
      });
      closeModal();
      showToast(res.message || "Ürün askıya bırakıldı.", { type: "success" });
      await loadAskidaItems();
    } catch (err) {
      showToast(err.message || "Askıya bırakma işlemi başarısız.", { type: "danger" });
    } finally {
      submitBtn.disabled = false;
    }
  });

  openModal({
    title: "Askıya Ürün Bırak",
    body: [form],
  });
}

function renderAskidaCard(item) {
  const claimBtn = createEl("button", {
    className: "btn btn-sm",
    text: "Askıdan Talep Et",
    attrs: { type: "button" },
  });
  claimBtn.addEventListener("click", () => handleClaim(item));

  return createEl("article", {
    className: "card stack",
    children: [
      createEl("div", {
        className: "cluster",
        children: [
          createEl("span", {
            className: "badge badge-vitrin",
            text: `${item.quantity_remaining} adet askıda`,
          }),
          createEl("span", {
            className: "meta-text",
            text: `${item.store.district} / ${item.store.neighborhood}`,
          }),
        ],
      }),
      createEl("h3", { text: item.product.name }),
      createEl("p", {
        className: "meta-text",
        text: `Esnaf: ${item.store.name} · Değer: ${formatPrice(item.product.price)}`,
      }),
      createEl("p", {
        className: "meta-text",
        text: `Destekçi: ${item.donor_display}`,
      }),
      createEl("div", {
        className: "cluster",
        children: [
          claimBtn,
          createEl("a", {
            className: "btn btn-outline btn-sm",
            text: "Mağazayı Gör",
            attrs: { href: `./magaza.html?slug=${encodeURIComponent(item.store.slug)}` },
          }),
        ],
      }),
    ],
  });
}

async function loadAskidaItems() {
  renderSkeletonCards(askidaGrid, { count: 6, withMedia: false });
  clearElement(paginationEl);

  try {
    const res = await listAskidaItems(state);
    const summary = res.summary || {
      total_active_pools: 0,
      total_available_units: 0,
      total_shared_units: 0,
    };

    summaryPoolsEl.textContent = String(summary.total_active_pools);
    summaryUnitsEl.textContent = String(summary.total_available_units);
    summarySharedEl.textContent = String(summary.total_shared_units);

    const items = res.items || [];
    clearElement(askidaGrid);

    if (items.length === 0) {
      renderEmptyState(askidaGrid, {
        title: "Seçili bölgede aktif askıda ürün bulunmuyor",
        description:
          "İlk dayanışma adımını siz atabilir veya diğer mahallelerdeki askıda ürünleri inceleyebilirsiniz.",
        actionLabel: "Askıya Bırak",
        onAction: openDonateModal,
      });
      return;
    }

    for (const item of items) {
      askidaGrid.appendChild(renderAskidaCard(item));
    }

    renderPagination(paginationEl, res.pagination, (nextPage) => {
      state.page = nextPage;
      loadAskidaItems();
    });
  } catch (err) {
    showToast(err.message || "Askıda Mahalle listesi yüklenemedi.", { type: "danger" });
    renderEmptyState(askidaGrid, {
      title: "Veriler yüklenemedi",
      description: "Bağlantınızı kontrol edip tekrar deneyin.",
      actionLabel: "Tekrar Dene",
      onAction: loadAskidaItems,
    });
  }
}

async function initLocations() {
  try {
    const cities = await listCities();
    populateSelect(citySelect, cities || [], "Tüm İller");
  } catch {
    // Sessiz geç
  }

  citySelect.addEventListener("change", async () => {
    state.city = citySelect.value;
    state.district = "";
    state.neighborhood = "";
    state.page = 1;
    districtSelect.disabled = !state.city;
    neighborhoodSelect.disabled = true;
    populateSelect(districtSelect, [], "Tüm İlçeler");
    populateSelect(neighborhoodSelect, [], "Tüm Mahalleler");

    if (state.city) {
      try {
        const districts = await listDistricts(state.city);
        populateSelect(districtSelect, districts || [], "Tüm İlçeler");
      } catch {
        // Sessiz geç
      }
    }
    loadAskidaItems();
  });

  districtSelect.addEventListener("change", async () => {
    state.district = districtSelect.value;
    state.neighborhood = "";
    state.page = 1;
    neighborhoodSelect.disabled = !state.district;
    populateSelect(neighborhoodSelect, [], "Tüm Mahalleler");

    if (state.city && state.district) {
      try {
        const neighborhoods = await listNeighborhoods(state.city, state.district);
        populateSelect(neighborhoodSelect, neighborhoods || [], "Tüm Mahalleler");
      } catch {
        // Sessiz geç
      }
    }
    loadAskidaItems();
  });

  neighborhoodSelect.addEventListener("change", () => {
    state.neighborhood = neighborhoodSelect.value;
    state.page = 1;
    loadAskidaItems();
  });
}

(async function bootstrap() {
  currentUser = await initNavbar({ activePage: "askida" });

  if (currentUser?.role === "esnaf" && merchantRedeemSection) {
    merchantRedeemSection.hidden = false;
    merchantRedeemForm?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const code = redeemCodeInput?.value?.trim();
      if (!code) return;
      try {
        const res = await redeemAskidaCode(code);
        showToast(res.message || "Teslim kodu doğrulandı.", { type: "success" });
        redeemCodeInput.value = "";
        await loadAskidaItems();
      } catch (err) {
        showToast(err.message || "Teslim kodu doğrulanamadı.", { type: "danger" });
      }
    });
  }

  openDonateBtn?.addEventListener("click", openDonateModal);
  await initLocations();
  await loadAskidaItems();
})();
