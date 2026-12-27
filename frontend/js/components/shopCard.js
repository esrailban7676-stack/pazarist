/**
 * Pazarist Figürlü Dükkân Kartı ve "Boş Arsa" Daveti (XSS-Güvenli)
 */
import { createEl } from "../api/client.js";
import { storeOpenState } from "../utils/storeHours.js";
import { resolveStoreCategory, themeForCategory } from "../utils/storeThemes.js";
import { canFavorite, createFavoriteButton } from "./favoriteButton.js";
import { createShopFigure } from "./shopFigure.js";

/** Açık/kapalı satırı; saat bilgisi yoksa null döner. */
export function createOpenState(store) {
  const state = storeOpenState(store);
  if (!state.known) return null;
  return createEl("span", {
    className: "open-state",
    text: state.label,
    attrs: { "data-open": String(state.open) },
  });
}

/**
 * Keşif API'sinden gelen dükkânı figürlü karta dönüştürür.
 * @param {Record<string, any>} store
 * @param {{ categorySlug?: string, user?: object | null, isFavorite?: boolean, onFavoriteChange?: (on: boolean) => void }} [opts]
 */
export function createShopCard(store, { categorySlug, user, isFavorite, onFavoriteChange } = {}) {
  const slug = resolveStoreCategory(store, categorySlug);
  const options = store.delivery_options || [];
  const facts = [
    options.includes("gel_al") && "Gel-Al",
    options.includes("yerel_teslimat") && "Teslimat",
    Number(store.active_product_count) > 0 && `${store.active_product_count} ürün`,
    Number(store.review_count) > 0 &&
      `${Number(store.average_rating).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} puan`,
  ].filter(Boolean);
  const place = [store.neighborhood, store.district].filter(Boolean).join(", ");
  const openState = createOpenState(store);

  const card = createEl("article", {
    className: "shop-card",
    children: [
      createShopFigure({
        name: store.name,
        categorySlug: slug,
        decorative: true,
        open: storeOpenState(store).open,
      }),
      createEl("h3", {
        children: [
          createEl("a", {
            text: store.name || "Yerel Esnaf",
            attrs: { href: `./magaza.html?slug=${encodeURIComponent(store.slug)}` },
          }),
        ],
      }),
      place ? createEl("p", { text: place }) : null,
      openState ? createEl("p", { children: [openState] }) : null,
      facts.length
        ? createEl("ul", {
            className: "shop-card-facts",
            children: facts.map((text) => createEl("li", { text })),
          })
        : null,
      canFavorite(user)
        ? createFavoriteButton(store, { user, isFavorite, onChange: onFavoriteChange })
        : null,
    ],
  });
  card.style.setProperty("--shop-soft", themeForCategory(slug).soft);
  return card;
}

/**
 * Esnafı dükkân açmaya davet eden kart; ızgaranın son satırında kalan yeri doldurur.
 * @param {number} storeCount Kendisinden önceki dükkân sayısı
 * @param {{ isMerchant?: boolean }} [opts]
 */
export function createEmptyPlot(storeCount, { isMerchant = false } = {}) {
  return createEl("aside", {
    className: "shop-plot",
    attrs: {
      "data-span-2": 2 - (storeCount % 2),
      "data-span-3": 3 - (storeCount % 3),
    },
    children: [
      createShopFigure({ name: "Senin dükkânın", decorative: true, empty: true }),
      createEl("div", {
        className: "shop-plot-copy",
        children: [
          createEl("h3", { text: isMerchant ? "Rafına yeni ürün ekle" : "Buraya senin dükkânın gelsin" }),
          createEl("p", {
            text: isMerchant
              ? "Ürünlerini ve siparişlerini esnaf panelinden yönetebilirsin."
              : "Esnafsan hesabını aç, dükkânını anlat, ürünlerini ekle. Ücretsiz.",
          }),
          createEl("a", {
            className: "btn",
            text: isMerchant ? "Esnaf paneline git" : "Dükkânımı aç",
            attrs: { href: isMerchant ? "./esnaf-panel.html" : "./kayit.html?rol=esnaf" },
          }),
        ],
      }),
    ],
  });
}
