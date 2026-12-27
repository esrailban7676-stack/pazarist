/**
 * Pazarist Tamir Rehberi: yakındaki ustalar, randevular ve etki kartı
 */
import { listCategories } from "../api/catalog.js";
import { createEl, formatCurrency } from "../api/client.js";
import { createRepairAppointment, getCustomerImpact, listMyRepairAppointments, listPublicRepairServices } from "../api/repair.js";
import { renderCustomerImpactCard } from "../components/impactCard.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { createPlaceFilter } from "../components/placeFilter.js";
import { createProductFigure } from "../components/productFigure.js";
import { showToast } from "../components/toast.js";
import { debounce } from "../utils/debounce.js";
import { themeForCategory } from "../utils/storeThemes.js";
import { badge, field, formatDay, input, meta, pagedList, row, select, simpleForm, textarea } from "../utils/ui.js";

const byId = (id) => document.getElementById(id);
const STATUS_TONE = { talep_edildi: "warning", onaylandi: "info", tamamlandi: "success", iptal_edildi: "danger" };
let currentUser = null;
let categorySlugs = new Map();

export const priceRange = (item) =>
  Number(item.estimated_min_price) === Number(item.estimated_max_price)
    ? formatCurrency(item.estimated_min_price)
    : `${formatCurrency(item.estimated_min_price)} ile ${formatCurrency(item.estimated_max_price)} arası`;

function openBooking(service) {
  if (!currentUser) {
    window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname)}`;
    return;
  }
  if (currentUser.role !== "musteri") {
    showToast("Randevu almak için müşteri hesabıyla giriş yapmalısın.", { type: "warning" });
    return;
  }
  const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const about = textarea({ maxlength: 500, placeholder: "Bakır cezvenin içi karardı, kalayı tazelensin." });
  const date = input({ type: "date", min: today, value: today });
  const form = simpleForm({
    fields: [
      meta(`${service.store_name}, ${priceRange(service)}, yaklaşık ${service.turnaround_days} gün`),
      field("bk-about", "Nesi var?", about),
      field("bk-date", "Ne zaman götürmek istersin?", date),
    ],
    submitText: "Randevu iste",
    validate: () =>
      about.value.trim().length < 5 ? "Sorunu birkaç kelimeyle anlat." : !date.value || date.value < today ? "Bugün ya da sonrası için bir gün seç." : "",
    onSubmit: async () => {
      await createRepairAppointment(service.id, { item_description: about.value.trim(), preferred_date: date.value });
      modal.close();
      showToast("Randevu isteğin ustaya ulaştı.", { type: "success" });
      loadMine();
    },
  });
  const modal = openModal({ title: service.title, body: form });
  about.focus();
}

function serviceCard(service) {
  const slug = categorySlugs.get(service.category_id) || "";
  const book = createEl("button", { className: "btn", text: "Randevu iste", attrs: { type: "button", "aria-label": `${service.title}: randevu iste` } });
  book.addEventListener("click", () => openBooking(service));
  const card = createEl("article", {
    className: "demand",
    children: [
      createEl("div", {
        className: "demand-top",
        children: [
          createProductFigure(service.title, slug),
          createEl("div", {
            children: [
              createEl("h3", { text: service.title }),
              createEl("p", {
                children: [
                  createEl("a", { text: service.store_name, attrs: { href: `./magaza.html?slug=${encodeURIComponent(service.store_slug)}` } }),
                  `, ${service.store_neighborhood}, ${service.store_district}`,
                ],
              }),
            ],
          }),
        ],
      }),
      service.description ? createEl("p", { text: service.description }) : null,
      createEl("p", {
        className: "demand-facts",
        children: [createEl("strong", { text: priceRange(service) }), createEl("span", { text: `Yaklaşık ${service.turnaround_days} gün` })],
      }),
      row(book),
    ],
  });
  card.style.setProperty("--shop-soft", themeForCategory(slug).soft);
  return card;
}

const search = input({ type: "search", placeholder: "Kalay, fermuar, musluk…", autocomplete: "off" });
const category = select([["", "Bütün işler"]]);
const place = createPlaceFilter("rp", () => services.reset());
const services = pagedList(
  (page) => listPublicRepairServices({ page, limit: 12, q: search.value.trim(), category_id: category.value, ...place.place() }),
  serviceCard,
  { title: "Buna uygun usta bulamadık", description: "Aramayı kısalt ya da başka bir ilçeye bak." },
  { className: "demand-grid" }
);

const mine = pagedList(
  (page) => listMyRepairAppointments({ page, limit: 5 }),
  (item) =>
    createEl("article", {
      className: "row-card",
      children: [
        createEl("div", {
          children: [
            createEl("strong", { text: `${item.service_title}, ${item.store_name}` }),
            meta(`${formatDay(item.preferred_date)}. ${item.item_description}`),
            item.merchant_note ? meta(`Ustanın notu: ${item.merchant_note}`) : null,
          ],
        }),
        badge(item.status_label, STATUS_TONE[item.status]),
      ],
    }),
  { title: "Randevun yok", description: "Yukarıdan bir usta seçip randevu isteyebilirsin." }
);

async function loadMine() {
  byId("my-repairs-section").hidden = false;
  mine.load();
  try {
    renderCustomerImpactCard(byId("impact"), await getCustomerImpact());
  } catch {
    // Etki kartı gelmezse sayfanın geri kalanı çalışır
  }
}

byId("repair-filters").append(field("rp-search", "Ne yapılacak?", search), field("rp-category", "Türü", category), ...place.nodes);
byId("repair-services").append(...services.nodes);
byId("my-repairs").append(...mine.nodes);
search.addEventListener("input", debounce(services.reset, 300));
category.addEventListener("change", services.reset);

initNavbar({ activePage: "repair" }).then(async (user) => {
  currentUser = user;
  try {
    const cats = (await listCategories({ view: "flat" })) || [];
    categorySlugs = new Map(cats.map((c) => [c.id, c.slug]));
    category.append(...cats.map((c) => createEl("option", { text: c.name, attrs: { value: c.id } })));
  } catch {
    // Tür süzgeci olmadan da liste çalışır
  }
  services.load();
  if (user?.role === "musteri") loadMine();
});
