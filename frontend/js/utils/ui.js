/** Pazarist küçük arayüz yardımcıları: düğme, form alanı, sayfalı liste, onaylı işlem. */
import { clearElement, createEl } from "../api/client.js";
import { renderEmptyState } from "../components/emptyState.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";
import { errorText } from "./forms.js";

export function button(text, look, onClick, label) {
  const el = createEl("button", { className: `btn ${look}`.trim(), text, attrs: { type: "button", "aria-label": label } });
  el.addEventListener("click", () => onClick(el));
  return el;
}

export const input = (attrs = {}) => createEl("input", { className: "input", attrs: { type: "text", ...attrs } });
export const textarea = (attrs = {}, text = "") => createEl("textarea", { className: "textarea", text, attrs });

export function select(options, value = "") {
  const el = createEl("select", {
    className: "select",
    children: options.map(([v, text]) => createEl("option", { text, attrs: { value: String(v) } })),
  });
  el.value = String(value ?? "");
  return el;
}

export function field(id, label, control, hint) {
  control.id = id;
  if (hint) control.setAttribute("aria-describedby", `${id}-hint`);
  return createEl("div", {
    className: "form-group",
    children: [
      createEl("label", { className: "form-label", text: label, attrs: { for: id } }),
      control,
      hint ? createEl("p", { className: "form-hint", text: hint, attrs: { id: `${id}-hint` } }) : null,
    ],
  });
}

export const badge = (text, tone = "") => createEl("span", { className: tone ? `badge badge-${tone}` : "badge", text });
export const meta = (text) => createEl("p", { className: "meta-text", text });
export const row = (...children) => createEl("div", { className: "cluster", children });

export const statCard = (label, value, hint) =>
  createEl("article", {
    className: "stat-card",
    children: [
      createEl("p", { className: "stat-label", text: label }),
      createEl("p", { className: "stat-value", text: value }),
      hint ? createEl("p", { className: "stat-hint", text: hint }) : null,
    ],
  });

/** Tarih (saatsiz): 27 Aralık 2026 */
export const formatDay = (iso) =>
  new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString("tr-TR", { day: "numeric", month: "long", year: "numeric" });

/** İsteği düğme kilitliyken yapar; sonucu bildirir. Başarılıysa true döner. */
export async function run(el, request, message) {
  el.disabled = true;
  try {
    const res = await request();
    showToast(message || res?.message || "Kaydedildi.", { type: "success" });
    return true;
  } catch (err) {
    showToast(errorText(err), { type: "danger" });
    return false;
  } finally {
    el.disabled = false;
  }
}

/** Geri alınamayan işler iki dokunuş ister: ilki sorar, ikincisi yapar. */
export function confirmButton(text, sureText, onConfirm, label) {
  const el = button(text, "btn-ghost", () => {
    if (el.dataset.sure === "1") {
      onConfirm(el);
      return;
    }
    el.dataset.sure = "1";
    el.className = "btn btn-danger";
    el.textContent = sureText;
    el.removeAttribute("aria-label");
  }, label);
  return el;
}

/** Gönderilebilir form: doğrulama işlevi hata metni döndürürse istek yapılmaz. */
export function simpleForm({ fields, submitText, validate, onSubmit, className = "stack" }) {
  const error = createEl("p", { className: "form-error", attrs: { role: "alert", hidden: true } });
  const send = createEl("button", { className: "btn", text: submitText, attrs: { type: "submit" } });
  const form = createEl("form", { className, attrs: { novalidate: true }, children: [...fields, error, createEl("div", { children: [send] })] });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const problem = validate?.() || "";
    error.textContent = problem;
    error.hidden = !problem;
    if (problem) return;
    send.disabled = true;
    try {
      await onSubmit();
    } catch (err) {
      error.textContent = errorText(err);
      error.hidden = false;
    } finally {
      send.disabled = false;
    }
  });
  return form;
}

/** Liste ve sayfalama iskeleti; her sayfa yalnızca satırını çizer. */
export function pagedList(fetchPage, drawRow, empty, { className = "stack", media = false } = {}) {
  const list = createEl("div", { className, attrs: { "aria-live": "polite" } });
  const pager = createEl("div");
  let page = 1;
  let request = 0;
  const load = async () => {
    const mine = (request += 1);
    renderSkeletonCards(list, { count: 3, withMedia: media });
    try {
      const res = await fetchPage(page);
      if (mine !== request) return;
      const items = res.items || [];
      if (items.length === 0 && page > 1) {
        page -= 1;
        await load();
        return;
      }
      if (items.length === 0) {
        clearElement(pager);
        renderEmptyState(list, typeof empty === "function" ? empty() : empty);
        return;
      }
      list.replaceChildren(...items.map((item) => drawRow(item, load)));
      renderPagination(pager, res.pagination, (next) => {
        page = next;
        load();
      });
    } catch (err) {
      if (mine !== request) return;
      renderEmptyState(list, { title: "Liste yüklenemedi", description: errorText(err), actionLabel: "Tekrar dene", onAction: load });
    }
  };
  const reset = () => {
    page = 1;
    return load();
  };
  return { nodes: [list, pager], load, reset };
}
