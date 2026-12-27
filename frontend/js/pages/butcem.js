/**
 * Pazarist Bütçem: aylık sınır, harcama dağılımı ve altı aylık tasarruf
 */
import { createEl, formatCurrency, requireRoleGuard } from "../api/client.js";
import { getMyBudgetStatus, getMySavingsReport, upsertMyBudget } from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { showToast } from "../components/toast.js";
import { errorText, withBusy } from "../utils/forms.js";
import { meta, statCard } from "../utils/ui.js";

const byId = (id) => document.getElementById(id);
const month = byId("budget-month");
const limit = byId("budget-limit");
const threshold = byId("budget-threshold");

/** Doluluk çubuğu: ekran okuyucuya yüzdesini söyler. */
function meter(percent, label, tone = "") {
  const fill = createEl("span", { className: "meter-fill" });
  fill.style.width = `${Math.min(100, Math.max(0, percent))}%`;
  return createEl("div", {
    className: `meter ${tone}`.trim(),
    attrs: { role: "progressbar", "aria-label": label, "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": Math.round(Math.min(100, percent)) },
    children: [fill],
  });
}

function renderStatus(status) {
  const box = byId("budget-status");
  if (status.has_budget) {
    limit.value = Number(status.monthly_limit);
    threshold.value = status.warning_threshold_pct;
    const over = status.is_over_budget;
    box.replaceChildren(
      createEl("p", {
        className: "budget-left",
        text: over ? `${formatCurrency(Math.abs(Number(status.remaining_budget)))} aştın` : `${formatCurrency(status.remaining_budget)} kaldı`,
      }),
      meter(Number(status.usage_pct), "Bütçenin kullanılan kısmı", `is-${status.status_token}`),
      createEl("p", { text: `${formatCurrency(status.monthly_limit)} bütçenin ${formatCurrency(status.total_spent)} kadarını harcadın.` })
    );
  } else {
    box.replaceChildren(
      createEl("p", { className: "budget-left", text: `${formatCurrency(status.total_spent)} harcadın` }),
      createEl("p", { text: "Bu ay için sınır koymadın. Koyarsan yaklaşınca sepette haber veririz." })
    );
  }

  const cats = byId("budget-categories");
  if (status.category_breakdown.length === 0) {
    renderEmptyState(cats, { title: "Bu ay harcama yok", description: "Sipariş verdikçe türüne göre burada görünür." });
    return;
  }
  cats.replaceChildren(
    ...status.category_breakdown.map((c) =>
      createEl("div", {
        className: "budget-row",
        children: [createEl("strong", { text: c.category_name }), createEl("span", { text: formatCurrency(c.total_spent) }), meter(Number(c.percentage), `${c.category_name}: harcamanın payı`)],
      })
    )
  );
}

function renderReport(report) {
  byId("savings-summary").replaceChildren(
    statCard("Altı ayda harcanan", formatCurrency(report.total_spent)),
    statCard("Vazgeçip tuttuğun", formatCurrency(report.total_prevented_savings), `${report.total_abandoned_count} üründen vazgeçtin`)
  );
  const max = Math.max(1, ...report.monthly_series.flatMap((m) => [Number(m.total_spent), Number(m.prevented_impulse_savings)]));
  const bar = (value, look) => {
    const el = createEl("span", { className: `pair-bar ${look}` });
    el.style.height = Number(value) ? `${Math.max(3, (Number(value) / max) * 100)}%` : "2px";
    return el;
  };
  byId("savings-chart").replaceChildren(
    ...report.monthly_series.map((m) =>
      createEl("li", {
        attrs: {
          tabindex: 0,
          "aria-label": `${m.month_label}: ${formatCurrency(m.total_spent)} harcama, ${formatCurrency(m.prevented_impulse_savings)} vazgeçme`,
          title: `${m.month_label}: ${formatCurrency(m.total_spent)} harcama, ${formatCurrency(m.prevented_impulse_savings)} vazgeçme`,
        },
        children: [
          createEl("span", { className: "pair-track", attrs: { "aria-hidden": "true" }, children: [bar(m.total_spent, "is-spent"), bar(m.prevented_impulse_savings, "is-saved")] }),
          createEl("span", { className: "sales-day", text: m.month_label.split(" ")[0].slice(0, 3) }),
        ],
      })
    )
  );
}

async function loadStatus() {
  try {
    renderStatus(await getMyBudgetStatus({ month: month.value }));
  } catch (err) {
    renderEmptyState(byId("budget-status"), { title: "Bütçen yüklenemedi", description: errorText(err), actionLabel: "Tekrar dene", onAction: loadStatus });
  }
}

byId("budget-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const amount = Number(limit.value);
  const warn = Number(threshold.value);
  if (!(amount > 0)) return showToast("Sınır 0'dan büyük olmalı.", { type: "warning" });
  if (!(warn >= 50 && warn <= 100)) return showToast("Uyarı yüzdesi 50 ile 100 arasında olmalı.", { type: "warning" });
  try {
    await withBusy(e.submitter, "Kaydediliyor…", () =>
      upsertMyBudget({ year_month: month.value || null, monthly_limit: amount, warning_threshold_pct: Math.round(warn) })
    );
    showToast("Bütçen kaydedildi.", { type: "success" });
    loadStatus();
  } catch (err) {
    showToast(errorText(err), { type: "danger" });
  }
  return undefined;
});
month.addEventListener("change", loadStatus);

requireRoleGuard(["musteri"]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "budget" });
  const now = new Date();
  month.value = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  loadStatus();
  getMySavingsReport({ months: 6 })
    .then(renderReport)
    .catch((err) => byId("savings-summary").replaceChildren(meta(errorText(err))));
});
