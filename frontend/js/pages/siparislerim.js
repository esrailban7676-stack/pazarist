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
import { createProductFigure } from "../components/productFigure.js";
import { showToast } from "../components/toast.js";
import { confirmButton } from "../utils/ui.js";

const listEl = document.getElementById("orders-list");
const paginationEl = document.getElementById("orders-pagination");
const statusFilter = document.getElementById("orders-status-filter");

let page = 1;

const STEPS = [
  ["beklemede", "Alındı"],
  ["onaylandi", "Onaylandı"],
  ["hazirlaniyor", "Hazırlanıyor"],
  ["teslime_hazir", "Hazır"],
  ["tamamlandi", "Teslim edildi"],
];

/** Süren siparişin nerede olduğunu gösteren yol çizgisi. */
function buildProgress(status) {
  const current = STEPS.findIndex(([key]) => key === status);
  return createEl("ol", {
    className: "order-steps",
    attrs: { "aria-label": "Sipariş nerede?" },
    children: STEPS.map(([, label], i) =>
      createEl("li", {
        className: i < current ? "is-done" : i === current ? "is-current" : "",
        text: label,
        attrs: { "aria-current": i === current ? "step" : null },
      })
    ),
  });
}

/** Siparişteki ürünlerin çizimleri; dörtten fazlası sayıyla yazılır. */
function buildPictures(items) {
  const extra = items.length - 3;
  return createEl("div", {
    className: "order-pictures",
    attrs: { "aria-hidden": "true" },
    children: [
      ...items.slice(0, 3).map((item) => createProductFigure(item.product_name_snapshot)),
      extra > 0 ? createEl("span", { text: `+${extra}` }) : null,
    ],
  });
}

function orderCard(order) {
  const items = order.items || [];
  const isOpen = !["tamamlandi", "iptal"].includes(order.status);
  const actions = [];
  if (order.can_customer_cancel) {
    actions.push(
      confirmButton("Siparişi iptal et", "Evet, iptal et", async (el) => {
        el.disabled = true;
        try {
          await cancelMyOrder(order.id);
          showToast("Sipariş iptal edildi.", { type: "info" });
          loadOrders();
        } catch (err) {
          showToast(err.message || "Sipariş iptal edilemedi.", { type: "danger" });
          el.disabled = false;
        }
      })
    );
  }
  if (order.status === "tamamlandi" && !order.has_review) {
    const review = createEl("button", { className: "btn", text: "Değerlendir", attrs: { type: "button" } });
    review.addEventListener("click", () => openReviewModal(order));
    actions.push(review);
  }

  return createEl("article", {
    className: isOpen ? "order-card is-open" : "order-card",
    children: [
      buildPictures(items),
      createEl("div", {
        className: "order-main",
        children: [
          createEl("h2", {
            children: [
              createEl("a", { text: order.store_name, attrs: { href: `./magaza.html?slug=${encodeURIComponent(order.store_slug)}` } }),
            ],
          }),
          createEl("p", { text: items.map((it) => (it.quantity > 1 ? `${it.quantity} ${it.product_name_snapshot}` : it.product_name_snapshot)).join(", ") }),
          createEl("p", {
            className: "meta-text",
            text: [formatDateTime(order.created_at), order.status !== "iptal" && order.payment_method_label, order.order_number].filter(Boolean).join(", "),
          }),
          order.delivery_address ? createEl("p", { className: "meta-text", text: `Teslimat adresi: ${order.delivery_address}` }) : null,
        ],
      }),
      createEl("div", {
        className: "order-side",
        children: [
          createEl("strong", { className: "order-total", text: formatCurrency(order.total_amount) }),
          createEl("span", {
            className: `badge ${order.status === "iptal" ? "badge-danger" : order.status === "tamamlandi" ? "badge-success" : "badge-info"}`,
            text: order.has_review ? "Değerlendirdin" : order.status_label || order.status,
          }),
        ],
      }),
      isOpen ? buildProgress(order.status) : null,
      isOpen && order.pickup_code
        ? createEl("p", {
            className: "order-code",
            children: [createEl("span", { text: "Dükkânda bu kodu göster" }), createEl("strong", { text: order.pickup_code })],
          })
        : null,
      actions.length ? createEl("div", { className: "cluster order-actions", children: actions }) : null,
    ],
  });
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
        title: statusFilter?.value ? "Bu durumda siparişin yok" : "Henüz siparişin yok",
        description: "Beğendiğini sepete at, hazır olunca dükkândan al.",
        actionLabel: "Dükkânları gez",
        actionHref: "./kesif.html",
      });
      return;
    }

    listEl.append(...items.map(orderCard));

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
