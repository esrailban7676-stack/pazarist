/**
 * Pazarist Son 30 Gün Şeffaf Fiyat Geçmişi ve Sahte İndirim Denetimi Bileşeni
 */
import { clearElement, createEl, formatCurrency, formatDateTime } from "../api/client.js";
import { getProductPriceHistory } from "../api/promotions.js";
import { openModal } from "./modal.js";

/**
 * Ürün için "Son 30 Gün Fiyat Geçmişi" mini şeffaflık kartı modalını açar.
 * @param {{ id: number, name?: string }} product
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
    body: [container],
  });

  try {
    const data = await getProductPriceHistory(product.id);
    clearElement(container);

    const badgeClass = data.is_discounted ? "badge badge-success" : "badge badge-vitrin";
    const badgeText = data.is_discounted
      ? `Doğrulanmış İndirim (%${data.discount_percentage ?? 0})`
      : "Sahte İndirim Koruması Aktif";

    const summaryCard = createEl("div", {
      className: "price-history-card stack",
      children: [
        createEl("div", {
          className: "cluster",
          attrs: { style: "justify-content:space-between" },
          children: [
            createEl("span", { className: badgeClass, text: badgeText }),
            createEl("span", {
              className: "meta-text",
              text: "Son 30 Gün Şeffaflık Denetimi",
            }),
          ],
        }),
        createEl("div", {
          className: "grid-3",
          children: [
            createEl("div", {
              className: "price-stat-box",
              children: [
                createEl("span", { className: "meta-text", text: "Güncel Fiyat" }),
                createEl("strong", {
                  text: formatCurrency(data.current_price),
                  attrs: { style: "font-size:var(--text-lg)" },
                }),
              ],
            }),
            createEl("div", {
              className: "price-stat-box",
              children: [
                createEl("span", { className: "meta-text", text: "30 Gün En Düşük" }),
                createEl("strong", {
                  text: formatCurrency(data.lowest_30d_price),
                  attrs: { style: "font-size:var(--text-lg);color:var(--color-primary)" },
                }),
              ],
            }),
            createEl("div", {
              className: "price-stat-box",
              children: [
                createEl("span", { className: "meta-text", text: "30 Gün En Yüksek" }),
                createEl("strong", {
                  text: formatCurrency(data.highest_30d_price),
                  attrs: { style: "font-size:var(--text-lg)" },
                }),
              ],
            }),
          ],
        }),
        createEl("p", {
          className: data.is_discounted ? "alert alert-success" : "alert alert-info",
          text: data.transparency_note,
        }),
      ],
    });

    container.appendChild(summaryCard);

    const historyList = Array.isArray(data.history) ? data.history : [];
    if (historyList.length > 0) {
      const maxPrice = Math.max(...historyList.map((h) => Number(h.price || 0)), 1);
      const barsWrap = createEl("div", {
        className: "price-history-bars",
        attrs: { role: "list", "aria-label": "Fiyat değişim zaman çizelgesi" },
      });

      for (const entry of historyList) {
        const val = Number(entry.price || 0);
        const pct = Math.max(18, Math.round((val / maxPrice) * 100));
        barsWrap.appendChild(
          createEl("div", {
            className: "price-history-row",
            attrs: { role: "listitem" },
            children: [
              createEl("span", {
                className: "meta-text",
                text: formatDateTime(entry.changed_at),
                attrs: { style: "min-width:130px" },
              }),
              createEl("div", {
                className: "price-bar-track",
                children: [
                  createEl("div", {
                    className: "price-bar-fill",
                    attrs: { style: `width:${pct}%` },
                  }),
                ],
              }),
              createEl("strong", {
                text: formatCurrency(entry.price),
                attrs: { style: "min-width:84px;text-align:right" },
              }),
            ],
          })
        );
      }

      container.appendChild(
        createEl("div", {
          className: "stack",
          children: [
            createEl("h3", {
              text: "Fiyat Değişim Zaman Çizelgesi",
              attrs: { style: "margin:0;font-size:var(--text-base)" },
            }),
            barsWrap,
          ],
        })
      );
    }
  } catch (err) {
    clearElement(container);
    container.appendChild(
      createEl("div", {
        className: "alert alert-danger",
        text: err.message || "Fiyat geçmişi yüklenemedi.",
      })
    );
  }
}
