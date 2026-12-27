/**
 * Pazarist Akıllı Ürün Süzgeci & 72 Saat Bekleme Listesi Denetleyicisi
 */
import { clearElement, createEl, formatCurrency, parseApiDate } from "../api/client.js";
import { getPublicProduct } from "../api/catalog.js";
import {
  addCartItem,
  addToWaitlist,
  decideWaitlistItem,
  deleteWaitlistItem,
  evaluateSmartFilter,
  getSmartFilterSummary,
  listWaitlist,
} from "../api/engagement.js";
import { searchProducts } from "../api/search.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { createJarFigure } from "../components/jarFigure.js";
import { createProductFigure } from "../components/productFigure.js";
import { showToast } from "../components/toast.js";

const productSelect = document.getElementById("sf-product-select");
const needInput = document.getElementById("sf-need");
const budgetInput = document.getElementById("sf-budget");
const usageInput = document.getElementById("sf-usage");
const needVal = document.getElementById("sf-need-val");
const budgetVal = document.getElementById("sf-budget-val");
const usageVal = document.getElementById("sf-usage-val");
const similarInput = document.getElementById("sf-similar");
const plannedInput = document.getElementById("sf-planned");
const noteInput = document.getElementById("sf-note");
const form = document.getElementById("smart-filter-form");
const submitBtn = document.getElementById("sf-submit-btn");
const resultBox = document.getElementById("sf-result-box");

const statSavedTl = document.getElementById("stat-saved-tl");
const statEvalCount = document.getElementById("stat-eval-count");
const statWaitActive = document.getElementById("stat-wait-active");
const statAbandoned = document.getElementById("stat-abandoned");

const waitlistFilter = document.getElementById("waitlist-status-filter");
const waitlistGrid = document.getElementById("waitlist-grid");
const waitlistPagination = document.getElementById("waitlist-pagination");

const urlProductId = new URLSearchParams(window.location.search).get("product_id");
let currentUser = null;
let waitlistPage = 1;
let countdownTimer = null;
const MAX_PRODUCT_PAGES = 6;
/** @type {Map<string, string>} ürün kimliği -> adı */
const productNames = new Map();

/** Kaydırıcıların 1-5 arası değerleri okunur sözlerle gösterilir. */
const RANGES = [
  [needInput, needVal, ["Hiç", "Az", "Biraz", "Çok", "Mutlaka lazım"]],
  [budgetInput, budgetVal, ["Çok zorlar", "Zorlar", "İdare eder", "Uygun", "Çok rahat"]],
  [usageInput, usageVal, ["Nadiren", "Yılda birkaç kez", "Ayda birkaç kez", "Her hafta", "Her gün"]],
];

function bindRangeLabels() {
  for (const [slider, label, words] of RANGES) {
    const show = () => {
      label.textContent = words[Number(slider.value) - 1];
      slider.setAttribute("aria-valuetext", label.textContent);
    };
    slider.addEventListener("input", show);
    show();
  }
}

/** Seçilen ürünün çizimi, puan çıkana kadar sonuç kutusunda durur. */
function showChosenFigure() {
  const box = document.getElementById("sf-figure");
  if (!box) return;
  const chosen = productNames.get(productSelect.value);
  box.replaceChildren(chosen ? createProductFigure(chosen) : createJarFigure(0));
}

function addProductOption(product) {
  productNames.set(String(product.id), product.name);
  productSelect.appendChild(
    createEl("option", {
      text: `${product.name}, ${formatCurrency(product.price)}${product.store?.name ? ` (${product.store.name})` : ""}`,
      attrs: { value: String(product.id) },
    })
  );
}

async function loadProductsForSelect() {
  try {
    for (let page = 1; page <= MAX_PRODUCT_PAGES; page += 1) {
      const res = await searchProducts({ limit: 50, page });
      for (const product of res.items || []) if (!productNames.has(String(product.id))) addProductOption(product);
      if (!res.pagination?.has_next) break;
    }
    if (urlProductId) {
      if (!productNames.has(urlProductId)) await getPublicProduct(urlProductId).then(addProductOption, () => {});
      productSelect.value = urlProductId;
    }
  } catch {
    // Liste gelmezse form boş kalır; sayfanın kalanı çalışır
  }
  showChosenFigure();
}

async function loadSummary() {
  if (!currentUser || currentUser.role !== "musteri") return;
  try {
    const s = await getSmartFilterSummary();
    document.getElementById("summary-stats").hidden = false;
    if (statSavedTl) statSavedTl.textContent = formatCurrency(s.protected_budget_tl ?? s.prevented_impulse_spend_tl ?? 0);
    if (statEvalCount) statEvalCount.textContent = String(s.total_evaluated_count ?? s.total_evaluations ?? 0);
    if (statWaitActive) statWaitActive.textContent = String(s.active_waitlist_count ?? 0);
    if (statAbandoned) statAbandoned.textContent = String(s.abandoned_count ?? 0);
  } catch {
    // ignore
  }
}

function renderEvaluationResult(data) {
  clearElement(resultBox);

  const tone = ["success", "warning", "danger"].includes(data.badge_token)
    ? data.badge_token
    : "warning";

  const scoreBox = createEl("div", {
    className: "score-box",
    children: [
      createEl("div", {
        className: "score-circle",
        attrs: { "data-tone": tone },
        children: [
          createEl("span", { className: "score-number", text: String(data.score) }),
          createEl("span", { className: "score-max", text: "/ 100" }),
        ],
      }),
      createEl("div", {
        className: "stack",
        attrs: { style: "gap:0.25rem;flex:1" },
        children: [
          createEl("span", { className: `badge badge-${tone}`, text: data.recommendation_label }),
          createEl("strong", { text: `${data.product_name}, ${formatCurrency(data.product_price)}` }),
          createEl("p", { className: "meta-text", text: data.savings_suggestion }),
          data.budget_context?.has_budget ? createEl("p", { className: "meta-text", text: `Bütçen: ${data.budget_context.advisory_message}` }) : null,
        ],
      }),
    ],
  });

  const reasonList = createEl("ul", { attrs: { style: "margin:0;padding-left:1.25rem" } });
  for (const r of data.reasons || []) {
    reasonList.appendChild(createEl("li", { text: r }));
  }

  const actions = createEl("div", { className: "cluster" });
  const waitBtn = createEl("button", {
    className: "btn btn-secondary",
    text: "72 saat beklet",
    attrs: { type: "button" },
  });
  waitBtn.addEventListener("click", async () => {
    waitBtn.disabled = true;
    try {
      await addToWaitlist({
        product_id: data.product_id,
        score_id: data.score_id,
        note: data.user_note || null,
      });
      showToast("Ürün 72 saat bekleyecek, sonra karar senin.", { type: "success" });
      await Promise.all([loadWaitlist(), loadSummary()]);
    } catch (err) {
      showToast(err.message || "Bekleme listesine eklenemedi.", { type: "danger" });
      waitBtn.disabled = false;
    }
  });

  const cartBtn = createEl("button", {
    className: "btn btn-outline",
    text: "Yine de sepete ekle",
    attrs: { type: "button" },
  });
  cartBtn.addEventListener("click", async () => {
    try {
      await addCartItem(data.product_id, 1);
      showToast("Ürün sepete eklendi.", { type: "info" });
    } catch (err) {
      showToast(err.message || "Sepete eklenemedi.", { type: "danger" });
    }
  });

  actions.appendChild(waitBtn);
  actions.appendChild(cartBtn);

  resultBox.appendChild(scoreBox);
  resultBox.appendChild(createEl("h3", { text: "Neden bu puan?", attrs: { style: "margin:0;font-size:1rem" } }));
  resultBox.appendChild(reasonList);
  if (data.waitlist_action_hint) {
    resultBox.appendChild(
      createEl("div", { className: "alert alert-info", text: data.waitlist_action_hint })
    );
  }
  const repairs = data.repair_alternatives || [];
  if (repairs.length > 0) {
    resultBox.appendChild(
      createEl("section", {
        className: "card stack",
        attrs: { "aria-label": "Önce tamir etmeyi dene" },
        children: [
          createEl("h3", { className: "card-heading", text: "Önce tamir etmeyi dene" }),
          ...repairs.map((r) =>
            createEl("p", {
              text: `${r.title}, ${r.store_name}: ${formatCurrency(r.estimated_min_price)} ile ${formatCurrency(r.estimated_max_price)} arası`,
              attrs: { style: "margin:0" },
            })
          ),
          createEl("div", { children: [createEl("a", { className: "btn btn-outline", text: "Tamir rehberine git", attrs: { href: "./tamir-rehberi.html" } })] }),
        ],
      })
    );
  }
  resultBox.appendChild(actions);
}

function formatRemainingCountdown(unlockAtIso) {
  const unlockMs = parseApiDate(unlockAtIso).getTime();
  const diff = unlockMs - Date.now();
  if (Number.isNaN(unlockMs) || diff <= 0) {
    return "72 saat doldu, karar senin";
  }
  const totalSec = Math.floor(diff / 1000);
  const hours = Math.floor(totalSec / 3600);
  const mins = Math.floor((totalSec % 3600) / 60);
  const secs = totalSec % 60;
  return `Kalan süre: ${hours} sa ${String(mins).padStart(2, "0")} dk ${String(secs).padStart(2, "0")} sn`;
}

function updateCountdowns() {
  const nodes = document.querySelectorAll("[data-unlock-at]");
  for (const node of nodes) {
    const iso = node.getAttribute("data-unlock-at");
    if (iso) {
      node.textContent = formatRemainingCountdown(iso);
    }
  }
}

async function loadWaitlist() {
  if (!currentUser || currentUser.role !== "musteri") {
    clearElement(waitlistGrid);
    renderEmptyState(waitlistGrid, {
      title: "Müşteri girişi gerekli",
      description:
        "Bekleme listeni görmek için müşteri hesabınla giriş yap.",
      actionLabel: "Giriş yap",
      actionHref: "./giris.html?next=/suzgec.html",
    });
    return;
  }

  renderSkeletonCards(waitlistGrid, { count: 4, withMedia: false });
  try {
    const res = await listWaitlist({
      page: waitlistPage,
      limit: 10,
      status: waitlistFilter?.value || "",
    });
    const items = res.items || [];
    clearElement(waitlistGrid);

    if (items.length === 0) {
      clearElement(waitlistPagination);
      renderEmptyState(waitlistGrid, {
        title: "Bekleme listen boş",
        description:
          "Kararsız kaldığın ürünü süzgeçten geçir, 72 saat burada beklesin.",
        actionLabel: "Ürünlere bak",
        actionHref: "./kesif.html",
      });
      return;
    }

    for (const item of items) {
      const statusBadgeMap = {
        beklemede: { cls: "badge-warning", label: "Bekliyor" },
        sure_doldu: { cls: "badge-info", label: "Süre doldu, karar senin" },
        vazgecildi: { cls: "badge-success", label: "Vazgeçtin" },
        satin_alindi: { cls: "badge-vitrin", label: "Aldın" },
      };
      const badgeInfo = statusBadgeMap[item.status] || { cls: "badge", label: item.status };

      const children = [
        createEl("div", {
          className: "cluster",
          children: [
            createEl("span", { className: `badge ${badgeInfo.cls}`, text: badgeInfo.label }),
            item.score !== null && item.score !== undefined
              ? createEl("span", { className: "badge", text: `${item.score} puan` })
              : null,
          ],
        }),
        createEl("h3", {
          className: "product-card-title",
          text: `${item.product_name}, ${formatCurrency(item.initial_price)}`,
        }),
      ];

      if (item.status === "beklemede" && item.unlock_at) {
        children.push(
          createEl("p", {
            className: "meta-text",
            text: formatRemainingCountdown(item.unlock_at),
            attrs: { "data-unlock-at": item.unlock_at, style: "font-weight:700" },
          })
        );
      }

      if (item.note) {
        children.push(createEl("p", { className: "meta-text", text: `Not: ${item.note}` }));
      }

      const actions = createEl("div", { className: "card-actions" });
      if (item.status === "beklemede" || item.status === "sure_doldu") {
        const abandonBtn = createEl("button", {
          className: "btn btn-secondary btn-sm",
          text: "Vazgeçtim",
          attrs: { type: "button" },
        });
        abandonBtn.addEventListener("click", async () => {
          try {
            const dec = await decideWaitlistItem(item.id, "vazgecildi");
            showToast(dec.feedback_message || "Vazgeçtin, kararın kaydedildi.", {
              type: "success",
            });
            await Promise.all([loadWaitlist(), loadSummary()]);
          } catch (err) {
            showToast(err.message || "Karar kaydedilemedi.", { type: "danger" });
          }
        });
        actions.appendChild(abandonBtn);

        const buyBtn = createEl("button", {
          className: "btn btn-outline btn-sm",
          text: "Alacağım",
          attrs: { type: "button" },
        });
        buyBtn.addEventListener("click", async () => {
          try {
            const dec = await decideWaitlistItem(item.id, "satin_alindi");
            showToast(dec.feedback_message || "Karar kaydedildi.", { type: "info" });
            await Promise.all([loadWaitlist(), loadSummary()]);
          } catch (err) {
            showToast(err.message || "Karar kaydedilemedi.", { type: "danger" });
          }
        });
        actions.appendChild(buyBtn);
      }

      const delBtn = createEl("button", {
        className: "btn btn-ghost btn-sm",
        text: "Kaldır",
        attrs: { type: "button" },
      });
      delBtn.addEventListener("click", async () => {
        try {
          await deleteWaitlistItem(item.id);
          showToast("Bekleme listenden kaldırıldı.", { type: "info" });
          await Promise.all([loadWaitlist(), loadSummary()]);
        } catch (err) {
          showToast(err.message || "Kaldırılamadı.", { type: "danger" });
        }
      });
      // Vazgeçilen ürünün parası kumbarada sayılır; kaydı silmek birikimi de silerdi
      if (item.status !== "vazgecildi") {
        actions.appendChild(delBtn);
      } else {
        actions.appendChild(
          createEl("a", { className: "btn btn-outline btn-sm", text: "Kumbarama bak", attrs: { href: "./kumbara.html" } })
        );
      }

      children.push(actions);
      waitlistGrid.appendChild(
        createEl("article", {
          className: "card wait-card",
          children: [
            createEl("div", { className: "wait-figure", attrs: { "aria-hidden": "true" }, children: [createProductFigure(item.product_name)] }),
            createEl("div", { className: "stack", children }),
          ],
        })
      );
    }

    if (countdownTimer) clearInterval(countdownTimer);
    countdownTimer = window.setInterval(updateCountdowns, 1000);

    renderPagination(waitlistPagination, res.pagination, (nextPage) => {
      waitlistPage = nextPage;
      loadWaitlist();
    });
  } catch (err) {
    showToast(err.message || "Bekleme listesi yüklenemedi.", { type: "danger" });
  }
}

form?.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!currentUser) {
    showToast("Skorunu görmek için müşteri hesabınla giriş yap.", { type: "warning" });
    window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
    return;
  }
  if (currentUser.role !== "musteri") {
    showToast("Süzgeç müşteri hesabıyla çalışır.", { type: "warning" });
    return;
  }
  const productId = Number(productSelect?.value);
  if (!productId) {
    showToast("Önce bir ürün seç.", { type: "warning" });
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Hesaplanıyor...";

  try {
    const data = await evaluateSmartFilter({
      product_id: productId,
      need_level: Number(needInput.value),
      budget_fit: Number(budgetInput.value),
      usage_frequency: Number(usageInput.value),
      already_own_similar: Boolean(similarInput.checked),
      planned_purchase: Boolean(plannedInput.checked),
      user_note: noteInput.value.trim() || null,
    });
    renderEvaluationResult(data);
    showToast(`Puanın hazır: ${data.score} / 100`, { type: "success" });
    loadSummary();
  } catch (err) {
    showToast(err.message || "Skor hesaplanamadı.", { type: "danger" });
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Sonucu göster";
  }
});

waitlistFilter?.addEventListener("change", () => {
  waitlistPage = 1;
  loadWaitlist();
});

bindRangeLabels();
productSelect.addEventListener("change", showChosenFigure);

initNavbar({ activePage: "suzgec" }).then(async (user) => {
  currentUser = user;
  await loadProductsForSelect();
  await Promise.all([loadSummary(), loadWaitlist()]);
});
