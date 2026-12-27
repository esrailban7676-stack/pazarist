/** Pazarist QR Afişi: dükkânın vitrinine asılacak, yazdırılabilir sayfa. */
import { createEl } from "../api/client.js";
import { getStoreBySlug } from "../api/stores.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { createShopFigure } from "../components/shopFigure.js";
import { createQrSvg } from "../utils/qr.js";
import { formatHours } from "../utils/storeHours.js";
import { resolveStoreCategory, themeForCategory } from "../utils/storeThemes.js";

const poster = document.getElementById("poster");
const note = document.getElementById("poster-note");
const printBtn = document.getElementById("poster-print");
const slug = new URLSearchParams(window.location.search).get("slug") || "";
const isLocal = ["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname);

printBtn.addEventListener("click", () => window.print());
initNavbar({ activePage: "poster" });

getStoreBySlug(slug)
  .then((store) => {
    const type = resolveStoreCategory(store);
    const url = new URL(`./magaza.html?slug=${encodeURIComponent(store.slug)}&src=qr_vitrin`, window.location.href).href;
    document.title = `${store.name} QR afişi | Pazarist`;
    poster.style.setProperty("--shop-soft", themeForCategory(type).soft);
    poster.replaceChildren(
      createEl("h1", { text: store.name }),
      createEl("p", { text: store.tagline || "Raflarımızın tamamı telefonunda" }),
      createShopFigure({ name: store.name, categorySlug: type, decorative: true }),
      createEl("div", { className: "poster-qr", children: [createQrSvg(url, `${store.name} dükkân sayfasının QR kodu`)] }),
      createEl("p", { className: "poster-call", text: "Kameranla okut, raflarımıza bak" }),
      createEl("p", { text: [`${store.neighborhood}, ${store.district}`, formatHours(store)].filter(Boolean).join(", ") })
    );
    note.textContent = isLocal
      ? "Site şimdilik yalnızca bu bilgisayarda açık olduğu için kod başka telefonda açılmaz. Site yayına girince afişi yeniden yazdır."
      : "A4 kâğıda yazdır, vitrinine as.";
  })
  .catch((err) => {
    printBtn.hidden = true;
    renderEmptyState(poster, {
      title: "Afiş hazırlanamadı",
      description: err.message || "Dükkânın yayında olmalı.",
      actionLabel: "Dükkânıma dön",
      actionHref: "./esnaf-panel.html",
    });
  });
