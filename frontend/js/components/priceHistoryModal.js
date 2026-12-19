/**
 * Pazarist Son 30 Gün Şeffaf Fiyat Geçmişi ve Sahte İndirim Koruması Bileşeni (XSS-Güvenli)
 */
import { clearElement, createEl, formatCurrency, formatDateTime } from "../api/client.js";
import { getProductPriceHistory } from "../api/promotions.js";
import { openModal } from "./modal.js";

/**
 * Fiyat geçmişi kartı DOM öğesini oluşturur.
 * @param {Record<string, any>} data
 */
export function buildPriceHistoryCard(data) {
  const card = createEl("section", {
    className: "price-history-card stack",
    attrs: { "aria-label": "Son 30 Gün Şeffaf Fiyat Geçmişi" },
  });

  // Sahte İndirim Koruması Bilgi Rozeti
  const badgeRow = createEl("div", { className: "cluster" });
  if (data.is_discounted) {
    badgeRow.appendChild(
      createEl("span", {
        className: "badge badge-discount",
        text: `İndirimde (%${data.discount_percent || 0})`,
      })
    );
    badgeRow.appendChild(
      createEl("span", {
        className: "badge badge-success",
        text: "Gerçek İndirim Doğrulandı",
      })
    );
  } else if (data.fake_discount_detected) {
    badgeRow.appendChild(
      createEl("span", {
        className: "badge badge-warning",
        text: "Sahte İndirim Koruması Aktif",
      })
    );
  } else {
    badgeRow.appendChild(
      createEl("span", {
        className: "badge badge-vitrin",
        text: "Şeffaf Fiyat Takibi",
      })
    );
  }
  card.appendChild(badgeRow);

  card.appendChild(
    createEl("p", {
      className: "meta-text",
      text: data.transparency_note || "Son 30 gün fiyat hareketleri şeffaf olarak izlenmektedir.",
    })
  );

  // Özet Metrikler
  const statsGrid = createEl("div", {
    className: "grid-3 price-history-stats",
    children: [
      createEl("div", {
        className: "stat-card",
        children: [
          createEl("p", { className: "stat-label", text: "Güncel Fiyat" }),
          createEl("p", { className: "stat-value", text: formatCurrency(data.current_price) }),
        ],
      }),
      createEl("div", {
        className: "stat-card",
        children: [
          createEl("p", { className: "stat-label", text: "Son 30 Gün En Düşük" }),
          createEl("p", { className: "stat-value", text: formatCurrency(data.lowest_30d_price) }),
        ],
      }),
      createEl("div", {
        className: "stat-card",
        children: [
          createEl("p", { className: "stat-label", text: "Son 30 Gün En Yüksek" }),
          createEl("p", { className: "stat-value", text: formatCurrency(data.highest_30d_price) }),
        ],
      }),
    ],
  });
  card.appendChild(statsGrid);

  // Zaman Çizelgesi Listesi
  const timelineTitle = createEl("h4", {
    text: "Son 30 Gün Fiyat Değişim Zaman Çizelgesi",
    attrs: { style: "margin:0;font-size:var(--text-sm);font-weight:700" },
  });
  card.appendChild(timelineTitle);

  const history = Array.isArray(data.history) ? data.history : [];
  if (history.length === 0) {
    card.appendChild(
      createEl("p", {
        className: "meta-text",
        text: "Henüz fiyat değişim kaydı bulunmuyor.",
      })
    );
  } else {
    const list = createEl("ul", { className: "price-history-timeline" });
    for (const point of [...history].reverse()) {
      const prevText =
        point.previous_price !== null && point.previous_price !== undefined
          ? ` (önceki: ${formatCurrency(point.previous_price)})`
          : " (başlangıç fiyatı)";
      list.appendChild(
        createEl("li", {
          className: "price-history-point",
          children: [
            createEl("strong", { text: formatCurrency(point.price) }),
            createEl("span", { className: "meta-text", text: prevText }),
            createEl("span", {
              className: "meta-text",
              text: formatDateTime(point.changed_at),
            }),
          ],
        })
      );
    }
    card.appendChild(list);
  }

  return card;
}

/**
 * Ürün için "Son 30 Gün Fiyat Geçmişi" modalını açar ve API'den yükler.
 * @param {Record<string, any>} product
 */
export async function openPriceHistoryModal(product) {
  const container = createEl("div", {
    className: "stack",
    children: [
      createEl("div", {
        className: "skeleton-card",
        children: [
          createEl("div", { className: "skeleton skeleton-line" }),
          createEl("div", { className: "skeleton skeleton-line short" }),
        ],
      }),
    ],
  });

  openModal({
    title: `${product.name || "Ürün"} — Son 30 Gün Fiyat Geçmişi`,
    body: container,
  });

  try {
    const data = await getProductPriceHistory(product.id);
    clearElement(container);
    container.appendChild(buildPriceHistoryCard(data));
  } catch (err) {
    clearElement(container);
    container.appendChild(
      createEl("p", {
        className: "form-error",
        text: err.message || "Fiyat geçmişi yüklenemedi.",
      })
    );
  }
}
