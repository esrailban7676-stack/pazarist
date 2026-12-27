/**
 * Pazarist Yönetim Paneli: özet, başvurular, kullanıcılar, kategoriler ve mesajlar
 */
import { adminCreateCategory, adminUpdateCategory } from "../api/catalog.js";
import { apiGet, apiPatch, buildQueryString, createEl, formatCurrency, formatDateTime, requireRoleGuard } from "../api/client.js";
import { adminAddCollectionItem, adminCreateCollection, listCollections } from "../api/community.js";
import { searchProducts } from "../api/search.js";
import { listAdminAuditLogs, listAdminReports, resolveAdminReport } from "../api/security.js";
import { listPendingStores, verifyStore } from "../api/stores.js";
import { renderEmptyState } from "../components/emptyState.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";
import { ADMIN_ENDPOINTS } from "../config.js";
import { debounce } from "../utils/debounce.js";
import { errorText } from "../utils/forms.js";
import { field, input, meta, select, simpleForm, textarea } from "../utils/ui.js";

const view = document.getElementById("admin-view");
const summaryEl = document.getElementById("admin-summary");
const tabButtons = [...document.querySelectorAll("[data-tab]")];
const AUTH = { auth: true };
const ROLE_TEXT = { musteri: "Müşteri", esnaf: "Esnaf", admin: "Yönetici" };
let currentUser = null;

const button = (text, look, onClick, label) => {
  const el = createEl("button", { className: `btn ${look}`, text, attrs: { type: "button", "aria-label": label } });
  el.addEventListener("click", onClick);
  return el;
};

async function loadSummary() {
  try {
    const { data } = await apiGet(ADMIN_ENDPOINTS.summary, AUTH);
    const cards = [
      ["Yayındaki dükkân", data.live_store_count, `${data.pending_store_count} başvuru bekliyor`],
      ["Kullanıcı", data.customer_count + data.merchant_count, `${data.customer_count} müşteri, ${data.merchant_count} esnaf`],
      ["Satıştaki ürün", data.product_count, `${data.unread_message_count} okunmamış mesaj`],
      ["Sipariş", data.order_count, `Tamamlanan: ${formatCurrency(data.completed_revenue)}`],
    ];
    summaryEl.replaceChildren(
      ...cards.map(([label, value, hint]) =>
        createEl("article", {
          className: "stat-card",
          children: [
            createEl("p", { className: "stat-label", text: label }),
            createEl("p", { className: "stat-value", text: value }),
            createEl("p", { className: "stat-hint", text: hint }),
          ],
        })
      )
    );
  } catch {
    // Özet gelmezse sekmeler yine çalışır
  }
}

/** İşlemi yapar, sonucu bildirir, listeyi ve özeti yeniler. */
async function act(el, request, message, reload) {
  el.disabled = true;
  try {
    await request();
    showToast(message, { type: "success" });
    loadSummary();
    await reload();
  } catch (err) {
    showToast(errorText(err), { type: "danger" });
    el.disabled = false;
  }
}

/** Liste + sayfalama iskeleti. Her sekme yalnızca satırını çizer. */
function pagedList(fetchPage, drawRow, empty) {
  const list = createEl("div", { className: "stack" });
  const pager = createEl("div");
  let page = 1;
  let request = 0;
  const load = async () => {
    const mine = (request += 1);
    renderSkeletonCards(list, { count: 4, withMedia: false });
    try {
      const res = await fetchPage(page);
      if (mine !== request) return;
      if (res.items.length === 0 && page > 1) {
        page -= 1;
        await load();
        return;
      }
      if (res.items.length === 0) renderEmptyState(list, empty);
      else list.replaceChildren(...res.items.map((item) => drawRow(item, load)));
      renderPagination(pager, res.pagination, (next) => {
        page = next;
        load();
      });
    } catch (err) {
      if (mine !== request) return;
      renderEmptyState(list, { title: "Liste yüklenemedi", description: errorText(err), actionLabel: "Tekrar dene", onAction: load });
    }
  };
  return {
    nodes: [list, pager],
    load,
    reset: () => {
      page = 1;
      load();
    },
  };
}

/* ---------- Başvurular ---------- */
function openRejectModal(store, reload) {
  const reason = createEl("textarea", {
    className: "textarea",
    attrs: { id: "reject-reason", maxlength: 300, placeholder: "Örneğin: Açık adres eksik, kapı numarasını da yaz." },
  });
  const error = createEl("p", { className: "form-error", attrs: { role: "alert", hidden: true } });
  const send = createEl("button", { className: "btn btn-danger", text: "Reddet", attrs: { type: "submit" } });
  const form = createEl("form", {
    className: "stack",
    children: [
      createEl("label", { className: "form-label", text: "Esnafa ne düzeltmesi gerektiğini yaz", attrs: { for: "reject-reason" } }),
      reason,
      error,
      send,
    ],
  });
  const modal = openModal({ title: `${store.name} başvurusunu reddet`, body: form });
  reason.focus();
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = reason.value.trim();
    error.hidden = text.length >= 10;
    error.textContent = "Gerekçe en az 10 karakter olmalı.";
    if (text.length < 10) return;
    await act(send, () => verifyStore(store.id, { status: "reddedildi", rejection_reason: text }), "Başvuru reddedildi.", () => {
      modal.close();
      return reload();
    });
  });
}

function showStores() {
  const list = pagedList(
    (page) => listPendingStores({ page, limit: 15 }),
    (store, reload) =>
      createEl("article", {
        className: "row-card",
        children: [
          createEl("div", {
            children: [
              createEl("strong", { text: store.name }),
              createEl("p", { className: "meta-text", text: `${store.address}, ${store.neighborhood}, ${store.district} / ${store.city}` }),
              createEl("p", { className: "meta-text", text: [store.primary_category?.name, formatDateTime(store.created_at)].filter(Boolean).join(", ") }),
            ],
          }),
          button("Onayla", "", (e) => act(e.currentTarget, () => verifyStore(store.id, { status: "onaylandi" }), `${store.name} yayında.`, reload), `${store.name} başvurusunu onayla`),
          button("Reddet", "btn-outline", () => openRejectModal(store, reload), `${store.name} başvurusunu reddet`),
        ],
      }),
    { title: "Bekleyen başvuru yok", description: "Yeni bir esnaf dükkân açınca burada görünür." }
  );
  view.replaceChildren(...list.nodes);
  list.load();
}

/* ---------- Kullanıcılar ---------- */
function showUsers() {
  const search = createEl("input", { className: "input", attrs: { id: "user-search", type: "search", placeholder: "Ad ya da e-posta" } });
  const role = createEl("select", {
    className: "select",
    attrs: { id: "user-role" },
    children: [["", "Herkes"], ["musteri", "Müşteriler"], ["esnaf", "Esnaflar"], ["admin", "Yöneticiler"]].map(([value, text]) =>
      createEl("option", { text, attrs: { value } })
    ),
  });
  const group = (id, text, control) =>
    createEl("div", { className: "form-group", children: [createEl("label", { className: "form-label", text, attrs: { for: id } }), control] });

  const list = pagedList(
    (page) => apiGet(`${ADMIN_ENDPOINTS.users}${buildQueryString({ page, limit: 15, role: role.value, search: search.value.trim() })}`, AUTH),
    (user, reload) => {
      const next = !user.is_active;
      return createEl("article", {
        className: "row-card",
        children: [
          createEl("div", {
            children: [createEl("strong", { text: user.full_name }), createEl("p", { className: "meta-text", text: user.email })],
          }),
          createEl("span", { className: "badge", text: ROLE_TEXT[user.role] }),
          createEl("span", { className: `badge ${user.is_active ? "badge-success" : "badge-danger"}`, text: user.is_active ? "Açık" : "Kapalı" }),
          user.id === currentUser.id
            ? createEl("span", { className: "meta-text", text: "Bu sensin" })
            : button(
                next ? "Hesabı aç" : "Hesabı kapat",
                "btn-outline",
                (e) => act(e.currentTarget, () => apiPatch(ADMIN_ENDPOINTS.userStatus(user.id), { is_active: next }, AUTH), next ? "Hesap yeniden açıldı." : "Hesap kapatıldı.", reload),
                `${user.full_name}: ${next ? "hesabı aç" : "hesabı kapat"}`
              ),
        ],
      });
    },
    { title: "Kimse bulunamadı", description: "Aramayı ya da filtreyi değiştir." }
  );
  search.addEventListener("input", debounce(list.reset, 300));
  role.addEventListener("change", list.reset);
  view.replaceChildren(
    createEl("div", { className: "toolbar", children: [group("user-search", "Kullanıcı ara", search), group("user-role", "Rol", role)] }),
    ...list.nodes
  );
  list.load();
}

/* ---------- Kategoriler ---------- */
function openCategoryModal(category, reload) {
  const name = createEl("input", { className: "input", attrs: { id: "cat-name", maxlength: 100, value: category?.name } });
  const about = createEl("input", { className: "input", attrs: { id: "cat-about", maxlength: 255, value: category?.description } });
  const save = createEl("button", { className: "btn", text: "Kaydet", attrs: { type: "submit" } });
  const error = createEl("p", { className: "form-error", text: "Kategori adı en az 2 karakter olmalı.", attrs: { role: "alert", hidden: true } });
  const form = createEl("form", {
    className: "stack",
    attrs: { novalidate: true },
    children: [
      createEl("label", { className: "form-label", text: "Adı", attrs: { for: "cat-name" } }),
      name,
      createEl("label", { className: "form-label", text: "Açıklaması (istersen)", attrs: { for: "cat-about" } }),
      about,
      error,
      save,
    ],
  });
  const modal = openModal({ title: category ? "Kategoriyi düzenle" : "Yeni kategori", body: form });
  name.focus();
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const input = { name: name.value.trim(), description: about.value.trim() || null };
    error.hidden = input.name.length >= 2;
    if (!error.hidden) return;
    act(save, () => (category ? adminUpdateCategory(category.id, input) : adminCreateCategory(input)), "Kategori kaydedildi.", () => {
      modal.close();
      return reload();
    });
  });
}

function showCategories() {
  const list = pagedList(
    (page) => apiGet(`${ADMIN_ENDPOINTS.categories}${buildQueryString({ page, limit: 20 })}`, AUTH),
    (cat, reload) =>
      createEl("article", {
        className: "row-card",
        children: [
          createEl("div", {
            children: [createEl("strong", { text: cat.name }), cat.description ? createEl("p", { className: "meta-text", text: cat.description }) : null],
          }),
          createEl("span", { className: `badge ${cat.is_active ? "badge-success" : "badge-danger"}`, text: cat.is_active ? "Görünüyor" : "Gizli" }),
          button("Düzenle", "btn-outline", () => openCategoryModal(cat, reload), `${cat.name} kategorisini düzenle`),
          button(
            cat.is_active ? "Gizle" : "Göster",
            "btn-ghost",
            (e) => act(e.currentTarget, () => adminUpdateCategory(cat.id, { is_active: !cat.is_active }), cat.is_active ? "Kategori gizlendi." : "Kategori görünür oldu.", reload),
            `${cat.name}: ${cat.is_active ? "gizle" : "göster"}`
          ),
        ],
      }),
    { title: "Henüz kategori yok", description: "İlk kategoriyi ekle." }
  );
  view.replaceChildren(createEl("div", { children: [button("Yeni kategori", "", () => openCategoryModal(null, list.load))] }), ...list.nodes);
  list.load();
}

/* ---------- Mesajlar ---------- */
function showMessages() {
  const list = pagedList(
    (page) => apiGet(`${ADMIN_ENDPOINTS.messages}${buildQueryString({ page, limit: 15 })}`, AUTH),
    (msg, reload) =>
      createEl("article", {
        className: "card stack",
        children: [
          createEl("div", {
            className: "cluster",
            children: [
              createEl("strong", { text: msg.full_name }),
              msg.is_read ? null : createEl("span", { className: "badge badge-warning", text: "Yeni" }),
              createEl("span", { className: "meta-text", text: formatDateTime(msg.created_at) }),
            ],
          }),
          createEl("p", { className: "message-text", text: msg.message }),
          createEl("div", {
            className: "cluster",
            children: [
              createEl("a", { className: "btn btn-outline", text: "E-postayla yanıtla", attrs: { href: `mailto:${encodeURIComponent(msg.email)}` } }),
              msg.is_read ? null : button("Okudum", "btn-ghost", (e) => act(e.currentTarget, () => apiPatch(ADMIN_ENDPOINTS.readMessage(msg.id), {}, AUTH), "Okundu olarak işaretlendi.", reload)),
            ],
          }),
        ],
      }),
    { title: "Mesaj yok", description: "İletişim sayfasından yazılanlar burada görünür." }
  );
  view.replaceChildren(...list.nodes);
  list.load();
}

/* ---------- Şikâyetler ---------- */
const REPORT_REASONS = {
  yaniltici_urun: "Yanıltıcı ürün",
  sahte_indirim: "Gerçek olmayan indirim",
  uygunsuz_yorum: "Uygunsuz yorum",
  kural_disi_magaza: "Kurallara uymayan dükkân",
  diger: "Başka bir sorun",
};
const REPORT_TARGETS = { product: "Ürün", review: "Yorum", store: "Dükkân" };
const REPORT_STATUS = { beklemede: ["badge-warning", "Bekliyor"], onaylandi: ["badge-success", "Kaldırıldı"], reddedildi: ["", "Sorun yok"] };

function showReports() {
  const status = select([["beklemede", "Bekleyenler"], ["onaylandi", "Kaldırılanlar"], ["reddedildi", "Sorun görülmeyenler"], ["", "Hepsi"]], "beklemede");
  const list = pagedList(
    (page) => listAdminReports({ page, limit: 15, status: status.value }),
    (item, reload) => {
      const [look, text] = REPORT_STATUS[item.status];
      const decide = (action, message) => (e) => act(e.currentTarget, () => resolveAdminReport(item.id, { action }), message, reload);
      return createEl("article", {
        className: "row-card",
        children: [
          createEl("div", {
            children: [
              createEl("strong", { text: `${REPORT_TARGETS[item.target_type]}: ${item.target_summary || `#${item.target_id}`}` }),
              meta(`${REPORT_REASONS[item.reason_code]}. Bildiren: ${item.reporter_name || "silinmiş hesap"}, ${formatDateTime(item.created_at)}`),
              item.description ? createEl("p", { className: "message-text", text: item.description }) : null,
            ],
          }),
          createEl("span", { className: `badge ${look}`, text }),
          ...(item.status === "beklemede"
            ? [button("Yayından kaldır", "", decide("pasife_al", "İçerik yayından kalktı.")), button("Sorun yok", "btn-outline", decide("reddet", "Şikâyet kapatıldı."))]
            : []),
        ],
      });
    },
    { title: "Şikâyet yok", description: "Kullanıcıların bildirdiği içerikler burada görünür." }
  );
  status.addEventListener("change", list.reset);
  view.replaceChildren(createEl("div", { className: "toolbar", children: [field("report-status", "Durum", status)] }), ...list.nodes);
  list.load();
}

/* ---------- Seçkiler ---------- */
function openCollectionForm(reload) {
  const title = input({ maxlength: 150, placeholder: "Kış akşamı seçkisi" });
  const about = textarea({ maxlength: 2000 });
  const form = simpleForm({
    fields: [field("col-title", "Seçkinin adı", title), field("col-about", "Açıklama (istersen)", about)],
    submitText: "Seçkiyi aç",
    validate: () => (title.value.trim().length < 3 ? "Ad en az 3 karakter olmalı." : ""),
    onSubmit: async () => {
      await adminCreateCollection({ title: title.value.trim(), description: about.value.trim() || null });
      modal.close();
      showToast("Seçki açıldı. Ürün ekleyince ana sayfada görünür.", { type: "success" });
      reload();
    },
  });
  const modal = openModal({ title: "Yeni seçki", body: form });
  title.focus();
}

function openCollectionItemForm(collection, reload) {
  const query = input({ type: "search", placeholder: "Ürün adı" });
  const product = select([["", "Önce ürün ara"]]);
  const note = input({ maxlength: 255, placeholder: "Köpüğü bol olur" });
  query.addEventListener(
    "input",
    debounce(async () => {
      if (query.value.trim().length < 2) return;
      const res = await searchProducts({ q: query.value.trim(), limit: 20 }).catch(() => ({ items: [] }));
      const items = res.items || [];
      product.replaceChildren(
        ...(items.length ? items.map((p) => [p.id, `${p.name}, ${p.store?.name || ""}`]) : [["", "Ürün bulunamadı"]]).map(([value, text]) =>
          createEl("option", { text, attrs: { value: String(value) } })
        )
      );
    }, 300)
  );
  const form = simpleForm({
    fields: [field("ci-query", "Ürün ara", query), field("ci-product", "Ürün", product), field("ci-note", "Kısa not (istersen)", note)],
    submitText: "Ekle",
    validate: () => (product.value ? "" : "Bir ürün seç."),
    onSubmit: async () => {
      await adminAddCollectionItem(collection.id, { product_id: Number(product.value), editor_note: note.value.trim() || null, display_order: collection.item_count });
      modal.close();
      showToast("Ürün seçkiye eklendi.", { type: "success" });
      reload();
    },
  });
  const modal = openModal({ title: `${collection.title}: ürün ekle`, body: form });
  query.focus();
}

function showCollections() {
  const list = pagedList(
    (page) => listCollections({ page, limit: 15 }),
    (col, reload) =>
      createEl("article", {
        className: "row-card",
        children: [
          createEl("div", { children: [createEl("strong", { text: col.title }), col.description ? meta(col.description) : null] }),
          createEl("span", { className: "badge", text: `${col.item_count} ürün` }),
          button("Ürün ekle", "btn-outline", () => openCollectionItemForm(col, reload), `${col.title}: ürün ekle`),
        ],
      }),
    { title: "Seçki yok", description: "Mevsime ya da konuya göre bir ürün listesi hazırla." }
  );
  view.replaceChildren(createEl("div", { children: [button("Yeni seçki", "", () => openCollectionForm(list.load))] }), ...list.nodes);
  list.load();
}

/* ---------- İşlem kaydı ---------- */
function showAudit() {
  const list = pagedList(
    (page) => listAdminAuditLogs({ page, limit: 20 }),
    (log) =>
      createEl("article", {
        className: "row-card",
        children: [
          createEl("div", {
            children: [
              createEl("strong", { text: log.action }),
              meta([log.actor_email || "Bilinmeyen", log.target_type && `${log.target_type} #${log.target_id ?? ""}`, log.ip_address].filter(Boolean).join(", ")),
            ],
          }),
          createEl("span", { className: "meta-text", text: formatDateTime(log.created_at) }),
        ],
      }),
    { title: "Kayıt yok", description: "Giriş, onay ve silme gibi önemli işlemler burada tutulur." }
  );
  view.replaceChildren(...list.nodes);
  list.load();
}

const TABS = {
  basvurular: showStores,
  kullanicilar: showUsers,
  kategoriler: showCategories,
  mesajlar: showMessages,
  sikayetler: showReports,
  seckiler: showCollections,
  kayitlar: showAudit,
};

function setTab(name) {
  for (const btn of tabButtons) btn.setAttribute("aria-selected", String(btn.dataset.tab === name));
  history.replaceState(null, "", `?sekme=${name}`);
  TABS[name]();
}

requireRoleGuard(["admin"]).then(async (user) => {
  if (!user) return;
  currentUser = user;
  await initNavbar({ activePage: "admin" });
  for (const btn of tabButtons) btn.addEventListener("click", () => setTab(btn.dataset.tab));
  loadSummary();
  const wanted = new URLSearchParams(window.location.search).get("sekme");
  setTab(Object.hasOwn(TABS, wanted ?? "") ? wanted : "basvurular");
});
