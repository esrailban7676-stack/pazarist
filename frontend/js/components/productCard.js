/**
 * Pazarist Ürün Kartı (XSS-Güvenli): görsel, ad, dükkân, fiyat ve tek düğme.
 */
import { createEl, formatCurrency } from "../api/client.js";
import { buildResponsiveImageProps } from "../api/catalog.js";
import { themeForCategory } from "../utils/storeThemes.js";
import { createProductFigure } from "./productFigure.js";

/** Ürün fotoğrafı; yoksa adına uygun çizim. */
export function createProductMedia(product, { eager = false } = {}) {
  const cover =
    product.cover_image || (product.images || []).find((i) => i.is_cover) || product.images?.[0];
  if (!cover || !(cover.card_url || cover.thumb_url)) {
    return createProductFigure(product.name, product.category?.slug || "");
  }
  const { src, srcset, sizes, alt } = buildResponsiveImageProps(cover, product.name || "Ürün görseli");
  return createEl("img", {
    attrs: { src, srcset, sizes, alt, loading: eager ? "eager" : "lazy", decoding: "async" },
  });
}

/** Kart üzerindeki kısa bilgi: önce tükendi, sonra doğrulanmış indirim, az stok ve arka raf. */
export function productTag(product) {
  const stock = Number(product.stock_quantity ?? 0);
  if (stock === 0) return "Tükendi";
  if (product.is_discounted) return product.discount_badge || "İndirimde";
  if (stock <= Number(product.low_stock_threshold ?? 3)) return `Son ${stock} adet`;
  return product.visibility_status === "arka_raf" ? "Arka raftan" : "";
}

/**
 * @param {Record<string, any>} product
 * @param {{ onAddToCart?: (product: Record<string, any>) => void, showStore?: boolean }} [opts]
 */
export function createProductCard(product, { onAddToCart, showStore = true } = {}) {
  const inStock = Number(product.stock_quantity ?? 0) > 0;
  const href = `./urun.html?id=${encodeURIComponent(product.id)}`;
  const name = product.name || "İsimsiz ürün";
  const tag = productTag(product);

  let button = null;
  if (onAddToCart) {
    button = createEl("button", {
      className: "btn",
      text: inStock ? "Sepete ekle" : "Tükendi",
      attrs: {
        type: "button",
        disabled: !inStock,
        "aria-label": `${name}: ${inStock ? "Sepete ekle" : "Tükendi"}`,
      },
    });
    button.addEventListener("click", () => onAddToCart(product));
  }

  const card = createEl("article", {
    className: inStock ? "p-card" : "p-card is-out",
    attrs: { id: `urun-${product.id}` },
    children: [
      createEl("a", {
        className: "p-card-media",
        attrs: { href, tabindex: -1, "aria-hidden": "true" },
        children: [
          createProductMedia(product),
          tag ? createEl("span", { className: "p-card-tag", text: tag }) : null,
        ],
      }),
      createEl("h3", { children: [createEl("a", { text: name, attrs: { href } })] }),
      showStore && product.store?.name ? createEl("p", { text: product.store.name }) : null,
      createEl("div", {
        className: "p-card-buy",
        children: [createEl("strong", { text: formatCurrency(product.price) }), button],
      }),
    ],
  });
  card.style.setProperty("--shop-soft", themeForCategory(product.category?.slug).soft);
  return card;
}
