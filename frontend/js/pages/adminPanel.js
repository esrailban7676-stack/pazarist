/**
 * Pazarist Admin Doğrulama Ekranı Denetleyicisi
 */
import {
  clearElement,
  createEl,
  formatDateTime,
  requireRoleGuard,
} from "../api/client.js";
import { listPendingStores, verifyStore } from "../api/stores.js";
import { renderEmptyState } from "../components/emptyState.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const listEl = document.getElementById("admin-stores-list");
const paginationEl = document.getElementById("admin-stores-pagination");
const refreshBtn = document.getElementById("admin-refresh-btn");

let page = 1;

function openRejectModal(store) {
  const reasonInput = createEl("textarea", {
    className: "textarea",
    attrs: {
      id: "reject-reason-input",
      minlength: 5,
      maxlength: 300,
      placeholder: "Reddetme gerekçesini yazın (örn: Açık adres bilgisi eksik)...",
    },
  });
  const submitBtn = createEl("button", {
    className: "btn btn-danger",
    text: "Başvuruyu Reddet",
    attrs: { type: "submit" },
  });
  const form = createEl("form", {
    className: "stack",
    children: [
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", {
            className: "form-label",
            text: "Gerekçe",
            attrs: { for: "reject-reason-input" },
          }),
          reasonInput,
        ],
      }),
      submitBtn,
    ],
  });

  const modal = openModal({
    title: `${store.name} — Başvuruyu Reddet`,
    body: form,
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const reason = reasonInput.value.trim();
    if (reason.length < 5) {
      showToast("Lütfen en az 5 karakterlik bir reddetme gerekçesi girin.", { type: "warning" });
      return;
    }
    submitBtn.disabled = true;
    try {
      await verifyStore(store.id, {
        status: "reddedildi",
        rejection_reason: reason,
      });
      showToast(`${store.name} başvurusu reddedildi.`, { type: "info" });
      modal.close();
      loadPending();
    } catch (err) {
      showToast(err.message || "İşlem tamamlanamadı.", { type: "danger" });
      submitBtn.disabled = false;
    }
  });
}

async function loadPending() {
  renderSkeletonCards(listEl, { count: 4, withMedia: false });
  try {
    const res = await listPendingStores({ page, limit: 15 });
    const items = res.items || [];
    clearElement(listEl);

    if (items.length === 0) {
      clearElement(paginationEl);
      renderEmptyState(listEl, {
        title: "Onay bekleyen esnaf başvurusu yok",
        description: "Tüm yerel esnaf mağaza başvuruları incelenmiş durumda.",
      });
      return;
    }

    for (const store of items) {
      const approveBtn = createEl("button", {
        className: "btn btn-secondary btn-sm",
        text: "Onayla ve Yayına Al",
        attrs: { type: "button" },
      });
      approveBtn.addEventListener("click", async () => {
        approveBtn.disabled = true;
        try {
          await verifyStore(store.id, { status: "onaylandi" });
          showToast(`${store.name} doğrulandı ve yayına alındı.`, { type: "success" });
          loadPending();
        } catch (err) {
          showToast(err.message || "Onay işlemi başarısız.", { type: "danger" });
          approveBtn.disabled = false;
        }
      });

      const rejectBtn = createEl("button", {
        className: "btn btn-danger btn-sm",
        text: "Gerekçeli Reddet",
        attrs: { type: "button" },
      });
      rejectBtn.addEventListener("click", () => openRejectModal(store));

      listEl.appendChild(
        createEl("article", {
          className: "card card-lg stack",
          children: [
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [
                createEl("strong", { text: store.name }),
                createEl("span", { className: "badge badge-warning", text: "Onay Bekliyor" }),
              ],
            }),
            createEl("p", {
              className: "meta-text",
              text: `Konum: ${store.neighborhood}, ${store.district}, ${store.city} · Adres: ${store.address}`,
            }),
            createEl("p", {
              className: "meta-text",
              text: `Başvuru Tarihi: ${formatDateTime(store.created_at)}`,
            }),
            createEl("div", { className: "cluster", children: [approveBtn, rejectBtn] }),
          ],
        })
      );
    }

    renderPagination(paginationEl, res.pagination, (nextPage) => {
      page = nextPage;
      loadPending();
    });
  } catch (err) {
    showToast(err.message || "Başvurular yüklenemedi.", { type: "danger" });
  }
}

refreshBtn?.addEventListener("click", loadPending);

requireRoleGuard(["admin"]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "admin" });
  loadPending();
});
