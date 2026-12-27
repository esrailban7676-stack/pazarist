/** Pazarist QR Afişi: vitrin ve arka raf için yazdırılabilir, indirilebilir afiş. */
import { createEl } from "../api/client.js";
import { getStoreBySlug } from "../api/stores.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { createShopFigure } from "../components/shopFigure.js";
import { createQrSvg } from "../utils/qr.js";
import { formatHours } from "../utils/storeHours.js";
import { resolveStoreCategory, themeForCategory } from "../utils/storeThemes.js";

const byId = (id) => document.getElementById(id);
const poster = byId("poster");
const note = byId("poster-note");
const tools = byId("poster-actions");
const target = byId("poster-target");
const query = new URLSearchParams(window.location.search);
const slug = query.get("slug") || "";
const isLocal = ["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname);
const PNG_SIZE = 1024;

const TARGETS = {
  vitrin: { params: "&src=qr_vitrin", call: "Kameranla okut, raflarımıza bak", lead: (s) => s.tagline || "Raflarımızın tamamı telefonunda" },
  arka_raf: { params: "&tab=arka_raf&src=qr_arka_raf", call: "Kameranla okut, arka rafı gör", lead: () => "Vitrine sığmayanlar arka rafta" },
};
let store = null;

function renderPoster() {
  const { params, call, lead } = TARGETS[target.value];
  const type = resolveStoreCategory(store);
  const url = new URL(`./magaza.html?slug=${encodeURIComponent(store.slug)}${params}`, window.location.href).href;
  poster.style.setProperty("--shop-soft", themeForCategory(type).soft);
  poster.replaceChildren(
    createEl("h1", { text: store.name }),
    createEl("p", { text: lead(store) }),
    createShopFigure({ name: store.name, categorySlug: type, decorative: true }),
    createEl("div", { className: "poster-qr", children: [createQrSvg(url, `${store.name} dükkân sayfasının QR kodu`)] }),
    createEl("p", { className: "poster-call", text: call }),
    createEl("p", { text: [`${store.neighborhood}, ${store.district}`, formatHours(store)].filter(Boolean).join(", ") })
  );
}

/** Ekrandaki QR kodunu tek başına kullanılabilir SVG metnine çevirir. */
function qrMarkup() {
  const svg = poster.querySelector(".poster-qr svg").cloneNode(true);
  svg.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  svg.setAttribute("width", String(PNG_SIZE));
  svg.setAttribute("height", String(PNG_SIZE));
  return new XMLSerializer().serializeToString(svg);
}

function save(blob, extension) {
  const url = URL.createObjectURL(blob);
  const link = createEl("a", { attrs: { href: url, download: `${store.slug}-${target.value.replace("_", "-")}-qr.${extension}` } });
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

byId("qr-svg").addEventListener("click", () => save(new Blob([qrMarkup()], { type: "image/svg+xml" }), "svg"));
byId("qr-png").addEventListener("click", async () => {
  const image = new Image();
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(qrMarkup())}`;
  await image.decode();
  const canvas = document.createElement("canvas");
  canvas.width = PNG_SIZE;
  canvas.height = PNG_SIZE;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, PNG_SIZE, PNG_SIZE);
  ctx.drawImage(image, 0, 0, PNG_SIZE, PNG_SIZE);
  canvas.toBlob((blob) => save(blob, "png"), "image/png");
});
byId("poster-print").addEventListener("click", () => window.print());
target.addEventListener("change", renderPoster);
if (Object.hasOwn(TARGETS, query.get("hedef") ?? "")) target.value = query.get("hedef");
initNavbar({ activePage: "poster" });

getStoreBySlug(slug)
  .then((data) => {
    store = data;
    document.title = `${store.name} QR afişi | Pazarist`;
    renderPoster();
    tools.hidden = false;
    note.textContent = isLocal
      ? "Site şimdilik yalnızca bu bilgisayarda açık olduğu için kod başka telefonda açılmaz. Site yayına girince afişi yeniden yazdır."
      : "A4 kâğıda yazdır, vitrinine as.";
  })
  .catch((err) => {
    renderEmptyState(poster, {
      title: "Afiş hazırlanamadı",
      description: err.message || "Dükkânın yayında olmalı.",
      actionLabel: "Dükkânıma dön",
      actionHref: "./esnaf-panel.html",
    });
  });
