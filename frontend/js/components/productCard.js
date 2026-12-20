/**
 * Pazarist Modüler Ürün Kartı Bileşeni (XSS-Güvenli)
 */
import { createEl, formatCurrency, getSessionUser, resolveMediaUrl } from "../api/client.js";
import { buildResponsiveImageProps } from "../api/catalog.js";
import { requestStockAlert } from "../api/engagement.js";
import { createFavoriteButton } from "./favoriteButton.js";
import { openPriceHistoryModal } from "./priceHistoryModal.js";
import { showToast } from "./toast.js";
import { openReportModal } from "./reportModal.js";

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

  if (product.is_discounted) {
    badges.appendChild(
      createEl("span", {
        className: "badge badge-discount",
        text: product.discount_badge || "İndirimde",
      })
    );
  }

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

  if (!inStock && product.id) {
    const alertBtn = createEl("button", {
      className: "btn btn-secondary btn-sm",
      text: "Tekrar Stokta Bildir",
      attrs: { type: "button" },
    });
    alertBtn.addEventListener("click", async () => {
      const user = getSessionUser();
      if (!user) {
        showToast("Stok bildirimi almak için giriş yapmalısınız.", { type: "warning" });
        window.location.href = `./giris.html?next=${encodeURIComponent(
          window.location.pathname + window.location.search
        )}`;
        return;
      }
      alertBtn.disabled = true;
      try {
        const res = await requestStockAlert(product.id);
        alertBtn.textContent = "Stok Bildirimi Aktif";
        showToast(res.message || "Ürün stoka girdiğinde bildirim alacaksınız.", {
          type: "success",
        });
      } catch (err) {
        alertBtn.disabled = false;
        showToast(err?.message || "Stok bildirimi oluşturulamadı.", { type: "danger" });
      }
    });
    actions.appendChild(alertBtn);
  }

  if (product.id) {
    actions.appendChild(
      createFavoriteButton({
        type: "product",
        targetId: product.id,
        targetName: product.name,
        initialPressed: Boolean(product.is_favorite),
      })
    );
    const historyBtn = createEl("button", {
      className: "btn btn-ghost btn-sm",
      text: "Fiyat Geçmişi",
      attrs: { type: "button" },
    });
    historyBtn.addEventListener("click", () => {
      if (typeof handlers.onPriceHistory === "function") {
        handlers.onPriceHistory(product);
      } else {
        openPriceHistoryModal(product);
      }
    });
    actions.appendChild(historyBtn);
  if (product.id) {
    const reportBtn = createEl("button", {
      className: "btn btn-outline btn-sm",
      text: "Bildir",
      attrs: {
        type: "button",
        "aria-label": `${product.name || "Ürünü"} bildir`,
      },
    });
    reportBtn.addEventListener("click", () => {
      if (typeof handlers.onReport === "function") {
        handlers.onReport(product);
      } else {
        openReportModal({
          targetType: "product",
          targetId: product.id,
          targetLabel: product.name || `Ürün #${product.id}`,
        });
      }
    });
    actions.appendChild(reportBtn);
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
