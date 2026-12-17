/**
 * Pazarist Kişisel Bütçem ve Dürtüsel Alışveriş Tasarruf Raporu Sayfa Denetleyicisi
 */
import { clearElement, createEl, formatCurrency, requireRoleGuard } from "../api/client.js";
import { getMyBudgetStatus, getMySavingsReport, upsertMyBudget } from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { showToast } from "../components/toast.js";

const monthInput = document.getElementById("budget-month-input");
const limitInput = document.getElementById("budget-limit-input");
const thresholdInput = document.getElementById("budget-threshold-input");
const thresholdVal = document.getElementById("budget-threshold-val");
const budgetForm = document.getElementById("budget-form");
const saveBtn = document.getElementById("budget-save-btn");

const statLimit = document.getElementById("stat-budget-limit");
const statMonth = document.getElementById("stat-budget-month");
const statSpent = document.getElementById("stat-budget-spent");
const statRemaining = document.getElementById("stat-budget-remaining");
const statUsage = document.getElementById("stat-budget-usage");
const statSaved = document.getElementById("stat-total-saved");
const statAbandoned = document.getElementById("stat-abandoned-count");

const statusBox = document.getElementById("budget-status-box");
const breakdownBox = document.getElementById("category-breakdown-box");
const savingsSummaryText = document.getElementById("savings-summary-text");
const savingsChartBox = document.getElementById("savings-chart-box");

function getCurrentYearMonth() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  return `${y}-${m}`;
}

function renderSkeletonBlock(container) {
  clearElement(container);
  container.appendChild(
    createEl("div", {
      className: "skeleton-card",
      children: [
        createEl("div", { className: "skeleton skeleton-line" }),
        createEl("div", { className: "skeleton skeleton-line short" }),
      ],
    })
  );
}

function renderBudgetStatus(status) {
  statMonth.textContent = `${status.year_month} dönemi`;
  statSpent.textContent = formatCurrency(status.total_spent);

  clearElement(statusBox);
  if (!status.has_budget) {
    statLimit.textContent = "Tanımlı değil";
    statRemaining.textContent = "—";
    statUsage.textContent = "Hedef bekleniyor";

    renderEmptyState(statusBox, {
      title: "Henüz aylık bütçe belirlemediniz",
      description:
        "Soldaki formdan bu ay için bir alışveriş bütçe limiti belirleyerek harcama ilerlemenizi ve uyarı eşiklerini takip edebilirsiniz.",
      actionLabel: "Limiti Odakla",
      onAction: () => limitInput?.focus(),
    });
  } else {
    statLimit.textContent = formatCurrency(status.monthly_limit);
    statRemaining.textContent = formatCurrency(status.remaining_budget);
    statUsage.textContent = `Kullanım: %${Number(status.usage_pct).toFixed(1)}`;

    limitInput.value = String(status.monthly_limit);
    thresholdInput.value = String(status.warning_threshold_pct);
    thresholdVal.textContent = `%${status.warning_threshold_pct}`;

    const clampedPct = Math.max(0, Math.min(100, Math.round(Number(status.usage_pct))));
    const levelClass =
      status.status_level === "danger"
        ? "is-danger"
        : status.status_level === "warning"
          ? "is-warning"
          : "is-success";
    const alertClass =
      status.status_level === "danger"
        ? "alert alert-danger"
        : status.status_level === "warning"
          ? "alert alert-warning"
          : "alert alert-success";

    const track = createEl("div", {
      className: "budget-progress-track",
      attrs: {
        role: "progressbar",
        "aria-label": "Aylık bütçe kullanım oranı",
        "aria-valuemin": "0",
        "aria-valuemax": "100",
        "aria-valuenow": String(clampedPct),
      },
      children: [
        createEl("div", {
          className: `budget-progress-fill ${levelClass}`,
          attrs: { style: `width:${clampedPct}%` },
        }),
      ],
    });

    const labelsRow = createEl("div", {
      className: "category-bar-meta",
      children: [
        createEl("span", { text: `Harcanan: ${formatCurrency(status.total_spent)}` }),
        createEl("span", { text: `Limit: ${formatCurrency(status.monthly_limit)}` }),
      ],
    });

    statusBox.appendChild(labelsRow);
    statusBox.appendChild(track);
    statusBox.appendChild(
      createEl("div", {
        className: alertClass,
        text: status.status_message,
      })
    );
  }

  clearElement(breakdownBox);
  const categories = status.category_breakdown || [];
  if (categories.length === 0) {
    renderEmptyState(breakdownBox, {
      title: "Bu ay henüz kategori harcaması yok",
      description: "Yerel esnaflardan sipariş verdikçe kategori dağılımınız burada görünecektir.",
      actionLabel: "Esnafları Keşfet",
      actionHref: "../kesif.html",
    });
    return;
  }

  for (const cat of categories) {
    const pct = Math.max(0, Math.min(100, Number(cat.percentage || 0)));
    breakdownBox.appendChild(
      createEl("div", {
        className: "category-bar-row",
        children: [
          createEl("div", {
            className: "category-bar-meta",
            children: [
              createEl("strong", { text: cat.category_name }),
              createEl("span", {
                text: `${formatCurrency(cat.total_spent)} (%${pct.toFixed(1)})`,
              }),
            ],
          }),
          createEl("div", {
            className: "category-bar-track",
            attrs: {
              role: "progressbar",
              "aria-label": `${cat.category_name} harcama payı`,
              "aria-valuemin": "0",
              "aria-valuemax": "100",
              "aria-valuenow": String(Math.round(pct)),
            },
            children: [
              createEl("div", {
                className: "category-bar-fill",
                attrs: { style: `width:${pct}%` },
              }),
            ],
          }),
        ],
      })
    );
  }
}

function renderSavingsReport(report) {
  statSaved.textContent = formatCurrency(report.total_saved);
  statAbandoned.textContent = `${report.abandoned_count} vazgeçilen ürün (%${Number(
    report.net_protection_rate_pct
  ).toFixed(1)} koruma)`;
  savingsSummaryText.textContent = report.supportive_summary;

  clearElement(savingsChartBox);
  const series = report.monthly_series || [];
  if (series.length === 0) {
    renderEmptyState(savingsChartBox, {
      title: "Tasarruf verisi bulunamadı",
      description: "Henüz geçmiş dönem kaydı bulunmuyor.",
    });
    return;
  }

  const maxVal = Math.max(
    100,
    ...series.map((item) => Math.max(Number(item.spent_amount), Number(item.saved_amount)))
  );

  const svgNs = "http://www.w3.org/2000/svg";
  const width = Math.max(560, series.length * 96);
  const height = 220;
  const chartBottom = 175;
  const chartHeight = 135;

  const svg = document.createElementNS(svgNs, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", "100%");
  svg.setAttribute("height", "220");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Son 6 ay harcama ve tasarruf karşılaştırma grafiği");

  const axis = document.createElementNS(svgNs, "line");
  axis.setAttribute("x1", "24");
  axis.setAttribute("y1", String(chartBottom));
  axis.setAttribute("x2", String(width - 16));
  axis.setAttribute("y2", String(chartBottom));
  axis.setAttribute("stroke", "#cbd5e1");
  axis.setAttribute("stroke-width", "1");
  svg.appendChild(axis);

  series.forEach((item, idx) => {
    const groupX = 36 + idx * 90;
    const spentVal = Number(item.spent_amount || 0);
    const savedVal = Number(item.saved_amount || 0);

    const spentH = spentVal > 0 ? Math.max(6, Math.round((spentVal / maxVal) * chartHeight)) : 2;
    const savedH = savedVal > 0 ? Math.max(6, Math.round((savedVal / maxVal) * chartHeight)) : 2;

    const spentRect = document.createElementNS(svgNs, "rect");
    spentRect.setAttribute("x", String(groupX));
    spentRect.setAttribute("y", String(chartBottom - spentH));
    spentRect.setAttribute("width", "24");
    spentRect.setAttribute("height", String(spentH));
    spentRect.setAttribute("rx", "4");
    spentRect.setAttribute("fill", "#1d4ed8");
    svg.appendChild(spentRect);

    const savedRect = document.createElementNS(svgNs, "rect");
    savedRect.setAttribute("x", String(groupX + 30));
    savedRect.setAttribute("y", String(chartBottom - savedH));
    savedRect.setAttribute("width", "24");
    savedRect.setAttribute("height", String(savedH));
    savedRect.setAttribute("rx", "4");
    savedRect.setAttribute("fill", "#15803d");
    svg.appendChild(savedRect);

    const labelEl = document.createElementNS(svgNs, "text");
    labelEl.setAttribute("x", String(groupX + 27));
    labelEl.setAttribute("y", String(chartBottom + 18));
    labelEl.setAttribute("text-anchor", "middle");
    labelEl.setAttribute("font-size", "12");
    labelEl.setAttribute("fill", "#334155");
    labelEl.textContent = item.label;
    svg.appendChild(labelEl);
  });

  savingsChartBox.appendChild(svg);
}

async function loadBudgetPage() {
  const selectedMonth = monthInput?.value || getCurrentYearMonth();
  renderSkeletonBlock(statusBox);
  renderSkeletonBlock(breakdownBox);
  renderSkeletonBlock(savingsChartBox);

  try {
    const [status, report] = await Promise.all([
      getMyBudgetStatus(selectedMonth),
      getMySavingsReport(6),
    ]);
    renderBudgetStatus(status);
    renderSavingsReport(report);
  } catch (err) {
    showToast(err.message || "Bütçe bilgileri yüklenemedi.", { type: "danger" });
  }
}

thresholdInput?.addEventListener("input", () => {
  thresholdVal.textContent = `%${thresholdInput.value}`;
});

monthInput?.addEventListener("change", () => {
  loadBudgetPage();
});

budgetForm?.addEventListener("submit", async (e) => {
  e.preventDefault();
  saveBtn.disabled = true;
  try {
    const res = await upsertMyBudget({
      year_month: monthInput.value,
      monthly_limit: limitInput.value,
      warning_threshold_pct: thresholdInput.value,
    });
    showToast(res.message || "Aylık bütçeniz kaydedildi.", { type: "success" });
    renderBudgetStatus(res.data);
  } catch (err) {
    showToast(err.message || "Bütçe kaydedilemedi.", { type: "danger" });
  } finally {
    saveBtn.disabled = false;
  }
});

async function bootstrap() {
  const user = await requireRoleGuard(["musteri"], "../giris.html");
  if (!user) return;
  await initNavbar({ activePage: "budget" });
  if (monthInput && !monthInput.value) {
    monthInput.value = getCurrentYearMonth();
  }
  await loadBudgetPage();
}

bootstrap();
