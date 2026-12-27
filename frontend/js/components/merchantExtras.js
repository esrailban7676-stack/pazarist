/**
 * Pazarist Esnaf Paneli ek sekmeleri: kampanyalar, tamir işleri, hikâyeler ve ayrıntılı rapor
 */
import { listMyProducts } from "../api/catalog.js";
import { createEl, formatCurrency } from "../api/client.js";
import { createMerchantBundle, createMerchantCoupon, deactivateMerchantCoupon, listMerchantBundles, listMerchantCoupons } from "../api/promotions.js";
import { deleteMerchantRepairService, getMerchantImpact, listMerchantRepairAppointments, listMerchantRepairServices, saveMerchantRepairService, updateRepairAppointmentStatus } from "../api/repair.js";
import { confirmProductPrice, downloadMerchantCsvReport, getMerchantAnalyticsOverview, getMerchantBackShelfImpact, getMerchantProductInsights, listStalePrices } from "../api/stores.js";
import { deleteMyStory, listMyStories, saveMyStory, uploadStoryImage } from "../api/stories.js";
import { errorText } from "../utils/forms.js";
import { badge, button, confirmButton, field, formatDay, input, meta, pagedList, row, run, select, simpleForm, statCard, textarea } from "../utils/ui.js";
import { renderMerchantImpactCard } from "./impactCard.js";
import { openModal } from "./modal.js";
import { createStoryCard } from "./storyCard.js";
import { showToast } from "./toast.js";

const heading = (text) => createEl("h2", { className: "section-title sub-title", text });
const block = (title, action, ...nodes) =>
  createEl("section", { className: "stack", children: [createEl("div", { className: "section-header", children: [heading(title), action] }), ...nodes] });
const infoRow = (title, lines, ...rest) =>
  createEl("article", { className: "row-card", children: [createEl("div", { children: [createEl("strong", { text: title }), ...lines.filter(Boolean).map(meta)] }), ...rest] });

async function myProducts() {
  const res = await listMyProducts({ limit: 50 });
  return (res.items || []).filter((p) => p.visibility_status === "vitrin" || p.visibility_status === "arka_raf");
}

/* ---------- Kampanyalar ---------- */
function openCouponForm(reload) {
  const code = input({ maxlength: 32, placeholder: "KOMSU10", autocapitalize: "characters" });
  const kind = select([["yuzde", "Yüzde"], ["sabit_tutar", "TL"]], "yuzde");
  const value = input({ type: "number", min: 1, step: "0.01", inputmode: "decimal", value: 10 });
  const min = input({ type: "number", min: 0, step: "0.01", inputmode: "decimal", value: 0 });
  const until = input({ type: "date" });
  until.value = new Date(Date.now() + 30 * 864e5).toISOString().slice(0, 10);
  const form = simpleForm({
    fields: [
      field("cp-code", "Kupon kodu", code, "Harf ve rakam. Müşteri sepette bu kodu yazar."),
      createEl("div", { className: "grid-2", children: [field("cp-value", "İndirim", value), field("cp-kind", "Birimi", kind)] }),
      field("cp-min", "En az kaç TL'lik alışverişte geçsin?", min),
      field("cp-until", "Son gün", until),
    ],
    submitText: "Kuponu aç",
    validate: () => {
      if (!/^[A-Za-z0-9_-]{3,32}$/.test(code.value.trim())) return "Kod 3 ile 32 karakter arasında olmalı; boşluk ve Türkçe harf kullanma.";
      if (!(Number(value.value) > 0)) return "İndirim 0'dan büyük olmalı.";
      if (kind.value === "yuzde" && Number(value.value) > 90) return "Yüzde indirim en fazla 90 olabilir.";
      if (!until.value || new Date(`${until.value}T23:59:59`) <= new Date()) return "Son gün bugünden sonra olmalı.";
      return "";
    },
    onSubmit: async () => {
      await createMerchantCoupon({
        code: code.value.trim().toUpperCase(),
        discount_type: kind.value,
        discount_value: Number(value.value),
        min_cart_amount: Number(min.value) || 0,
        starts_at: new Date().toISOString(),
        expires_at: new Date(`${until.value}T23:59:59`).toISOString(),
      });
      modal.close();
      showToast("Kuponun açıldı.", { type: "success" });
      reload();
    },
  });
  const modal = openModal({ title: "Yeni kupon", body: form });
  code.focus();
}

async function openBundleForm(reload) {
  let products = [];
  try {
    products = await myProducts();
  } catch (err) {
    showToast(errorText(err), { type: "danger" });
    return;
  }
  if (products.length < 2) {
    showToast("Paket yapmak için rafında en az iki ürün olmalı.", { type: "warning" });
    return;
  }
  const title = input({ maxlength: 150, placeholder: "Kahve köşesi" });
  const price = input({ type: "number", min: "0.01", step: "0.01", inputmode: "decimal" });
  const boxes = products.map((p) => [p, createEl("input", { attrs: { type: "checkbox", value: p.id } })]);
  const total = meta("Ürünleri seç, tek tek alınca ne tuttuğunu göstereyim.");
  const chosen = () => boxes.filter(([, box]) => box.checked).map(([p]) => p);
  const sum = () => chosen().reduce((acc, p) => acc + Number(p.price), 0);
  boxes.forEach(([, box]) =>
    box.addEventListener("change", () => {
      total.textContent = chosen().length ? `Tek tek alınca ${formatCurrency(sum())}.` : "Ürünleri seç.";
    })
  );
  const form = simpleForm({
    fields: [
      field("bn-title", "Paketin adı", title),
      createEl("fieldset", {
        className: "pick-list",
        children: [
          createEl("legend", { className: "form-label", text: "İçinde ne olsun? (2 ile 4 ürün)" }),
          ...boxes.map(([p, box]) => createEl("label", { className: "checkbox-row", children: [box, `${p.name}, ${formatCurrency(p.price)}`] })),
        ],
      }),
      total,
      field("bn-price", "Paket fiyatı (TL)", price),
    ],
    submitText: "Paketi yayınla",
    validate: () => {
      if (title.value.trim().length < 3) return "Pakete bir ad ver.";
      if (chosen().length < 2 || chosen().length > 4) return "2 ile 4 arasında ürün seç.";
      if (!(Number(price.value) > 0)) return "Paket fiyatını yaz.";
      if (Number(price.value) >= sum()) return `Paket, tek tek almaktan (${formatCurrency(sum())}) ucuz olmalı.`;
      return "";
    },
    onSubmit: async () => {
      await createMerchantBundle({
        title: title.value.trim(),
        bundle_price: Number(price.value),
        items: chosen().map((p) => ({ product_id: p.id, quantity: 1 })),
      });
      modal.close();
      showToast("Paketin dükkân sayfanda.", { type: "success" });
      reload();
    },
  });
  const modal = openModal({ title: "Yeni paket", body: form });
  title.focus();
}

export function showCampaigns(box) {
  const coupons = pagedList(
    (page) => listMerchantCoupons({ page, limit: 10 }),
    (c, reload) => {
      const ended = new Date(c.expires_at) < new Date();
      const open = c.is_active && !ended;
      return infoRow(
        c.code,
        [
          `${c.discount_type === "yuzde" ? `Yüzde ${Number(c.discount_value)}` : formatCurrency(c.discount_value)} indirim${Number(c.min_cart_amount) ? `, en az ${formatCurrency(c.min_cart_amount)}` : ""}`,
          `Son gün ${formatDay(c.expires_at)}. ${c.used_count} kez kullanıldı.`,
        ],
        badge(open ? "Açık" : ended ? "Süresi doldu" : "Kapalı", open ? "success" : ""),
        open
          ? confirmButton("Kapat", "Evet, kapat", async (el) => (await run(el, () => deactivateMerchantCoupon(c.id), "Kupon kapandı.")) && reload(), `${c.code} kuponunu kapat`)
          : null
      );
    },
    { title: "Kuponun yok", description: "Sık gelen komşularına küçük bir indirim yapabilirsin." }
  );
  const bundles = pagedList(
    (page) => listMerchantBundles({ page, limit: 10 }),
    (b) =>
      infoRow(
        b.title,
        [b.items.map((i) => i.product_name).join(", "), `Tek tek ${formatCurrency(b.normal_total_price)}, müşteri ${formatCurrency(b.savings_amount)} kazanıyor`],
        createEl("strong", { text: formatCurrency(b.bundle_price) }),
        badge(b.is_in_stock ? "Stokta" : "Stok yetmiyor", b.is_in_stock ? "success" : "warning")
      ),
    { title: "Paketin yok", description: "Birlikte iyi giden ürünleri tek fiyata koy, arka raf boşalsın." }
  );
  box.replaceChildren(
    block("Kuponlar", button("Yeni kupon", "", () => openCouponForm(coupons.reset)), ...coupons.nodes),
    block("Paketler", button("Yeni paket", "", () => openBundleForm(bundles.reset)), ...bundles.nodes)
  );
  coupons.load();
  bundles.load();
}

/* ---------- Tamir ---------- */
function openRepairForm(service, { categories, defaultCategoryId, reload }) {
  const title = input({ maxlength: 150, value: service?.title, placeholder: "Bakır kalaylama" });
  const cat = select(categories.map((c) => [c.id, c.name]), service?.category_id ?? defaultCategoryId ?? categories[0]?.id);
  const money = (value) => input({ type: "number", min: 0, step: "0.01", inputmode: "decimal", value });
  const low = money(service?.estimated_min_price);
  const high = money(service?.estimated_max_price);
  const days = input({ type: "number", min: 1, max: 90, step: 1, value: service?.turnaround_days ?? 3 });
  const about = textarea({ maxlength: 1000 }, service?.description);
  const form = simpleForm({
    fields: [
      field("rs-title", "Ne tamir ediyorsun?", title),
      field("rs-cat", "Türü", cat),
      createEl("div", { className: "grid-3", children: [field("rs-low", "En az (TL)", low), field("rs-high", "En çok (TL)", high), field("rs-days", "Kaç günde?", days)] }),
      field("rs-about", "Açıklama (istersen)", about),
    ],
    submitText: "Kaydet",
    validate: () => {
      if (title.value.trim().length < 3) return "İşin adını yaz.";
      if (low.value === "" || high.value === "" || Number(high.value) < Number(low.value)) return "Fiyat aralığını küçükten büyüğe yaz.";
      if (!Number.isInteger(Number(days.value)) || days.value < 1 || days.value > 90) return "Süre 1 ile 90 gün arasında olmalı.";
      return "";
    },
    onSubmit: async () => {
      await saveMerchantRepairService(service?.id, {
        title: title.value.trim(),
        category_id: Number(cat.value),
        estimated_min_price: Number(low.value),
        estimated_max_price: Number(high.value),
        turnaround_days: Number(days.value),
        description: about.value.trim() || null,
      });
      modal.close();
      showToast("Kaydedildi.", { type: "success" });
      reload();
    },
  });
  const modal = openModal({ title: service ? "Tamir işini düzenle" : "Yeni tamir işi", body: form });
  title.focus();
}

const NEXT_REPAIR = { talep_edildi: [["onaylandi", "Kabul et", ""], ["iptal_edildi", "Reddet", "btn-ghost"]], onaylandi: [["tamamlandi", "Tamir bitti", ""], ["iptal_edildi", "İptal et", "btn-ghost"]] };
const REPAIR_TONE = { talep_edildi: "warning", onaylandi: "info", tamamlandi: "success", iptal_edildi: "danger" };

export function showRepairs(box, { categories, defaultCategoryId }) {
  const appointments = pagedList(
    (page) => listMerchantRepairAppointments({ page, limit: 10 }),
    (a, reload) =>
      infoRow(
        `${a.service_title}, ${a.customer_name}`,
        [`${formatDay(a.preferred_date)} günü gelmek istiyor`, a.item_description],
        badge(a.status_label, REPAIR_TONE[a.status]),
        ...(NEXT_REPAIR[a.status] || []).map(([next, text, look]) =>
          button(text, look, async (el) => (await run(el, () => updateRepairAppointmentStatus(a.id, { status: next }), "Müşteriye haber verdik.")) && reload())
        )
      ),
    { title: "Randevu isteği yok", description: "Müşteri tamir istediğinde burada görünür." }
  );
  const services = pagedList(
    (page) => listMerchantRepairServices({ page, limit: 10 }),
    (s, reload) =>
      infoRow(
        s.title,
        [`${formatCurrency(s.estimated_min_price)} ile ${formatCurrency(s.estimated_max_price)} arası, yaklaşık ${s.turnaround_days} gün`],
        button("Düzenle", "btn-outline", () => openRepairForm(s, { categories, reload }), `${s.title}: düzenle`),
        confirmButton("Sil", "Evet, sil", async (el) => (await run(el, () => deleteMerchantRepairService(s.id), "Silindi.")) && reload(), `${s.title}: sil`)
      ),
    { title: "Tamir işi eklemedin", description: "Tamir ya da bakım yapıyorsan ekle, Tamir rehberinde görün." }
  );
  box.replaceChildren(
    block("Randevu istekleri", null, ...appointments.nodes),
    block("Yaptığın işler", button("Yeni iş ekle", "", () => openRepairForm(null, { categories, defaultCategoryId, reload: services.reset })), ...services.nodes)
  );
  appointments.load();
  services.load();
}

/* ---------- Hikâyeler ---------- */
async function openStoryForm(story, reload) {
  const products = await myProducts().catch(() => []);
  const title = input({ maxlength: 140, value: story?.title, placeholder: "Bir cezve, dört yüz çekiç" });
  const text = textarea({ maxlength: 3000, rows: 6 }, story?.story_text);
  const years = input({ type: "number", min: 0, max: 100, step: 1, value: story?.years_of_craft });
  const tip = input({ maxlength: 300, value: story?.care_tip });
  const product = select([["", "Dükkânın geneli"], ...products.map((p) => [p.id, p.name])], story?.product_id ?? "");
  const photo = input({ type: "file", accept: "image/jpeg,image/png,image/webp" });
  const form = simpleForm({
    fields: [
      field("st-title", "Başlık", title),
      field("st-text", "Hikâyen", text, "En az 20 karakter. İşi kimden öğrendin, bu ürün nasıl çıkıyor?"),
      createEl("div", { className: "grid-2", children: [field("st-years", "Kaç yıldır bu işte?", years), field("st-product", "Hangi ürün?", product)] }),
      field("st-tip", "Bakım öğüdü (istersen)", tip),
      field("st-photo", "Fotoğraf (en fazla 5 MB)", photo),
    ],
    submitText: story ? "Kaydet" : "Yayınla",
    validate: () => {
      if (title.value.trim().length < 3) return "Bir başlık yaz.";
      if (text.value.trim().length < 20) return "Hikâyen en az 20 karakter olmalı.";
      if (years.value !== "" && !(years.value >= 0 && years.value <= 100)) return "Yıl 0 ile 100 arasında olmalı.";
      if (photo.files?.[0]?.size > 5 * 1024 * 1024) return "Fotoğraf 5 MB'tan küçük olmalı.";
      return "";
    },
    onSubmit: async () => {
      const saved = await saveMyStory(story?.id, {
        title: title.value.trim(),
        story_text: text.value.trim(),
        years_of_craft: years.value === "" ? null : Number(years.value),
        care_tip: tip.value.trim() || null,
        product_id: Number(product.value) || null,
      });
      if (photo.files?.[0]) await uploadStoryImage(saved.id, photo.files[0]);
      modal.close();
      showToast("Hikâyen dükkân sayfanda.", { type: "success" });
      reload();
    },
  });
  const modal = openModal({ title: story ? "Hikâyeyi düzenle" : "Yeni hikâye", body: form });
  title.focus();
}

export function showStories(box) {
  const list = pagedList(
    (page) => listMyStories({ page, limit: 6 }),
    (story, reload) =>
      createStoryCard(story, {
        actions: [
          button("Düzenle", "btn-outline", () => openStoryForm(story, reload), `${story.title}: düzenle`),
          confirmButton("Sil", "Evet, sil", async (el) => (await run(el, () => deleteMyStory(story.id), "Hikâye silindi.")) && reload(), `${story.title}: sil`),
        ],
      }),
    { title: "Hikâyeni anlatmadın", description: "Dükkânının ya da bir ürününün hikâyesini yaz, müşterin seni tanısın." },
    { className: "grid-2" }
  );
  box.replaceChildren(block("Ustanın hikâyesi", button("Yeni hikâye", "", () => openStoryForm(null, list.reset)), ...list.nodes));
  list.load();
}

/* ---------- Ayrıntılı rapor (Satışlar sekmesinin altı) ---------- */
const isoDay = (date) => new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const RANGES = [["7", "Son 7 gün"], ["30", "Son 30 gün"], ["ay", "Bu ay"], ["ozel", "Tarih seç"]];

function rangeOf(kind) {
  const today = new Date();
  const start = kind === "ay" ? new Date(today.getFullYear(), today.getMonth(), 1) : new Date(today.getTime() - (Number(kind) - 1) * 864e5);
  return { start_date: isoDay(start), end_date: isoDay(today) };
}

export function showReport(box, { storeName = "" } = {}) {
  const kind = select(RANGES, "30");
  const from = input({ type: "date" });
  const to = input({ type: "date" });
  let range = rangeOf("30");
  const custom = [field("rg-from", "İlk gün", from), field("rg-to", "Son gün", to)];
  custom.forEach((el) => {
    el.hidden = true;
  });

  const title = createEl("h2", { className: "section-title sub-title" });
  const stats = createEl("div", { className: "grid-4", attrs: { "aria-live": "polite" } });
  const impact = createEl("div");
  const insights = pagedList(
    (page) => getMerchantProductInsights({ page, limit: 10, ...range }),
    (p) =>
      infoRow(
        p.name,
        [`${p.period_views} bakış, ${p.units_sold} satış${p.estimated_days_to_stockout == null ? "" : `, stok yaklaşık ${Math.round(p.estimated_days_to_stockout)} gün yeter`}`, p.recommendation],
        createEl("strong", { text: formatCurrency(p.revenue) })
      ),
    { title: "Henüz veri yok", description: "Ürünlerine bakıldıkça ve satıldıkça burası dolar." }
  );
  const stale = pagedList(
    (page) => listStalePrices({ page, limit: 5 }),
    (p, reload) =>
      infoRow(p.name, [`Fiyat ${formatDay(p.price_updated_at)} gününden beri aynı`], createEl("strong", { text: formatCurrency(p.price) }), button("Fiyat hâlâ geçerli", "btn-outline", async (el) => (await run(el, () => confirmProductPrice(p.id), "Fiyatın güncel görünüyor.")) && reload(), `${p.name}: fiyat hâlâ geçerli`)),
    { title: "Fiyatların güncel", description: "Uzun süredir dokunmadığın bir fiyat yok." }
  );

  async function load() {
    title.textContent = `${storeName ? `${storeName}: ` : ""}${formatDay(range.start_date)} ile ${formatDay(range.end_date)} arası`;
    const wanted = range;
    insights.reset();
    const [overview, shelf] = await Promise.allSettled([getMerchantAnalyticsOverview(range), getMerchantBackShelfImpact(range)]);
    if (wanted !== range) return;
    if (overview.status === "rejected" || shelf.status === "rejected") {
      stats.replaceChildren(meta(errorText(overview.reason || shelf.reason)));
      return;
    }
    const o = overview.value;
    const s = shelf.value;
    stats.replaceChildren(
      statCard("Teslim edilen satış", formatCurrency(o.total_revenue), `${o.completed_order_count} tamamlanan sipariş`),
      statCard("Ortalama sepet", formatCurrency(o.average_basket_amount), `Siparişlerin yüzde ${Math.round(o.pickup_ratio_percent)} kadarı Gel-Al`),
      statCard("Arka raftan gelen", formatCurrency(s.back_shelf_revenue), `${s.units_sold} ürün satıldı`),
      statCard("QR ile gelen", o.qr_scan_count, "Afişini okutan kişi")
    );
  }

  kind.addEventListener("change", () => {
    const isCustom = kind.value === "ozel";
    custom.forEach((el) => {
      el.hidden = !isCustom;
    });
    if (isCustom) {
      from.value = range.start_date;
      to.value = range.end_date;
      return;
    }
    range = rangeOf(kind.value);
    load();
  });
  const applyCustom = () => {
    if (!from.value || !to.value) return;
    if (from.value > to.value) {
      showToast("İlk gün son günden sonra olamaz.", { type: "warning" });
      return;
    }
    range = { start_date: from.value, end_date: to.value };
    load();
  };
  from.addEventListener("change", applyCustom);
  to.addEventListener("change", applyCustom);

  const csv = (type, text) =>
    button(text, "btn-outline", (el) => run(el, () => downloadMerchantCsvReport(type === "orders" ? { type, ...range } : { type }), "Dosya indirildi."));
  const pdf = button("Yazdır ya da PDF kaydet", "", () => window.print());

  const printable = createEl("div", {
    className: "stack print-report",
    children: [title, stats, block("Ürünlerin nasıl gidiyor?", null, ...insights.nodes)],
  });
  box.replaceChildren(
    createEl("div", { className: "toolbar", children: [field("rg-kind", "Hangi dönem?", kind), ...custom] }),
    row(pdf, csv("orders", "Siparişleri indir (CSV)"), csv("inventory", "Stoğu indir (CSV)")),
    meta("PDF için açılan pencerede yazıcı yerine PDF olarak kaydet seçeneğini seç."),
    printable,
    block("Fiyatını gözden geçir", null, ...stale.nodes),
    impact
  );
  load();
  stale.load();
  getMerchantImpact()
    .then((data) => renderMerchantImpactCard(impact, data))
    .catch(() => {});
}
