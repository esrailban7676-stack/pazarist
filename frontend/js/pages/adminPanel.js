/**
 * Pazarist Admin Yönetim, İçerik Moderasyonu ve Denetim Kayıtları Sayfa Denetleyicisi
 */
import {
  clearElement,
  createEl,
  formatDateTime,
  requireRoleGuard,
} from "../api/client.js";
import {
  listAdminAuditLogs,
  listAdminReports,
  resolveAdminReport,
} from "../api/security.js";
import { listPendingStores, verifyStore } from "../api/stores.js";
import { renderEmptyState } from "../components/emptyState.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const tabStores = document.getElementById("admin-tab-stores");
const tabReports = document.getElementById("admin-tab-reports");
const tabAudit = document.getElementById("admin-tab-audit");

const panelStores = document.getElementById("admin-panel-stores");
const panelReports = document.getElementById("admin-panel-reports");
const panelAudit = document.getElementById("admin-panel-audit");

const listEl = document.getElementById("admin-stores-list");
const paginationEl = document.getElementById("admin-stores-pagination");
const refreshBtn = document.getElementById("admin-refresh-btn");

const reportsListEl = document.getElementById("admin-reports-list");
const reportsPaginationEl = document.getElementById("admin-reports-pagination");
const reportStatusFilter = document.getElementById("report-status-filter");
const reportTargetFilter = document.getElementById("report-target-filter");

const auditListEl = document.getElementById("admin-audit-list");
const auditPaginationEl = document.getElementById("admin-audit-pagination");
const auditFilterForm = document.getElementById("audit-filter-form");
const auditActionInput = document.getElementById("audit-action-filter");
const auditDateFromInput = document.getElementById("audit-date-from");
const auditDateToInput = document.getElementById("audit-date-to");

let activeTab = "stores";
let storePage = 1;
let reportPage = 1;
let auditPage = 1;

const REPORT_REASON_LABELS = Object.freeze({
  yaniltici_urun: "Yanıltıcı ürün",
  sahte_indirim: "Sahte indirim",
  uygunsuz_yorum: "Uygunsuz yorum",
  kural_disi_magaza: "Kural dışı mağaza",
  diger: "Diğer",
});

const REPORT_STATUS_LABELS = Object.freeze({
  beklemede: "Beklemede",
  onaylandi: "Onaylandı (Pasife Alındı)",
  reddedildi: "Reddedildi",
});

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
    const res = await listPendingStores({ page: storePage, limit: 15 });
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
      storePage = nextPage;
      loadPending();
    });
  } catch (err) {
    showToast(err.message || "Başvurular yüklenemedi.", { type: "danger" });
  }
}

function openResolveReportModal(report, action) {
  const isDeactivate = action === "pasife_al";
  const noteInput = createEl("textarea", {
    className: "textarea",
    attrs: {
      id: "report-resolution-note",
      minlength: 3,
      maxlength: 400,
      placeholder: "Moderasyon karar notunu yazın...",
    },
  });
  const submitBtn = createEl("button", {
    className: isDeactivate ? "btn btn-danger" : "btn btn-outline",
    text: isDeactivate ? "İçeriği Pasife Al" : "Şikâyeti Reddet",
    attrs: { type: "submit" },
  });

  const form = createEl("form", {
    className: "stack",
    children: [
      createEl("p", {
        className: "meta-text",
        text: `Hedef: ${report.target_summary || `${report.target_type} #${report.target_id}`}`,
      }),
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", {
            className: "form-label",
            text: "Karar Notu (İsteğe Bağlı)",
            attrs: { for: "report-resolution-note" },
          }),
          noteInput,
        ],
      }),
      submitBtn,
    ],
  });

  const modal = openModal({
    title: isDeactivate ? "Şikâyeti Onayla ve Pasife Al" : "Şikâyeti Reddet",
    body: form,
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const note = noteInput.value.trim();
    if (note && note.length < 3) {
      showToast("Karar notu en az 3 karakter olmalıdır.", { type: "warning" });
      return;
    }
    submitBtn.disabled = true;
    try {
      await resolveAdminReport(report.id, {
        action,
        resolution_note: note || undefined,
      });
      showToast(
        isDeactivate ? "İçerik pasife alındı." : "Şikâyet reddedildi.",
        { type: isDeactivate ? "success" : "info" }
      );
      modal.close();
      loadReports();
    } catch (err) {
      showToast(err.message || "Moderasyon işlemi tamamlanamadı.", { type: "danger" });
      submitBtn.disabled = false;
    }
  });
}

async function loadReports() {
  renderSkeletonCards(reportsListEl, { count: 4, withMedia: false });
  try {
    const res = await listAdminReports({
      page: reportPage,
      limit: 15,
      status: reportStatusFilter?.value || undefined,
      target_type: reportTargetFilter?.value || undefined,
    });
    const items = res.items || [];
    clearElement(reportsListEl);

    if (items.length === 0) {
      clearElement(reportsPaginationEl);
      renderEmptyState(reportsListEl, {
        title: "İncelenecek içerik şikâyeti yok",
        description: "Seçilen filtrelere uygun şikâyet kaydı bulunmuyor.",
      });
      return;
    }

    for (const rep of items) {
      const cardChildren = [
        createEl("div", {
          className: "cluster",
          attrs: { style: "justify-content:space-between" },
          children: [
            createEl("strong", {
              text: `${rep.target_summary || `${rep.target_type} #${rep.target_id}`}`,
            }),
            createEl("span", {
              className:
                rep.status === "beklemede"
                  ? "badge badge-warning"
                  : rep.status === "onaylandi"
                  ? "badge badge-danger"
                  : "badge",
              text: REPORT_STATUS_LABELS[rep.status] || rep.status,
            }),
          ],
        }),
        createEl("p", {
          className: "meta-text",
          text: `Tür: ${rep.target_type} · Neden: ${REPORT_REASON_LABELS[rep.reason_code] || rep.reason_code} · Bildiren: ${rep.reporter_email || `#${rep.reporter_id}`}`,
        }),
      ];

      if (rep.description) {
        cardChildren.push(createEl("p", { text: rep.description, attrs: { style: "margin:0" } }));
      }
      if (rep.resolution_note) {
        cardChildren.push(
          createEl("p", {
            className: "meta-text",
            text: `Karar Notu: ${rep.resolution_note}`,
            attrs: { style: "margin:0" },
          })
        );
      }
      cardChildren.push(
        createEl("p", {
          className: "meta-text",
          text: `Bildirim Tarihi: ${formatDateTime(rep.created_at)}`,
          attrs: { style: "margin:0" },
        })
      );

      if (rep.status === "beklemede") {
        const deactivateBtn = createEl("button", {
          className: "btn btn-danger btn-sm",
          text: "İçeriği Pasife Al",
          attrs: { type: "button" },
        });
        deactivateBtn.addEventListener("click", () => openResolveReportModal(rep, "pasife_al"));

        const dismissBtn = createEl("button", {
          className: "btn btn-outline btn-sm",
          text: "Reddet",
          attrs: { type: "button" },
        });
        dismissBtn.addEventListener("click", () => openResolveReportModal(rep, "reddet"));

        cardChildren.push(createEl("div", { className: "cluster", children: [deactivateBtn, dismissBtn] }));
      }

      reportsListEl.appendChild(createEl("article", { className: "card stack", children: cardChildren }));
    }

    renderPagination(reportsPaginationEl, res.pagination, (nextPage) => {
      reportPage = nextPage;
      loadReports();
    });
  } catch (err) {
    showToast(err.message || "Şikâyetler yüklenemedi.", { type: "danger" });
  }
}

async function loadAuditLogs() {
  renderSkeletonCards(auditListEl, { count: 4, withMedia: false });
  try {
    const res = await listAdminAuditLogs({
      page: auditPage,
      limit: 20,
      action: auditActionInput?.value.trim() || undefined,
      date_from: auditDateFromInput?.value || undefined,
      date_to: auditDateToInput?.value || undefined,
    });
    const items = res.items || [];
    clearElement(auditListEl);

    if (items.length === 0) {
      clearElement(auditPaginationEl);
      renderEmptyState(auditListEl, {
        title: "Denetim kaydı bulunamadı",
        description: "Seçilen tarih veya olay filtresine uygun denetim kaydı yok.",
      });
      return;
    }

    for (const log of items) {
      const metaText =
        log.metadata && Object.keys(log.metadata).length > 0
          ? JSON.stringify(log.metadata)
          : "";
      const children = [
        createEl("div", {
          className: "cluster",
          attrs: { style: "justify-content:space-between" },
          children: [
            createEl("strong", { text: log.action }),
            createEl("span", { className: "meta-text", text: formatDateTime(log.created_at) }),
          ],
        }),
        createEl("p", {
          className: "meta-text",
          text: `Aktör: ${log.actor_email || (log.actor_user_id ? `#${log.actor_user_id}` : "Anonim")} · Hedef: ${log.target_type || "-"} #${log.target_id ?? "-"} · IP: ${log.ip_address || "-"}`,
          attrs: { style: "margin:0" },
        }),
      ];
      if (metaText) {
        children.push(
          createEl("p", {
            className: "meta-text",
            text: `Detay: ${metaText}`,
            attrs: { style: "margin:0" },
          })
        );
      }
      auditListEl.appendChild(createEl("article", { className: "card stack", children }));
    }

    renderPagination(auditPaginationEl, res.pagination, (nextPage) => {
      auditPage = nextPage;
      loadAuditLogs();
    });
  } catch (err) {
    showToast(err.message || "Denetim kayıtları yüklenemedi.", { type: "danger" });
  }
}

function setAdminTab(nextTab) {
  activeTab = nextTab;
  tabStores?.setAttribute("aria-selected", String(nextTab === "stores"));
  tabReports?.setAttribute("aria-selected", String(nextTab === "reports"));
  tabAudit?.setAttribute("aria-selected", String(nextTab === "audit"));

  if (panelStores) panelStores.hidden = nextTab !== "stores";
  if (panelReports) panelReports.hidden = nextTab !== "reports";
  if (panelAudit) panelAudit.hidden = nextTab !== "audit";

  if (nextTab === "stores") loadPending();
  else if (nextTab === "reports") loadReports();
  else loadAuditLogs();
}

tabStores?.addEventListener("click", () => setAdminTab("stores"));
tabReports?.addEventListener("click", () => setAdminTab("reports"));
tabAudit?.addEventListener("click", () => setAdminTab("audit"));

reportStatusFilter?.addEventListener("change", () => {
  reportPage = 1;
  loadReports();
});
reportTargetFilter?.addEventListener("change", () => {
  reportPage = 1;
  loadReports();
});
auditFilterForm?.addEventListener("submit", (e) => {
  e.preventDefault();
  auditPage = 1;
  loadAuditLogs();
});

refreshBtn?.addEventListener("click", () => setAdminTab(activeTab));

requireRoleGuard(["admin"]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "admin" });
  setAdminTab("stores");
});
