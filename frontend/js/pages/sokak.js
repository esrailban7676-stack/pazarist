/**
 * Pazarist Mahalle Sokağı: dükkânlar yan yana, seçilen saatte açık ya da kapalı.
 */
import { createEl } from "../api/client.js";
import { discoverStores } from "../api/search.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { createShopFigure } from "../components/shopFigure.js";
import { getSavedPlace, savePlace } from "../utils/place.js";
import { storeOpenState, turkeyNow } from "../utils/storeHours.js";
import { resolveStoreCategory } from "../utils/storeThemes.js";

const scene = document.getElementById("street-scene");
const row = document.getElementById("street-row");
const placeSelect = document.getElementById("street-place");
const summary = document.getElementById("street-summary");
const range = document.getElementById("clock-range");
const output = document.getElementById("clock-value");
const nowBtn = document.getElementById("clock-now");

const PAGE_SIZE = 50;
const MAX_PAGES = 6;
/** @type {Map<string, Array<Record<string, any>>>} "il|ilçe|mahalle" -> dükkânlar */
const places = new Map();
const keyOf = (p) => [p.city, p.district, p.neighborhood].join("|");
let day = turkeyNow().day;

async function loadStores() {
  for (let page = 1; page <= MAX_PAGES; page += 1) {
    const res = await discoverStores({ limit: PAGE_SIZE, page });
    for (const store of res.items || []) {
      const key = keyOf(store);
      if (!places.has(key)) places.set(key, []);
      places.get(key).push(store);
    }
    if (!res.pagination?.has_next) break;
  }
}

function skyAt(minutes) {
  if (minutes < 330 || minutes >= 1230) return "night";
  if (minutes < 480) return "dawn";
  return minutes < 1080 ? "day" : "evening";
}
const clockText = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;

/** Yalnızca açık/kapalı durumu değişen dükkânları yeniden çizer; kaydırma akıcı kalır. */
function drawTime() {
  const minutes = Number(range.value);
  const at = { day, minutes };
  output.textContent = clockText(minutes);
  range.setAttribute("aria-valuetext", clockText(minutes));
  scene.dataset.sky = skyAt(minutes);

  const stores = places.get(placeSelect.value) || [];
  let openCount = 0;
  let known = 0;
  stores.forEach((store, i) => {
    const state = storeOpenState(store, at);
    known += Number(state.known);
    openCount += Number(state.known && state.open);
    const item = row.children[i];
    if (!item) return;
    item.querySelector(".street-state").textContent = state.label || "Saatini yazmamış";
    if (item.dataset.open === String(state.open)) return;
    item.dataset.open = String(state.open);
    item.querySelector("svg").replaceWith(
      createShopFigure({
        name: store.name,
        categorySlug: resolveStoreCategory(store),
        decorative: true,
        open: state.open,
      })
    );
  });
  const name = stores[0]?.neighborhood;
  summary.textContent = !name
    ? "Henüz açılmış dükkân yok."
    : known === 0
      ? `${name} sokağında ${stores.length} dükkân var.`
      : openCount === 0
        ? `${name} uyuyor, ${stores.length} dükkânın hepsi kapalı.`
        : `${name} sokağında ${stores.length} dükkândan ${openCount} tanesi açık.`;
}

function drawStreet() {
  const stores = places.get(placeSelect.value) || [];
  row.replaceChildren(
    ...stores.map((store) =>
      createEl("li", {
        children: [
          createEl("a", {
            attrs: { href: `./magaza.html?slug=${encodeURIComponent(store.slug)}` },
            children: [
              createShopFigure({ name: store.name, categorySlug: resolveStoreCategory(store), decorative: true }),
              createEl("strong", { text: store.name }),
              createEl("span", { className: "street-state" }),
            ],
          }),
        ],
      })
    ),
    createEl("li", {
      className: "street-empty",
      children: [
        createEl("a", {
          attrs: { href: "./kayit.html?rol=esnaf" },
          children: [
            createShopFigure({ name: "Senin dükkânın", decorative: true, empty: true }),
            createEl("strong", { text: "Bu arsa boş" }),
            createEl("span", { text: "Dükkânını aç" }),
          ],
        }),
      ],
    })
  );
  row.scrollLeft = 0;
  if (stores[0]) savePlace(stores[0]);
  drawTime();
}

function goToNow() {
  const now = turkeyNow();
  day = now.day;
  range.value = String(Math.floor(now.minutes / 15) * 15);
  drawTime();
}

placeSelect.addEventListener("change", drawStreet);
range.addEventListener("input", drawTime);
nowBtn.addEventListener("click", goToNow);

initNavbar({ activePage: "street" });
goToNow();
loadStores()
  .then(() => {
    const keys = [...places.keys()].sort((a, b) => a.localeCompare(b, "tr"));
    placeSelect.replaceChildren(
      ...keys.map((key) => {
        const [city, district, neighborhood] = key.split("|");
        return createEl("option", {
          text: `${neighborhood}, ${district} / ${city} (${places.get(key).length})`,
          attrs: { value: key },
        });
      })
    );
    const saved = getSavedPlace();
    const busiest = keys.reduce((a, b) => (places.get(b).length > (places.get(a)?.length || 0) ? b : a), keys[0]);
    if (keys.length) placeSelect.value = saved && places.has(keyOf(saved)) ? keyOf(saved) : busiest;
    placeSelect.disabled = keys.length === 0;
    drawStreet();
  })
  .catch((err) => {
    summary.textContent = "Dükkânlar yüklenemedi.";
    const item = createEl("li", { className: "street-error" });
    row.replaceChildren(item);
    renderEmptyState(item, {
      title: "Sokağa ulaşılamadı",
      description: err.message || "Bağlantını kontrol edip tekrar dene.",
      actionLabel: "Tekrar dene",
      onAction: () => window.location.reload(),
    });
  });
