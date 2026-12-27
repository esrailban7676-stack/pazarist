/**
 * Pazarist Askıda Mahalle: askıya bırakma, kodla teslim alma ve esnaf doğrulaması
 */
import { createEl, formatCurrency } from "../api/client.js";
import { claimAskidaItem, listAskidaItems, redeemAskidaCode, suspendProduct } from "../api/community.js";
import { searchProducts } from "../api/search.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { createPlaceFilter } from "../components/placeFilter.js";
import { createProductFigure } from "../components/productFigure.js";
import { showToast } from "../components/toast.js";
import { button, badge, field, input, meta, pagedList, row, run, select, simpleForm, statCard } from "../utils/ui.js";

const byId = (id) => document.getElementById(id);
let currentUser = null;

function needSignIn() {
  if (currentUser) return false;
  window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname)}`;
  return true;
}

function askidaCard(item) {
  const take = button("Bana lazım", "", async (el) => {
    if (needSignIn()) return;
    let claim = null;
    const ok = await run(el, async () => {
      claim = (await claimAskidaItem(item.id)).data;
    }, "Teslim kodun hazır.");
    if (!ok) return;
    openModal({
      title: "Teslim kodun",
      body: [
        createEl("p", { className: "claim-code", text: claim.claim_code }),
        createEl("p", { text: `${claim.product.name}: ${claim.store.name}` }),
        meta([claim.store.address, claim.store.neighborhood, claim.store.district].filter(Boolean).join(", ")),
        meta("Bu kodu dükkânda söylemen yeterli. Kod bir kez kullanılır, bir yere not al."),
      ],
    });
    list.load();
  }, `${item.product.name} için teslim kodu al`);

  return createEl("article", {
    className: "card stack",
    children: [
      createEl("div", { className: "cart-figure", attrs: { "aria-hidden": "true" }, children: [createProductFigure(item.product.name)] }),
      row(badge(`${item.quantity_remaining} adet askıda`, "success"), createEl("span", { className: "meta-text", text: `${item.store.neighborhood}, ${item.store.district}` })),
      createEl("h3", { className: "card-heading", text: item.product.name }),
      createEl("p", {
        className: "meta-text",
        children: [
          createEl("a", { text: item.store.name, attrs: { href: `./magaza.html?slug=${encodeURIComponent(item.store.slug)}` } }),
          `, ${formatCurrency(item.product.price)} değerinde`,
        ],
      }),
      meta(`Bırakan: ${item.donor_display}`),
      row(take),
    ],
  });
}

const place = createPlaceFilter("as", () => list.reset());
const list = pagedList(
  async (page) => {
    const res = await listAskidaItems({ page, limit: 12, ...place.place() });
    byId("askida-summary").replaceChildren(
      statCard("Askıda bekleyen", res.summary.total_available_units, "Alınmaya hazır ürün"),
      statCard("Askı sayısı", res.summary.total_active_pools, "Komşuların bıraktığı"),
      statCard("Yerine ulaşan", res.summary.total_shared_units, "Teslim edilen ürün")
    );
    return res;
  },
  askidaCard,
  () => ({ title: "Burada askıda ürün yok", description: "İlk bırakan sen olabilirsin.", actionLabel: "Askıya bırak", onAction: openDonate }),
  { className: "grid-3" }
);

async function openDonate() {
  if (needSignIn()) return;
  let products = [];
  try {
    // Askıya uygunluğu esnaf belirler; uygun ürünler arama sonuçlarından süzülür
    for (let page = 1; page <= 4; page += 1) {
      const res = await searchProducts({ page, limit: 50, in_stock_only: true, city: place.place().city || undefined });
      products.push(...(res.items || []).filter((p) => p.is_suspendable));
      if (!res.pagination?.has_next) break;
    }
  } catch (err) {
    showToast(err.message || "Ürünler yüklenemedi.", { type: "danger" });
    return;
  }
  if (products.length === 0) {
    openModal({ title: "Askıya uygun ürün yok", body: meta("Bu bölgede esnafın askıya açtığı bir ürün bulamadık. Başka bir il seçip tekrar dene.") });
    return;
  }
  const product = select(products.map((p) => [p.id, `${p.name}, ${p.store?.name || ""}, ${formatCurrency(p.price)}`]), products[0].id);
  const count = input({ type: "number", min: 1, max: 20, step: 1, value: 1, inputmode: "numeric" });
  const hidden = createEl("input", { attrs: { type: "checkbox", checked: true } });
  const form = simpleForm({
    fields: [
      field("as-product", "Ne bırakmak istersin?", product),
      field("as-count", "Kaç adet?", count),
      createEl("label", { className: "checkbox-row", children: [hidden, "Adım görünmesin"] }),
      meta("Ödemeyi dükkânda yaparsın."),
    ],
    submitText: "Askıya bırak",
    validate: () => (Number.isInteger(Number(count.value)) && count.value >= 1 && count.value <= 20 ? "" : "1 ile 20 arasında bir adet yaz."),
    onSubmit: async () => {
      await suspendProduct({ product_id: Number(product.value), quantity: Number(count.value), is_anonymous: hidden.checked });
      modal.close();
      showToast("Askıya bıraktın, eline sağlık.", { type: "success" });
      list.reset();
    },
  });
  const modal = openModal({ title: "Askıya bırak", body: form });
}

const code = byId("redeem-code");
byId("redeem-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (code.value.trim().length < 6) {
    showToast("Müşterinin söylediği kodu yaz.", { type: "warning" });
    return;
  }
  if (await run(e.submitter, () => redeemAskidaCode(code.value))) {
    code.value = "";
    list.load();
  }
});

byId("donate-btn").addEventListener("click", openDonate);
byId("askida-filters").append(...place.nodes);
byId("askida-list").append(...list.nodes);

initNavbar({ activePage: "askida" }).then((user) => {
  currentUser = user;
  byId("redeem-section").hidden = user?.role !== "esnaf";
  list.load();
});
