/**
 * Pazarist Mahallede Var mı?: müşteri sorar, esnaf teklif verir.
 */
import { listCategories } from "../api/catalog.js";
import { createEl, formatCurrency, formatDateTime } from "../api/client.js";
import { acceptOffer, closeDemand, createDemand, listDemands, listMyDemands, submitOffer, updateMyOffer } from "../api/community.js";
import { getMyStore } from "../api/stores.js";
import { renderEmptyState } from "../components/emptyState.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createPlacePicker } from "../components/placeFilter.js";
import { createProductFigure } from "../components/productFigure.js";
import { createShopFigure } from "../components/shopFigure.js";
import { showToast } from "../components/toast.js";
import { getSavedPlace, savePlace } from "../utils/place.js";
import { themeForCategory } from "../utils/storeThemes.js";

const byId = (id) => document.getElementById(id);
const formSection = byId("demand-form-section");
const form = byId("demand-form");
const errorBox = byId("dm-error");
const mySection = byId("my-demands-section");
const myList = byId("my-demands");
const board = byId("demand-board");

let currentUser = null;
let myStore = null;
let page = 1;

const STATUS = { acik: "Teklif bekliyor", karsilandi: "Bulundu", kapali: "Kapandı", suresi_doldu: "Süresi doldu" };
const READY_TIMES = [[30, "Yarım saat"], [60, "Bir saat"], [180, "Üç saat"], [1440, "Yarın"], [2880, "İki gün"]];
const readyText = (minutes) => READY_TIMES.find(([m]) => minutes <= m)?.[1] ?? "İki gün";

function offerRow(demand, offer) {
  const accepted = offer.status === "kabul_edildi";
  const actions = [];
  if (demand.is_mine && demand.status === "acik") {
    const accept = createEl("button", { className: "btn", text: "Bunu seçtim", attrs: { type: "button" } });
    accept.addEventListener("click", () => act(accept, () => acceptOffer(demand.id, offer.id)));
    actions.push(accept);
  }
  return createEl("li", {
    className: accepted ? "offer is-accepted" : "offer",
    children: [
      createShopFigure({ name: offer.store_name, categorySlug: offer.store_category_slug || "", decorative: true }),
      createEl("div", {
        children: [
          createEl("a", {
            text: offer.store_name,
            attrs: { href: `./magaza.html?slug=${encodeURIComponent(offer.store_slug)}` },
          }),
          offer.note ? createEl("span", { text: offer.note }) : null,
          createEl("span", { text: `Hazır olur: ${readyText(offer.pickup_ready_minutes).toLocaleLowerCase("tr-TR")}` }),
          accepted && demand.is_mine
            ? createEl("span", { text: `Senin için ayırıyor. Adres: ${offer.store_address}, ${offer.store_neighborhood}` })
            : null,
          accepted && !demand.is_mine ? createEl("span", { text: "Teklifin kabul edildi, ürünü ayır." }) : null,
        ],
      }),
      createEl("strong", { text: formatCurrency(offer.offered_price) }),
      ...actions,
    ],
  });
}

function demandCard(demand) {
  const theme = themeForCategory(demand.category_slug || "");
  const actions = [];
  if (demand.is_mine && demand.status === "acik") {
    const close = createEl("button", { className: "btn btn-ghost", text: "Artık aramıyorum", attrs: { type: "button" } });
    close.addEventListener("click", () => act(close, () => closeDemand(demand.id)));
    actions.push(close);
  } else if (!demand.is_mine && currentUser?.role === "esnaf" && demand.status === "acik") {
    const own = demand.offers[0];
    const offer = createEl("button", {
      className: own ? "btn btn-outline" : "btn",
      text: own ? "Teklifimi değiştir" : "Bende var",
      attrs: { type: "button" },
    });
    offer.addEventListener("click", () => openOfferForm(demand, own));
    actions.push(offer);
  }
  const offerText = demand.offer_count === 0 ? "Henüz teklif yok" : `${demand.offer_count} teklif var`;
  const card = createEl("article", {
    className: demand.status === "acik" ? "demand" : "demand is-done",
    children: [
      createEl("div", {
        className: "demand-top",
        children: [
          createProductFigure(demand.title, demand.category_slug || ""),
          createEl("div", {
            children: [
              createEl("h3", { text: demand.title }),
              createEl("p", { text: `${demand.requester_name}, ${demand.neighborhood}, ${formatDateTime(demand.created_at)}` }),
            ],
          }),
        ],
      }),
      demand.description ? createEl("p", { text: demand.description }) : null,
      createEl("p", {
        className: "demand-facts",
        children: [
          demand.urgency === "bugun_lazim" && demand.status === "acik" ? createEl("strong", { text: "Bugün lazım" }) : null,
          demand.max_budget ? createEl("strong", { text: `En fazla ${formatCurrency(demand.max_budget)}` }) : null,
          createEl("span", { text: demand.status === "acik" ? offerText : STATUS[demand.status] }),
        ],
      }),
      demand.offers.length
        ? createEl("ul", { className: "offers", children: demand.offers.map((o) => offerRow(demand, o)) })
        : null,
      actions.length ? createEl("div", { className: "cluster", children: actions }) : null,
    ],
  });
  card.style.setProperty("--shop-soft", theme.soft);
  return card;
}

async function act(button, request) {
  button.disabled = true;
  try {
    const res = await request();
    showToast(res.message, { type: "success" });
  } catch (err) {
    showToast(err.message || "İşlem tamamlanamadı.", { type: "danger" });
  }
  refresh();
}

function openOfferForm(demand, own) {
  if (!myStore || myStore.verification_status !== "onaylandi" || !myStore.is_published) {
    showToast(myStore ? "Teklif vermek için dükkânın onaylı ve yayında olmalı." : "Teklif vermek için önce dükkânını aç.", {
      type: "warning",
    });
    return;
  }
  const price = createEl("input", {
    className: "input",
    attrs: { id: "of-price", type: "number", min: "0.01", step: "0.01", inputmode: "decimal", value: own?.offered_price },
  });
  const note = createEl("textarea", {
    className: "textarea",
    text: own?.note,
    attrs: { id: "of-note", maxlength: 500, placeholder: "Elimde iki tane var, yarına kadar ayırırım." },
  });
  const ready = createEl("select", {
    className: "select",
    attrs: { id: "of-ready" },
    children: READY_TIMES.map(([value, text]) => createEl("option", { text, attrs: { value } })),
  });
  ready.value = String(READY_TIMES.find(([m]) => (own?.pickup_ready_minutes ?? 30) <= m)?.[0] ?? 2880);
  const error = createEl("p", { className: "form-error", attrs: { role: "alert", hidden: true } });
  const send = createEl("button", { className: "btn", text: "Teklifi gönder", attrs: { type: "submit" } });
  const group = (id, text, control) =>
    createEl("div", {
      className: "form-group",
      children: [createEl("label", { className: "form-label", text, attrs: { for: id } }), control],
    });
  const offerForm = createEl("form", {
    className: "stack",
    attrs: { novalidate: true },
    children: [group("of-price", "Fiyatın (TL)", price), group("of-ready", "Ne zamana hazır olur?", ready), group("of-note", "Notun (istersen)", note), error, send],
  });
  const modal = openModal({ title: demand.title, body: offerForm });
  price.focus();
  offerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!(Number(price.value) > 0)) {
      error.textContent = "Fiyat 0'dan büyük olmalı.";
      error.hidden = false;
      return;
    }
    send.disabled = true;
    try {
      const res = await (own ? updateMyOffer : submitOffer)(demand.id, {
        offered_price: Number(price.value),
        pickup_ready_minutes: Number(ready.value),
        note: note.value.trim() || null,
      });
      showToast(res.message, { type: "success" });
      modal.close();
      refresh();
    } catch (err) {
      error.textContent = err.message || "Teklif gönderilemedi.";
      error.hidden = false;
      send.disabled = false;
    }
  });
}

async function refresh() {
  try {
    const requests = [listDemands({ page, limit: 12 }, { signedIn: Boolean(currentUser) })];
    if (currentUser?.role === "musteri") requests.push(listMyDemands({ limit: 20 }));
    const [all, mine] = await Promise.all(requests);

    if (mine) {
      mySection.hidden = mine.items.length === 0;
      myList.replaceChildren(...mine.items.map(demandCard));
    }
    const others = (all.items || []).filter((d) => !d.is_mine);
    if (others.length === 0) {
      renderEmptyState(board, {
        title: "Şu anda kimse bir şey aramıyor",
        description: "İlk soran sen ol, mahalle cevap versin.",
      });
    } else {
      board.replaceChildren(...others.map(demandCard));
    }
    renderPagination(byId("demand-pagination"), all.pagination, (next) => {
      page = next;
      refresh();
    });
  } catch (err) {
    renderEmptyState(board, {
      title: "Pano yüklenemedi",
      description: err.message || "Bağlantını kontrol edip tekrar dene.",
      actionLabel: "Tekrar dene",
      onAction: refresh,
    });
  }
}

const placePicker = createPlacePicker("dm", { value: getSavedPlace() || {} });
byId("dm-place").replaceChildren(...placePicker.nodes);

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!currentUser) {
    window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname)}`;
    return;
  }
  const text = (id) => byId(id).value.trim();
  const place = placePicker.place();
  const budget = text("dm-budget");
  const problem =
    text("dm-title").length < 5
      ? "Aradığını biraz daha açık yaz (en az 5 harf)."
      : budget && !(Number(budget) > 0)
        ? "Bütçe 0'dan büyük olmalı."
        : Object.values(place).some((v) => v.length < 2)
          ? "İlini ve ilçeni seç, mahalleni yaz ki yakındaki esnaf görsün."
          : "";
  errorBox.textContent = problem;
  errorBox.hidden = !problem;
  if (problem) return;

  const button = byId("dm-submit");
  button.disabled = true;
  try {
    const res = await createDemand({
      title: text("dm-title"),
      description: text("dm-details") || null,
      urgency: byId("dm-urgent").checked ? "bugun_lazim" : "normal",
      category_id: Number(text("dm-category")) || null,
      max_budget: budget ? Number(budget) : null,
      ...place,
    });
    savePlace(place);
    for (const id of ["dm-title", "dm-details", "dm-budget"]) byId(id).value = "";
    byId("dm-urgent").checked = false;
    showToast(res.message, { type: "success" });
    page = 1;
    await refresh();
    mySection.scrollIntoView({ block: "start" });
  } catch (err) {
    errorBox.textContent = err.message || "Sorun gönderilemedi.";
    errorBox.hidden = false;
  } finally {
    button.disabled = false;
  }
});

initNavbar({ activePage: "demands" }).then(async (user) => {
  currentUser = user;
  formSection.hidden = Boolean(user) && user.role !== "musteri";
  if (user?.role === "esnaf") myStore = await getMyStore().catch(() => null);
  refresh();
  try {
    for (const cat of (await listCategories({ view: "flat" })) || []) {
      byId("dm-category").appendChild(createEl("option", { text: cat.name, attrs: { value: cat.id } }));
    }
  } catch {
    // Tür seçimi isteğe bağlı; liste gelmezse form yine gönderilebilir
  }
});
