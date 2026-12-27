/**
 * Pazarist Müşteri Sipariş Takibi ve Değerlendirme Denetleyicisi
 */
import {
  clearElement,
  createEl,
  formatCurrency,
  formatDateTime,
  requireRoleGuard,
} from "../api/client.js";
import { cancelMyOrder, createOrderReview, listMyOrders } from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const listEl = document.getElementById("orders-list");
const paginationEl = document.getElementById("orders-pagination");
const statusFilter = document.getElementById("orders-status-filter");

let page = 1;

const TIMELINE_STEPS = [
  { key: "beklemede", label: "Sipariş Alındı" },
  { key: "onaylandi", label: "Onaylandı" },
  { key: "hazirlaniyor", label: "Hazırlanıyor" },
  { key: "teslime_hazir", label: "Teslime Hazır" },
  { key: "tamamlandi", label: "Tamamlandı" },
];

function buildTimeline(currentStatus) {
  const ul = createEl("ul", { className: "timeline", attrs: { "aria-label": "Sipariş süreci" } });
  if (currentStatus === "iptal") {
    ul.appendChild(
      createEl("li", { className: "timeline-step is-cancelled", text: "Sipariş İptal Edildi" })
    );
    return ul;
  }

  const currentIndex = TIMELINE_STEPS.findIndex((s) => s.key === currentStatus);
  TIMELINE_STEPS.forEach((step, idx) => {
    let cls = "timeline-step";
    if (idx < currentIndex) cls += " is-done";
    else if (idx === currentIndex) cls += " is-current";
    ul.appendChild(createEl("li", { className: cls, text: step.label }));
  });
  return ul;
}

function openReviewModal(order) {
  const ratingSelect = createEl("select", {
    className: "select",
    attrs: { id: "review-rating" },
    children: [
      createEl("option", { text: "5 yıldız, mükemmel", attrs: { value: "5" } }),
      createEl("option", { text: "4 yıldız, çok iyi", attrs: { value: "4" } }),
      createEl("option", { text: "3 yıldız, orta", attrs: { value: "3" } }),
      createEl("option", { text: "2 yıldız, daha iyi olabilir", attrs: { value: "2" } }),
      createEl("option", { text: "1 yıldız, memnun kalmadım", attrs: { value: "1" } }),
    ],
  });

  const commentInput = createEl("textarea", {
    className: "textarea",
    attrs: {
      id: "review-comment",
      minlength: 5,
      maxlength: 800,
      placeholder: "Ürün ve dükkân nasıldı?",
    },
  });

  const submitBtn = createEl("button", {
    className: "btn",
    text: "Yorumu yayınla",
    attrs: { type: "submit" },
  });

  const form = createEl("form", {
    className: "stack",
    children: [
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", { className: "form-label", text: "Puanın", attrs: { for: "review-rating" } }),
          ratingSelect,
        ],
      }),
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", { className: "form-label", text: "Yorumun", attrs: { for: "review-comment" } }),
          commentInput,
        ],
      }),
      submitBtn,
    ],
  });

  const modal = openModal({
    title: `${order.store_name} nasıldı?`,
    body: form,
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const comment = commentInput.value.trim();
    if (comment.length < 5) {
      showToast("Yorumun en az 5 karakter olmalı.", { type: "warning" });
      return;
    }
    submitBtn.disabled = true;
    try {
      const res = await createOrderReview(order.id, {
        rating: Number(ratingSelect.value),
        comment,
      });
      showToast("Değerlendirmen yayınlandı.", { type: "success" });
      modal.close();
      loadOrders();
    } catch (err) {
      showToast(err.message || "Değerlendirme gönderilemedi.", { type: "danger" });
      submitBtn.disabled = false;
    }
  });
}

async function loadOrders() {
  renderSkeletonCards(listEl, { count: 4, withMedia: false });
  try {
    const res = await listMyOrders({
      page,
      limit: 10,
      status: statusFilter?.value || "",
    });
    const items = res.items || [];
    clearElement(listEl);

    if (items.length === 0) {
      clearElement(paginationEl);
      renderEmptyState(listEl, {
        title: "Sipariş bulunamadı",
        description: "Bu listede henüz siparişin yok.",
        actionLabel: "Dükkânları gez",
        actionHref: "./kesif.html",
      });
      return;
    }

    for (const order of items) {
      const itemsSummary = (order.items || [])
        .map((it) => `${it.product_name_snapshot} × ${it.quantity}`)
        .join(", ");

      const actions = createEl("div", { className: "cluster" });
      if (order.status === "beklemede") {
        const cancelBtn = createEl("button", {
          className: "btn btn-danger btn-sm",
          text: "Siparişi iptal et",
          attrs: { type: "button" },
        });
        cancelBtn.addEventListener("click", async () => {
          cancelBtn.disabled = true;
          try {
            const cRes = await cancelMyOrder(order.id);
            showToast("Sipariş iptal edildi.", { type: "info" });
            loadOrders();
          } catch (err) {
            showToast(err.message || "Sipariş iptal edilemedi.", { type: "danger" });
            cancelBtn.disabled = false;
          }
        });
        actions.appendChild(cancelBtn);
      }

      if (order.status === "tamamlandi") {
        const reviewBtn = createEl("button", {
          className: "btn btn-secondary btn-sm",
          text: "Değerlendir",
          attrs: { type: "button" },
        });
        reviewBtn.addEventListener("click", () => openReviewModal(order));
        actions.appendChild(reviewBtn);
      }

      const cardChildren = [
        createEl("div", {
          className: "cluster",
          attrs: { style: "justify-content:space-between" },
          children: [
            createEl("div", {
              className: "cluster",
              children: [
                createEl("strong", { text: `${order.store_name}, sipariş ${order.id}` }),
                createEl("span", { className: "badge badge-info", text: order.status_label || order.status }),
              ],
            }),
            createEl("strong", {
              className: "product-price",
              text: formatCurrency(order.total_amount),
            }),
          ],
        }),
        createEl("p", { className: "meta-text", text: `Tarih: ${formatDateTime(order.created_at)}` }),
        itemsSummary ? createEl("p", { text: `Ürünler: ${itemsSummary}`, attrs: { style: "margin:0" } }) : null,
      ];

      if (order.payment_method_label && order.status !== "iptal") {
        cardChildren.push(createEl("p", { className: "meta-text", text: `Ödeme: ${order.payment_method_label}` }));
      }

      if (order.pickup_code && order.status !== "tamamlandi" && order.status !== "iptal") {
        cardChildren.push(
          createEl("div", {
            className: "alert alert-success",
            text: `Teslim alırken bu kodu göster: ${order.pickup_code}`,
          })
        );
      } else if (order.delivery_address) {
        cardChildren.push(
          createEl("p", {
            className: "meta-text",
            text: `Teslimat Adresi: ${order.delivery_address}`,
          })
        );
      }

      cardChildren.push(buildTimeline(order.status));
      if (actions.childNodes.length > 0) {
        cardChildren.push(actions);
      }

      listEl.appendChild(createEl("article", { className: "card card-lg stack", children: cardChildren }));
    }

    renderPagination(paginationEl, res.pagination, (nextPage) => {
      page = nextPage;
      loadOrders();
    });
  } catch (err) {
    showToast(err.message || "Siparişler yüklenemedi.", { type: "danger" });
  }
}

statusFilter?.addEventListener("change", () => {
  page = 1;
  loadOrders();
});

requireRoleGuard(["musteri"]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "orders" });
  loadOrders();
});
