/**
 * Pazarist Sürdürülebilirlik ve Yerel Ekonomi Etki Kartı Modüler Bileşeni (XSS-Güvenli)
 */
import { clearElement, createEl } from "../api/client.js";
import { showToast } from "./toast.js";

function formatMoney(val) {
  const num = Number(val || 0);
  return `${num.toLocaleString("tr-TR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} TL`;
}

function buildMetricBox(label, value, hint) {
  return createEl("article", {
    className: "stat-card",
    children: [
      createEl("p", { className: "stat-label", text: label }),
      createEl("p", { className: "stat-value", text: value }),
      createEl("p", { className: "stat-hint", text: hint }),
    ],
  });
}

async function shareImpactText(shareText) {
  try {
    if (navigator.share) {
      await navigator.share({
        title: "Pazarist Sürdürülebilirlik Etki Kartım",
        text: shareText,
      });
      return;
    }
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(shareText);
      showToast("Panoya kopyalandı.", { type: "success" });
      return;
    }
    showToast(shareText, { type: "info" });
  } catch {
    showToast("Paylaşılmadı.", { type: "info" });
  }
}

/**
 * Müşteri Sürdürülebilirlik Etki Kartını verilen konteynere çizer.
 * @param {HTMLElement} container
 * @param {Record<string, any>} data
 */
export function renderCustomerImpactCard(container, data) {
  if (!container) return;
  clearElement(container);

  const card = createEl("section", {
    className: "card card-lg stack impact-card",
    attrs: { "aria-label": "Sürdürülebilirlik ve Yerel Ekonomi Etki Kartı" },
  });

  const headerRow = createEl("div", {
    className: "row-between",
    children: [
      createEl("div", {
        className: "stack",
        attrs: { style: "gap: 4px" },
        children: [
          createEl("span", { className: "badge badge-success", text: data.impact_badge }),
          createEl("h2", {
            text: "Mahalleye etkin",
            attrs: { style: "margin:0;font-size:var(--text-xl)" },
          }),
        ],
      }),
    ],
  });

  const shareBtn = createEl("button", {
    className: "btn btn-outline btn-sm",
    text: "Paylaş",
    attrs: { type: "button" },
  });
  shareBtn.addEventListener("click", () => {
    const shareText =
      `Pazarist Etki Kartım (${data.impact_badge}): ` +
      `${data.prevented_cargo_co2_kg} kg CO₂ kargo salımı önlendi, ` +
      `${formatMoney(data.local_spend_tl)} mahalle esnafında kaldı, ` +
      `${data.repaired_items_count} ürün tamirle yenilendi, ` +
      `${formatMoney(data.waitlist_saved_tl)} bütçe korundu!`;
    shareImpactText(shareText);
  });
  headerRow.appendChild(shareBtn);

  const grid = createEl("div", {
    className: "grid-4",
    children: [
      buildMetricBox(
        "Önlenen Kargo CO₂",
        `${Number(data.prevented_cargo_co2_kg || 0).toLocaleString("tr-TR", { maximumFractionDigits: 2 })} kg`,
        `${data.pickup_orders_count || 0} Gel-Al siparişi ve tamir`
      ),
      buildMetricBox(
        "Mahallede Kalan Değer",
        formatMoney(data.local_spend_tl),
        "Yerel esnaf harcaması"
      ),
      buildMetricBox(
        "Tamir Edilen Ürün",
        String(data.repaired_items_count || 0),
        "Yeniden kazanılan eşya"
      ),
      buildMetricBox(
        "72 Saat Tasarrufu",
        formatMoney(data.waitlist_saved_tl),
        `${data.waitlist_prevented_count || 0} dürtüsel alım önlendi`
      ),
    ],
  });

  const summary = createEl("p", {
    className: "meta-text",
    text: data.summary_message,
    attrs: { style: "margin:0" },
  });

  card.appendChild(headerRow);
  card.appendChild(grid);
  card.appendChild(summary);
  container.appendChild(card);
}

/**
 * Esnaf Sürdürülebilirlik Etki Kartını verilen konteynere çizer.
 * @param {HTMLElement} container
 * @param {Record<string, any>} data
 */
export function renderMerchantImpactCard(container, data) {
  if (!container) return;
  clearElement(container);

  const card = createEl("section", {
    className: "card card-lg stack impact-card",
    attrs: { "aria-label": "Esnaf Sürdürülebilirlik ve Yerel Ekonomi Etki Kartı" },
  });

  const headerRow = createEl("div", {
    className: "row-between",
    children: [
      createEl("div", {
        className: "stack",
        attrs: { style: "gap: 4px" },
        children: [
          createEl("span", { className: "badge badge-success", text: data.impact_badge }),
          createEl("h2", {
            text: "Dükkânının etkisi",
            attrs: { style: "margin:0;font-size:var(--text-xl)" },
          }),
        ],
      }),
    ],
  });

  const shareBtn = createEl("button", {
    className: "btn btn-outline btn-sm",
    text: "Paylaş",
    attrs: { type: "button" },
  });
  shareBtn.addEventListener("click", () => {
    const shareText =
      `${data.store_name} Pazarist Etki Kartı (${data.impact_badge}): ` +
      `${data.rescued_back_shelf_units} arka raf ürünü kurtarıldı, ` +
      `${data.completed_repairs_count} tamir tamamlandı, ` +
      `%${Number(data.pickup_ratio_percent || 0).toFixed(1)} Gel-Al oranı ile ` +
      `${Number(data.prevented_cargo_co2_kg || 0).toLocaleString("tr-TR", { maximumFractionDigits: 2 })} kg CO₂ önlendi.`;
    shareImpactText(shareText);
  });
  headerRow.appendChild(shareBtn);

  const grid = createEl("div", {
    className: "grid-4",
    children: [
      buildMetricBox(
        "Kurtarılan Arka Raf",
        `${data.rescued_back_shelf_units || 0} adet`,
        `Aktif arka raf: ${data.active_back_shelf_count || 0}`
      ),
      buildMetricBox(
        "Tamamlanan Tamir",
        `${data.completed_repairs_count || 0} işlem`,
        "Usta hizmeti katkısı"
      ),
      buildMetricBox(
        "Gel-Al Oranı",
        `Yüzde ${Math.round(Number(data.pickup_ratio_percent || 0))}`,
        `${data.pickup_orders_count || 0}/${data.total_valid_orders_count || 0} sipariş`
      ),
      buildMetricBox(
        "Önlenen Karbon",
        `${Number(data.prevented_cargo_co2_kg || 0).toLocaleString("tr-TR", { maximumFractionDigits: 2 })} kg CO₂`,
        `Yerel ciro: ${formatMoney(data.local_revenue_tl)}`
      ),
    ],
  });

  const summary = createEl("p", {
    className: "meta-text",
    text: data.summary_message,
    attrs: { style: "margin:0" },
  });

  card.appendChild(headerRow);
  card.appendChild(grid);
  card.appendChild(summary);
  container.appendChild(card);
}
