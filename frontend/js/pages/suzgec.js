/**
 * Pazarist Akıllı Ürün Süzgeci & 72 Saat Bekleme Listesi Denetleyicisi
 */
import { clearElement, createEl, formatCurrency } from "../api/client.js";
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

function bindRangeLabels() {
  needInput?.addEventListener("input", () => {
    if (needVal) needVal.textContent = needInput.value;
  });
  budgetInput?.addEventListener("input", () => {
    if (budgetVal) budgetVal.textContent = budgetInput.value;
  });
  usageInput?.addEventListener("input", () => {
    if (usageVal) usageVal.textContent = usageInput.value;
  });
}

async function loadProductsForSelect() {
  try {
    const res = await searchProducts({ limit: 30, page: 1 });
    const items = res.items || [];
    for (const p of items) {
      productSelect.appendChild(
        createEl("option", {
          text: `${p.name} — ${formatCurrency(p.price)} (${p.store_name || "Esnaf"})`,
          attrs: { value: String(p.id) },
        })
      );
    }

    if (urlProductId) {
      const hasOption = Array.from(productSelect.options).some((o) => o.value === urlProductId);
      if (!hasOption) {
        try {
          const p = await getPublicProduct(urlProductId);
          productSelect.appendChild(
            createEl("option", {
              text: `${p.name} — ${formatCurrency(p.price)}`,
              attrs: { value: String(p.id) },
            })
          );
        } catch {
          // ignore
        }
      }
      productSelect.value = urlProductId;
    }
  } catch {
    // ignore
  }
}

async function loadSummary() {
  if (!currentUser || currentUser.role !== "musteri") return;
  try {
    const s = await getSmartFilterSummary();
    if (statSavedTl) statSavedTl.textContent = formatCurrency(s.prevented_impulse_spend_tl ?? 0);
    if (statEvalCount) statEvalCount.textContent = String(s.total_evaluations ?? 0);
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
          createEl("strong", { text: `${data.product_name} (${formatCurrency(data.product_price)})` }),
          createEl("p", { className: "meta-text", text: data.savings_suggestion }),
          data.budget_context?.has_budget
            ? createEl("p", {
                className: "meta-text",
                text: `Aylık Bütçe Durumu: ${data.budget_context.advisory_message}`,
                attrs: { style: "font-weight:600" },
              })
            : null,
        ].filter(Boolean),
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
    text: "72 Saat Bekleme Listesine Ekle",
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
      showToast("Ürün 72 Saat Bekleme Listenize kilitlendi.", { type: "success" });
      await Promise.all([loadWaitlist(), loadSummary()]);
    } catch (err) {
      showToast(err.message || "Bekleme listesine eklenemedi.", { type: "danger" });
      waitBtn.disabled = false;
    }
  });

  const cartBtn = createEl("button", {
    className: "btn btn-outline",
    text: "Yine de Sepete Ekle",
    attrs: { type: "button" },
  });
  cartBtn.addEventListener("click", async () => {
    try {
      const res = await addCartItem(data.product_id, 1);
      showToast(res.message || "Ürün sepete eklendi.", { type: "info" });
    } catch (err) {
      showToast(err.message || "Sepete eklenemedi.", { type: "danger" });
    }
  });

  actions.appendChild(waitBtn);
  actions.appendChild(cartBtn);

  resultBox.appendChild(scoreBox);
  resultBox.appendChild(createEl("h3", { text: "Skorlama Gerekçeleri", attrs: { style: "margin:0;font-size:1rem" } }));
  resultBox.appendChild(reasonList);
  if (data.waitlist_action_hint) {
    resultBox.appendChild(
      createEl("div", { className: "alert alert-info", text: data.waitlist_action_hint })
    );
  }

  if (Array.isArray(data.repair_alternatives) && data.repair_alternatives.length > 0) {
    const repairBox = createEl("div", {
      className: "card stack",
      attrs: { "aria-label": "Önce Tamir Et / Yenile Önerileri" },
    });
    repairBox.appendChild(
      createEl("h3", {
        text: "Önce Tamir Et / Yenile — Mahallenizdeki Ustalar",
        attrs: { style: "margin:0;font-size:1rem" },
      })
    );
    if (data.repair_hint_message) {
      repairBox.appendChild(
        createEl("p", {
          className: "text-muted",
          text: data.repair_hint_message,
          attrs: { style: "margin:0" },
        })
      );
    }
    const list = createEl("ul", { className: "stack", attrs: { style: "margin:0;padding-left:18px" } });
    for (const alt of data.repair_alternatives) {
      const li = createEl("li", {
        text: `${alt.title} — ${alt.store_name} (${alt.store_district}/${alt.store_neighborhood}) · Tahmini ${alt.estimated_min_price}–${alt.estimated_max_price} TL (${alt.turnaround_days} gün)`,
      });
      list.appendChild(li);
    }
    repairBox.appendChild(list);
    repairBox.appendChild(
      createEl("a", {
        className: "btn btn-outline btn-sm",
        text: "Tamir Rehberinde Randevu Al",
        attrs: { href: "./tamir-rehberi.html" },
      })
    );
    resultBox.appendChild(repairBox);
  }

  resultBox.appendChild(actions);
}

function formatRemainingCountdown(unlockAtIso) {
  const unlockMs = new Date(unlockAtIso).getTime();
  const diff = unlockMs - Date.now();
  if (Number.isNaN(unlockMs) || diff <= 0) {
    return "72 saat tamamlandı — karar verebilirsiniz";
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
        "72 Saat Bekleme Listenizi görüntülemek ve yönetmek için müşteri hesabınızla giriş yapın.",
      actionLabel: "Giriş Yap",
      actionHref: "./giris.html?next=./suzgec.html",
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
        title: "Bekleme listeniz boş",
        description:
          "İhtiyacından emin olmadığınız ürünleri Akıllı Süzgeç ile değerlendirip 72 saatliğine buraya ekleyebilirsiniz.",
        actionLabel: "Ürünleri Keşfet",
        actionHref: "./kesif.html",
      });
      return;
    }

    for (const item of items) {
      const statusBadgeMap = {
        beklemede: { cls: "badge-warning", label: "72 Saat Beklemede" },
        sure_doldu: { cls: "badge-info", label: "Süre Doldu — Karar Bekliyor" },
        vazgecildi: { cls: "badge-success", label: "Vazgeçildi (Tasarruf)" },
        satin_alindi: { cls: "badge-vitrin", label: "Satın Alındı" },
      };
      const badgeInfo = statusBadgeMap[item.status] || { cls: "badge", label: item.status };

      const children = [
        createEl("div", {
          className: "cluster",
          children: [
            createEl("span", { className: `badge ${badgeInfo.cls}`, text: badgeInfo.label }),
            item.score !== null && item.score !== undefined
              ? createEl("span", { className: "badge", text: `Skor: ${item.score}/100` })
              : null,
          ],
        }),
        createEl("h3", {
          className: "product-card-title",
          text: `${item.product_name} — ${formatCurrency(item.product_price)}`,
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
          text: "Vazgeçtim (Tasarruf Et)",
          attrs: { type: "button" },
        });
        abandonBtn.addEventListener("click", async () => {
          try {
            const dec = await decideWaitlistItem(item.id, "vazgecildi");
            showToast(dec.feedback_message || "Vazgeçme kararınız kaydedildi.", {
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
          text: "Satın Almaya Karar Verdim",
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
          showToast("Kayıt bekleme listenizden kaldırıldı.", { type: "info" });
          await Promise.all([loadWaitlist(), loadSummary()]);
        } catch (err) {
          showToast(err.message || "Kaldırılamadı.", { type: "danger" });
        }
      });
      actions.appendChild(delBtn);

      children.push(actions);
      waitlistGrid.appendChild(createEl("article", { className: "card stack", children }));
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
    showToast("Skor hesaplamak için müşteri hesabınızla giriş yapmalısınız.", { type: "warning" });
    window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
    return;
  }
  if (currentUser.role !== "musteri") {
    showToast("Akıllı Ürün Süzgeci yalnızca müşteri hesapları içindir.", { type: "warning" });
    return;
  }
  const productId = Number(productSelect?.value);
  if (!productId) {
    showToast("Lütfen değerlendirilecek bir ürün seçin.", { type: "warning" });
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
    showToast(`Bilinçli Satın Alma Skoru: ${data.score}/100`, { type: "success" });
    loadSummary();
  } catch (err) {
    showToast(err.message || "Skor hesaplanamadı.", { type: "danger" });
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Bilinçli Satın Alma Skorunu Hesapla";
  }
});

waitlistFilter?.addEventListener("change", () => {
  waitlistPage = 1;
  loadWaitlist();
});

bindRangeLabels();

initNavbar({ activePage: "suzgec" }).then(async (user) => {
  currentUser = user;
  await loadProductsForSelect();
  await Promise.all([loadSummary(), loadWaitlist()]);
});
