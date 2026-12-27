/** Pazarist Fiyat Geçmişi: son 30 günün fiyatları ve indirimin gerçek olup olmadığı. */
import { createEl, formatCurrency } from "../api/client.js";
import { getProductPriceHistory } from "../api/promotions.js";
import { errorText } from "../utils/forms.js";
import { badge, formatDay, meta, statCard } from "../utils/ui.js";
import { openModal } from "./modal.js";

const VERDICTS = {
  real: ["success", (d) => `İndirim gerçek, yüzde ${d.discount_percent} düştü`],
  fake: ["warning", () => "Fiyat önce yükseltilmiş, bu indirim sayılmaz"],
  none: ["", () => "Şu anda indirim yok"],
};

function historyView(data) {
  const [tone, text] = VERDICTS[data.is_discounted ? "real" : data.fake_discount_detected ? "fake" : "none"];
  return [
    createEl("div", { children: [badge(text(data), tone)] }),
    createEl("div", {
      className: "grid-3",
      children: [
        statCard("Şimdi", formatCurrency(data.current_price)),
        statCard("30 günün en düşüğü", formatCurrency(data.lowest_30d_price)),
        statCard("30 günün en yükseği", formatCurrency(data.highest_30d_price)),
      ],
    }),
    data.history.length
      ? createEl("ul", {
          className: "jar-list",
          children: [...data.history].reverse().map((point) =>
            createEl("li", {
              children: [
                createEl("span", { text: formatDay(point.changed_at) }),
                createEl("strong", { text: formatCurrency(point.price) }),
              ],
            })
          ),
        })
      : meta("Bu ürünün fiyatı hiç değişmemiş."),
  ];
}

export async function openPriceHistoryModal(product) {
  const box = createEl("div", { className: "stack", children: [createEl("div", { className: "skeleton skeleton-line" })] });
  openModal({ title: `${product.name}: fiyat geçmişi`, body: box });
  try {
    box.replaceChildren(...historyView(await getProductPriceHistory(product.id)));
  } catch (err) {
    box.replaceChildren(meta(errorText(err)));
  }
}
