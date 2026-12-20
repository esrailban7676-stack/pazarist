/**
 * Pazarist Kişisel Bütçe Limiti, Aylık Harcama Özeti ve Dürtüsel Tasarruf Raporu Denetleyicisi
 */
import { clearElement, createEl, formatCurrency, requireRoleGuard } from "../api/client.js";
import { getMyBudgetStatus, getMySavingsReport, upsertMyBudget } from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { showToast } from "../components/toast.js";

const monthPicker = document.getElementById("budget-month-picker");
const kpiLimit = document.getElementById("kpi-limit");
const kpiThresholdHint = document.getElementById("kpi-threshold-hint");
const kpiSpent = document.getElementById("kpi-spent");
const kpiRemaining = document.getElementById("kpi-remaining");
const kpiUsageHint = document.getElementById("kpi-usage-hint");
const kpiSavings = document.getElementById("kpi-savings");
const kpiAbandonedHint = document.getElementById("kpi-abandoned-hint");

const statusBadge = document.getElementById("budget-status-badge");
const statusSkeleton = document.getElementById("budget-status-skeleton");
const progressPanel = document.getElementById("budget-progress-panel");
const progressBar = document.getElementById("budget-progressbar");
const progressFill = document.getElementById("budget-progress-fill");
const usageLabel = document.getElementById("budget-usage-label");
const limitLabel = document.getElementById("budget-limit-label");
const statusAlert = document.getElementById("budget-status-alert");
const budgetEmptyState = document.getElementById("budget-empty-state");

const budgetForm = document.getElementById("budget-form");
const limitInput = document.getElementById("budget-limit-input");
const thresholdInput = document.getElementById("budget-threshold-input");
const thresholdVal = document.getElementById("budget-threshold-val");
const saveBtn = document.getElementById("budget-save-btn");

const categoryBox = document.getElementById("category-breakdown-box");
const savingsMsg = document.getElementById("savings-supportive-msg");
const savingsRatioBadge = document.getElementById("savings-ratio-badge");
const savingsChartContainer = document.getElementById("savings-chart-container");

function getCurrentYearMonth() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  return `${y}-${m}`;
}

const BADGE_LABELS = Object.freeze({
  unset: "Bütçe Belirlenmedi",
  success: "Dengede",
  warning: "Eşik Yaklaştı",
  danger: "Limit Aşıldı",
});

function renderBudgetStatus(status) {
  statusSkeleton.hidden = true;
  clearElement(budgetEmptyState);

  kpiSpent.textContent = formatCurrency(status.total_spent ?? 0);

  if (!status.has_budget) {
    kpiLimit.textContent = "Belirlenmedi";
    kpiThresholdHint.textContent = "Sağdaki formdan ekleyebilirsiniz";
    kpiRemaining.textContent = "—";
    kpiUsageHint.textContent = "Limit tanımlı değil";

    statusBadge.className = "badge";
    statusBadge.textContent = BADGE_LABELS.unset;

    progressPanel.hidden = true;
    budgetEmptyState.hidden = false;
    renderEmptyState(budgetEmptyState, {
      title: "Bu ay için henüz bütçe limiti belirlemediniz",
      description: status.status_message,
      actionLabel: "Bütçe Limitini Odakla",
      onAction: () => limitInput.focus(),
    });
  } else {
    budgetEmptyState.hidden = true;
    progressPanel.hidden = false;

    const tone = ["success", "warning", "danger"].includes(status.status_token)
      ? status.status_token
      : "success";

    kpiLimit.textContent = formatCurrency(status.monthly_limit);
    kpiThresholdHint.textContent = `Uyarı eşiği: %${status.warning_threshold_pct}`;
    kpiRemaining.textContent = formatCurrency(status.remaining_budget);
    kpiUsageHint.textContent = `%${status.usage_pct} kullanıldı`;

    limitInput.value = String(Number(status.monthly_limit));
    thresholdInput.value = String(status.warning_threshold_pct);
    thresholdVal.textContent = `%${status.warning_threshold_pct}`;

    statusBadge.className = `badge badge-${tone}`;
    statusBadge.textContent = BADGE_LABELS[tone] || "Durum";

    const clampedPct = Math.min(100, Math.max(0, Number(status.usage_pct || 0)));
    progressBar.setAttribute("aria-valuenow", String(Math.round(Number(status.usage_pct || 0))));
    progressBar.setAttribute("aria-valuemax", "100");
    progressFill.dataset.tone = tone;
    progressFill.style.width = `${clampedPct}%`;

    usageLabel.textContent = `Kullanım: %${status.usage_pct}`;
    limitLabel.textContent = `Limit: ${formatCurrency(status.monthly_limit)}`;

    statusAlert.className = `alert alert-${tone === "danger" ? "danger" : tone === "warning" ? "warning" : "success"}`;
    statusAlert.textContent = status.status_message;
  }

  renderCategoryBreakdown(status.category_breakdown || []);
}

function renderCategoryBreakdown(items) {
  clearElement(categoryBox);
  if (!items.length) {
    renderEmptyState(categoryBox, {
      title: "Bu ay için kategori harcaması bulunmuyor",
      description: "Yerel esnaflardan sipariş verdiğinizde harcamalarınız kategorilere göre burada listelenir.",
      actionLabel: "Mağazaları Keşfet",
      actionHref: "../kesif.html",
    });
    return;
  }

  const list = createEl("div", { className: "category-breakdown-list" });
  for (const item of items) {
    const row = createEl("div", { className: "category-breakdown-row" });
    row.appendChild(
      createEl("div", {
        className: "category-breakdown-head",
        children: [
          createEl("strong", { text: item.category_name }),
          createEl("span", {
            className: "meta-text",
            text: `${formatCurrency(item.total_spent)} (%${item.percentage})`,
          }),
        ],
      })
    );
    const track = createEl("div", { className: "category-mini-track" });
    const fill = createEl("div", { className: "category-mini-fill" });
    fill.style.width = `${Math.min(100, Math.max(2, Number(item.percentage || 0)))}%`;
    track.appendChild(fill);
    row.appendChild(track);
    list.appendChild(row);
  }
  categoryBox.appendChild(list);
}

function renderSavingsReport(report) {
  kpiSavings.textContent = formatCurrency(report.total_prevented_savings ?? 0);
  kpiAbandonedHint.textContent = `${report.total_abandoned_count ?? 0} üründen vazgeçildi`;
  savingsMsg.textContent = report.supportive_message;
  savingsRatioBadge.textContent = `%${report.savings_ratio_pct ?? 0} Tasarruf Oranı`;

  clearElement(savingsChartContainer);
  const series = report.monthly_series || [];
  if (!series.length) {
    renderEmptyState(savingsChartContainer, {
      title: "Henüz grafik verisi yok",
      description: "Sipariş ve bekleme listesi kararlarınız oluştukça 6 aylık karşılaştırma burada görünür.",
    });
    return;
  }

  const maxVal = Math.max(
    100,
    ...series.map((m) =>
      Math.max(Number(m.total_spent || 0), Number(m.prevented_impulse_savings || 0))
    )
  );

  const svgNS = "http://www.w3.org/2000/svg";
  const width = 680;
  const height = 240;
  const padLeft = 48;
  const padBottom = 42;
  const padTop = 20;
  const chartH = height - padTop - padBottom;
  const groupW = (width - padLeft - 20) / series.length;

  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("class", "savings-chart-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Son 6 aylık harcama ve önlenen dürtüsel alışveriş grafiği");

  const axisLine = document.createElementNS(svgNS, "line");
  axisLine.setAttribute("x1", String(padLeft));
  axisLine.setAttribute("y1", String(padTop + chartH));
  axisLine.setAttribute("x2", String(width - 10));
  axisLine.setAttribute("y2", String(padTop + chartH));
  axisLine.setAttribute("stroke", "#d7d1c6");
  axisLine.setAttribute("stroke-width", "1.5");
  svg.appendChild(axisLine);

  series.forEach((item, idx) => {
    const spent = Number(item.total_spent || 0);
    const saved = Number(item.prevented_impulse_savings || 0);
    const spentH = Math.max(2, Math.round((spent / maxVal) * chartH));
    const savedH = Math.max(2, Math.round((saved / maxVal) * chartH));

    const gx = padLeft + idx * groupW + groupW * 0.18;
    const barW = Math.min(26, groupW * 0.28);

    const rectSpent = document.createElementNS(svgNS, "rect");
    rectSpent.setAttribute("x", String(gx));
    rectSpent.setAttribute("y", String(padTop + chartH - spentH));
    rectSpent.setAttribute("width", String(barW));
    rectSpent.setAttribute("height", String(spentH));
    rectSpent.setAttribute("rx", "4");
    rectSpent.setAttribute("fill", "#1b6b4a");
    const spentTitle = document.createElementNS(svgNS, "title");
    spentTitle.textContent = `${item.month_label} Harcama: ${formatCurrency(spent)}`;
    rectSpent.appendChild(spentTitle);
    svg.appendChild(rectSpent);

    const rectSaved = document.createElementNS(svgNS, "rect");
    rectSaved.setAttribute("x", String(gx + barW + 6));
    rectSaved.setAttribute("y", String(padTop + chartH - savedH));
    rectSaved.setAttribute("width", String(barW));
    rectSaved.setAttribute("height", String(savedH));
    rectSaved.setAttribute("rx", "4");
    rectSaved.setAttribute("fill", "#1f7a53");
    rectSaved.setAttribute("opacity", "0.65");
    const savedTitle = document.createElementNS(svgNS, "title");
    savedTitle.textContent = `${item.month_label} Tasarruf: ${formatCurrency(saved)}`;
    rectSaved.appendChild(savedTitle);
    svg.appendChild(rectSaved);

    const label = document.createElementNS(svgNS, "text");
    label.setAttribute("x", String(gx + barW + 3));
    label.setAttribute("y", String(height - 16));
    label.setAttribute("text-anchor", "middle");
    label.setAttribute("font-size", "11");
    label.setAttribute("fill", "#4f5952");
    label.textContent = item.month_label.split(" ")[0];
    svg.appendChild(label);
  });

  savingsChartContainer.appendChild(svg);
}

async function loadBudgetData() {
  statusSkeleton.hidden = false;
  progressPanel.hidden = true;
  const selectedMonth = monthPicker.value || getCurrentYearMonth();
  try {
    const [status, report] = await Promise.all([
      getMyBudgetStatus({ month: selectedMonth }),
      getMySavingsReport({ months: 6 }),
    ]);
    renderBudgetStatus(status);
    renderSavingsReport(report);
  } catch (err) {
    statusSkeleton.hidden = true;
    showToast(err.message || "Bütçe verileri yüklenemedi.", { type: "danger" });
  }
}

thresholdInput.addEventListener("input", () => {
  thresholdVal.textContent = `%${thresholdInput.value}`;
});

monthPicker.addEventListener("change", () => {
  loadBudgetData();
});

budgetForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const limitVal = Number(limitInput.value);
  if (!Number.isFinite(limitVal) || limitVal <= 0) {
    showToast("Lütfen 0 TL'den büyük geçerli bir bütçe limiti girin.", { type: "warning" });
    return;
  }
  saveBtn.disabled = true;
  try {
    const res = await upsertMyBudget({
      year_month: monthPicker.value || getCurrentYearMonth(),
      monthly_limit: limitVal,
      warning_threshold_pct: Number(thresholdInput.value),
    });
    showToast(res.message || "Bütçe hedefiniz güncellendi.", { type: "success" });
    await loadBudgetData();
  } catch (err) {
    showToast(err.message || "Bütçe kaydedilemedi.", { type: "danger" });
  } finally {
    saveBtn.disabled = false;
  }
});

async function bootstrap() {
  await initNavbar({ activePage: "budget" });
  const user = await requireRoleGuard(["musteri"], "../giris.html");
  if (!user) return;
  monthPicker.value = getCurrentYearMonth();
  await loadBudgetData();
}

bootstrap();
