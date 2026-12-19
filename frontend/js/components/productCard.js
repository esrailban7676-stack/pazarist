/**
 * Pazarist Modüler Ürün Kartı Bileşeni (XSS-Güvenli)
 */
import { createEl, formatCurrency, resolveMediaUrl } from "../api/client.js";
import { getSessionUser } from "../api/auth.js";
import {
  addFavoriteProduct,
  removeFavoriteProduct,
  requestStockAlert,
} from "../api/engagement.js";
import { buildResponsiveImageProps } from "../api/catalog.js";
import { showToast } from "./toast.js";

/**
 * Ürün nesnesinden erişilebilir, responsive ürün kartı DOM öğesi üretir.
 * @param {Record<string, any>} product
 * @param {{
 *   onAddToCart?: (product: Record<string, any>) => void,
 *   onSmartFilter?: (product: Record<string, any>) => void,
 *   onAskQuestion?: (product: Record<string, any>) => void,
 * }} [handlers]
 */
export function createProductCard(product, handlers = {}) {
  const isVitrin = product.visibility_status === "vitrin";
  const isArkaRaf = product.visibility_status === "arka_raf";
  const stockQty = Number(product.stock_quantity ?? 0);
  const inStock = stockQty > 0;

  // Medya alanı
  const mediaBox = createEl("div", { className: "product-card-media" });
  const coverObj =
    product.cover_image ||
    (Array.isArray(product.images) ? product.images.find((img) => img.is_cover) || product.images[0] : null);

  if (coverObj && (coverObj.card_url || coverObj.thumb_url)) {
    const imgProps = buildResponsiveImageProps(coverObj, product.name || "Ürün görseli");
    const img = createEl("img", {
      attrs: {
        src: imgProps.src,
        srcset: imgProps.srcset,
        sizes: imgProps.sizes,
        alt: imgProps.alt,
        loading: "lazy",
        decoding: "async",
      },
    });
    mediaBox.appendChild(img);
  } else if (product.cover_image_url) {
    const img = createEl("img", {
      attrs: {
        src: resolveMediaUrl(product.cover_image_url),
        alt: product.name || "Ürün görseli",
        loading: "lazy",
        decoding: "async",
      },
    });
    mediaBox.appendChild(img);
  } else {
    mediaBox.appendChild(
      createEl("div", {
        className: "product-card-placeholder",
        text: isArkaRaf ? "Arka Raftan Sergile" : "Vitrin Ürünü",
      })
    );
  }

  // Rozetler
  const badges = createEl("div", { className: "cluster" });
  if (isVitrin) {
    badges.appendChild(createEl("span", { className: "badge badge-vitrin", text: "Ana Vitrin" }));
  } else if (isArkaRaf) {
    badges.appendChild(
      createEl("span", { className: "badge badge-arka-raf", text: "Arka Raftan Sergile" })
    );
  }

  badges.appendChild(
    createEl("span", {
      className: inStock ? "badge badge-success" : "badge badge-danger",
      text: inStock ? `Stokta (${stockQty})` : "Tükendi",
    })
  );

  // Başlık & Mağaza bilgisi
  const storeSlug = product.store_slug || product.store?.slug || "";
  const storeName = product.store_name || product.store?.name || "";

  const titleEl = createEl("h3", { className: "product-card-title" });
  if (storeSlug) {
    titleEl.appendChild(
      createEl("a", {
        text: product.name || "İsimsiz Ürün",
        attrs: { href: `./magaza.html?slug=${encodeURIComponent(storeSlug)}#urun-${product.id}` },
      })
    );
  } else {
    titleEl.textContent = product.name || "İsimsiz Ürün";
  }

  const bodyChildren = [
    badges,
    titleEl,
    createEl("div", {
      className: "product-price",
      text: formatCurrency(product.price),
    }),
  ];

  if (storeName) {
    const storeLine = createEl("p", { className: "meta-text" });
    if (storeSlug) {
      storeLine.appendChild(document.createTextNode("Mağaza: "));
      storeLine.appendChild(
        createEl("a", {
          text: storeName,
          attrs: { href: `./magaza.html?slug=${encodeURIComponent(storeSlug)}` },
        })
      );
    } else {
      storeLine.textContent = `Mağaza: ${storeName}`;
    }
    bodyChildren.push(storeLine);
  }

  if (product.shelf_note) {
    bodyChildren.push(
      createEl("p", {
        className: "meta-text",
        text: `Raf notu: ${product.shelf_note}`,
      })
    );
  } else if (product.short_description) {
    bodyChildren.push(
      createEl("p", {
        className: "meta-text",
        text: product.short_description,
      })
    );
  }

  // Aksiyon düğmeleri
  const actions = createEl("div", { className: "card-actions" });

  if (typeof handlers.onAddToCart === "function") {
    const addBtn = createEl("button", {
      className: "btn btn-sm",
      text: inStock ? "Sepete Ekle" : "Stok Yok",
      attrs: { type: "button", disabled: !inStock },
    });
    addBtn.addEventListener("click", () => handlers.onAddToCart(product));
    actions.appendChild(addBtn);
  }

  if (typeof handlers.onSmartFilter === "function") {
    const filterBtn = createEl("button", {
      className: "btn btn-secondary btn-sm",
      text: "Akıllı Süzgeç",
      attrs: { type: "button" },
    });
    filterBtn.addEventListener("click", () => handlers.onSmartFilter(product));
    actions.appendChild(filterBtn);
  } else if (product.id) {
    actions.appendChild(
      createEl("a", {
        className: "btn btn-secondary btn-sm",
        text: "Akıllı Süzgeç",
        attrs: { href: `./suzgec.html?product_id=${encodeURIComponent(product.id)}` },
      })
    );
  }

  if (typeof handlers.onAskQuestion === "function") {
    const askBtn = createEl("button", {
      className: "btn btn-outline btn-sm",
      text: "Soru Sor",
      attrs: { type: "button" },
    });
    askBtn.addEventListener("click", () => handlers.onAskQuestion(product));
    actions.appendChild(askBtn);
  }

  // Tükenen ürün için "Tekrar Stokta Bildir" butonu
  const productId = product.id ?? product.product_id;
  if (!inStock && productId) {
    const alertBtn = createEl("button", {
      className: "btn btn-outline btn-sm",
      text: "Tekrar Stokta Bildir",
      attrs: { type: "button" },
    });
    alertBtn.addEventListener("click", async () => {
      if (!getSessionUser()) {
        showToast("Stok bildirimi almak için lütfen giriş yapın.", { type: "warning" });
        return;
      }
      alertBtn.disabled = true;
      try {
        await requestStockAlert(productId);
        alertBtn.textContent = "Bildirim Açık ✓";
        showToast("Ürün tekrar stoğa girdiğinde size bildirim göndereceğiz.", {
          type: "success",
        });
      } catch (err) {
        alertBtn.disabled = false;
        showToast(err?.message || "Stok bildirimi oluşturulamadı.", { type: "error" });
      }
    });
    actions.appendChild(alertBtn);
  }

  // Erişilebilir Favori Kalp Butonu (44x44 px, aria-pressed)
  if (productId) {
    let isFav = Boolean(product.is_favorite);
    const favBtn = createEl("button", {
      className: "btn-favorite",
      text: isFav ? "♥ Favoride" : "♡ Favorile",
      attrs: {
        type: "button",
        "aria-pressed": isFav ? "true" : "false",
        "aria-label": `${product.name || "Ürün"} favorilere ekle/çıkar`,
      },
    });
    favBtn.addEventListener("click", async () => {
      if (!getSessionUser()) {
        showToast("Favorilere eklemek için lütfen giriş yapın.", { type: "warning" });
        return;
      }
      favBtn.disabled = true;
      try {
        if (isFav) {
          await removeFavoriteProduct(productId);
          isFav = false;
          favBtn.textContent = "♡ Favorile";
          favBtn.setAttribute("aria-pressed", "false");
          showToast("Ürün favorilerinizden çıkarıldı.", { type: "info" });
          if (typeof handlers.onFavoriteChange === "function") {
            handlers.onFavoriteChange(product, false);
          }
        } else {
          await addFavoriteProduct(productId);
          isFav = true;
          favBtn.textContent = "♥ Favoride";
          favBtn.setAttribute("aria-pressed", "true");
          showToast("Ürün favorilerinize eklendi.", { type: "success" });
          if (typeof handlers.onFavoriteChange === "function") {
            handlers.onFavoriteChange(product, true);
          }
        }
      } catch (err) {
        showToast(err?.message || "Favori işlemi tamamlanamadı.", { type: "error" });
      } finally {
        favBtn.disabled = false;
      }
    });
    actions.appendChild(favBtn);
  }

  bodyChildren.push(actions);

  return createEl("article", {
    className: "product-card",
    attrs: { id: `urun-${product.id}` },
    children: [
      mediaBox,
      createEl("div", { className: "product-card-body", children: bodyChildren }),
    ],
  });
}
