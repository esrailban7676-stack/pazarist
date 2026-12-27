/**
 * Pazarist Satış Grafiği: son 14 günün çubukları ve en çok satan ürünler (kütüphanesiz)
 */
import { createEl, formatCurrency } from "../api/client.js";
import { renderEmptyState } from "./emptyState.js";

const shortDay = (iso) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("tr-TR", { day: "numeric", month: "short" });

/** @param {HTMLElement} box @param {{ days: Array<any>, total_revenue: string, order_count: number, top_products: Array<any> }} sales */
export function renderSales(box, sales) {
  if (sales.order_count === 0) {
    renderEmptyState(box, { title: "Son 14 günde satış yok", description: "Sipariş geldikçe grafiğin burada dolacak." });
    return;
  }
  const max = Math.max(...sales.days.map((d) => Number(d.revenue)));
  const best = sales.days.findIndex((d) => Number(d.revenue) === max);
  const last = sales.days.length - 1;

  const bars = sales.days.map((d, i) => {
    const value = Number(d.revenue);
    const bar = createEl("span", { className: "sales-bar", attrs: { "aria-hidden": "true" } });
    bar.style.height = value ? `${Math.max(3, (value / max) * 100)}%` : "2px";
    return createEl("li", {
      attrs: { tabindex: 0, "aria-label": `${shortDay(d.day)}: ${formatCurrency(value)}, ${d.order_count} sipariş` },
      children: [
        createEl("span", {
          className: "sales-track",
          children: [bar, createEl("span", { className: "sales-tip", text: `${shortDay(d.day)}: ${formatCurrency(value)}` })],
        }),
        createEl("span", { className: "sales-day", text: i % 3 === last % 3 ? shortDay(d.day) : "" }),
      ],
    });
  });

  box.replaceChildren(
    createEl("div", {
      className: "sales-layout",
      children: [
        createEl("figure", {
          className: "card card-lg sales-figure",
          children: [
            createEl("figcaption", {
              children: [
                createEl("h2", { text: `Son 14 günde ${formatCurrency(sales.total_revenue)}` }),
                createEl("p", {
                  className: "meta-text",
                  text: `${sales.order_count} sipariş. En iyi gün ${shortDay(sales.days[best].day)}, ${formatCurrency(max)}. İptaller sayılmaz.`,
                }),
              ],
            }),
            createEl("ul", { className: "sales-bars", children: bars }),
          ],
        }),
        createEl("section", {
          className: "card card-lg",
          children: [
            createEl("h2", { text: "En çok satanlar" }),
            createEl("ol", {
              className: "sales-top",
              children: sales.top_products.map((p) =>
                createEl("li", {
                  children: [createEl("strong", { text: p.name }), createEl("span", { text: `${p.quantity} adet, ${formatCurrency(p.revenue)}` })],
                })
              ),
            }),
          ],
        }),
      ],
    })
  );
}
