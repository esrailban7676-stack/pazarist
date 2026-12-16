/**
 * Pazarist Bildirim Merkezi Sayfa Denetleyicisi
 */
import {
  clearElement,
  createEl,
  formatDateTime,
  requireRoleGuard,
} from "../api/client.js";
import {
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const listEl = document.getElementById("notifications-list");
const paginationEl = document.getElementById("notifications-pagination");
const unreadCheckbox = document.getElementById("notif-unread-only");
const readAllBtn = document.getElementById("notif-read-all-btn");

let page = 1;

async function loadNotifications() {
  renderSkeletonCards(listEl, { count: 4, withMedia: false });
  try {
    const res = await listNotifications({
      page,
      limit: 15,
      unread_only: Boolean(unreadCheckbox?.checked),
    });
    const items = res.items || [];
    clearElement(listEl);

    if (items.length === 0) {
      clearElement(paginationEl);
      renderEmptyState(listEl, {
        title: unreadCheckbox?.checked
          ? "Okunmamış bildiriminiz yok"
          : "Henüz bildiriminiz bulunmuyor",
        description: "Sipariş durumları ve esnaf yanıtları burada listelenir.",
      });
      return;
    }

    for (const notif of items) {
      const readBtn = !notif.is_read
        ? createEl("button", {
            className: "btn btn-outline btn-sm",
            text: "Okundu İşaretle",
            attrs: { type: "button" },
          })
        : null;

      if (readBtn) {
        readBtn.addEventListener("click", async () => {
          try {
            await markNotificationRead(notif.id);
            showToast("Bildirim okundu olarak işaretlendi.", { type: "success" });
            loadNotifications();
          } catch (err) {
            showToast(err.message || "İşlem başarısız.", { type: "danger" });
          }
        });
      }

      listEl.appendChild(
        createEl("article", {
          className: "card",
          children: [
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [
                createEl("div", {
                  className: "stack",
                  attrs: { style: "gap:0.25rem" },
                  children: [
                    createEl("div", {
                      className: "cluster",
                      children: [
                        createEl("span", {
                          className: notif.is_read ? "badge" : "badge badge-vitrin",
                          text: notif.is_read ? "Okundu" : "Yeni",
                        }),
                        createEl("strong", { text: notif.title }),
                        createEl("span", {
                          className: "meta-text",
                          text: formatDateTime(notif.created_at),
                        }),
                      ],
                    }),
                    createEl("p", { text: notif.message, attrs: { style: "margin:0" } }),
                  ],
                }),
                readBtn,
              ],
            }),
          ],
        })
      );
    }

    renderPagination(paginationEl, res.pagination, (nextPage) => {
      page = nextPage;
      loadNotifications();
    });
  } catch (err) {
    showToast(err.message || "Bildirimler yüklenemedi.", { type: "danger" });
  }
}

unreadCheckbox?.addEventListener("change", () => {
  page = 1;
  loadNotifications();
});

readAllBtn?.addEventListener("click", async () => {
  try {
    const res = await markAllNotificationsRead();
    showToast(res.message || "Tüm bildirimler okundu.", { type: "success" });
    loadNotifications();
  } catch (err) {
    showToast(err.message || "İşlem tamamlanamadı.", { type: "danger" });
  }
});

requireRoleGuard(["musteri", "esnaf", "admin"]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "notifications" });
  loadNotifications();
});
