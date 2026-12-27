/**
 * Pazarist Dükkân Formu: yazdıkça değişen figürle üç adımda dükkân açma ve düzenleme.
 */
import { clearElement, createEl } from "../api/client.js";
import { formatHours } from "../utils/storeHours.js";
import { getSavedPlace } from "../utils/place.js";
import { themeForCategory } from "../utils/storeThemes.js";
import { createPlacePicker } from "./placeFilter.js";
import { createFigureIcon, createShopFigure } from "./shopFigure.js";
import { showToast } from "./toast.js";

const DAYS = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"];
const STEPS = ["Adı ve türü", "Yeri ve saati", "Son dokunuş"];
const DRAFT_KEY = "pazarist-dukkan-taslagi";

function field(id, label, control, hint) {
  control.id = id;
  return createEl("div", {
    className: "form-group",
    children: [
      createEl("label", { className: "form-label", text: label, attrs: { for: id } }),
      control,
      hint ? createEl("p", { className: "form-hint", text: hint }) : null,
    ],
  });
}
const input = (attrs) => createEl("input", { className: "input", attrs: { type: "text", ...attrs } });

function readDraft() {
  try {
    return JSON.parse(sessionStorage.getItem(DRAFT_KEY)) || {};
  } catch {
    return {};
  }
}
function writeDraft(value) {
  try {
    if (value) sessionStorage.setItem(DRAFT_KEY, JSON.stringify(value));
    else sessionStorage.removeItem(DRAFT_KEY);
  } catch {
    // Taslak saklanamazsa form yine çalışır
  }
}

/**
 * @param {HTMLElement} container
 * @param {{
 *   categories: Array<{ id: number, name: string, slug: string }>,
 *   store?: Record<string, any> | null,
 *   onSubmit: (values: Record<string, any>) => Promise<void>,
 *   onCancel?: () => void,
 * }} opts store verilirse düzenleme, verilmezse yeni dükkân açma
 */
export function renderStoreForm(container, { categories, store = null, onSubmit, onCancel }) {
  const isNew = !store;
  const place = isNew ? getSavedPlace() : null;
  const values = {
    name: "", tagline: "", description: "", phone: "", address: "",
    city: place?.city || "", district: place?.district || "", neighborhood: place?.neighborhood || "",
    primary_category_id: null, opens_at: "09:00", closes_at: "19:00", open_days: "1111110",
    offers_pickup: true, offers_local_delivery: false, highlights: "",
    ...(isNew
      ? readDraft()
      : {
          ...Object.fromEntries(
            ["name", "tagline", "description", "phone", "address", "city", "district", "neighborhood"].map((k) => [k, store[k] || ""])
          ),
          primary_category_id: store.primary_category?.id ?? null,
          opens_at: store.opens_at || "09:00",
          closes_at: store.closes_at || "19:00",
          open_days: store.open_days || "1111110",
          offers_pickup: store.offers_pickup,
          offers_local_delivery: store.offers_local_delivery,
          highlights: (store.sale_highlights || []).join(", "),
        }),
  };
  let step = 0;

  const preview = createEl("div", { className: "store-form-preview", attrs: { "aria-hidden": "true" } });
  const progress = createEl("ol", { className: "store-form-steps" });
  const errorBox = createEl("p", { className: "form-error", attrs: { role: "alert", hidden: true } });
  const nextBtn = createEl("button", { className: "btn", attrs: { type: "submit" } });
  const backBtn = createEl("button", { className: "btn btn-outline", attrs: { type: "button" } });

  const update = (key, value) => {
    values[key] = value;
    if (isNew) writeDraft(values);
    drawPreview();
  };
  const bind = (control, key) => {
    control.value = values[key];
    control.addEventListener("input", () => update(key, control.value));
    return control;
  };

  function drawPreview() {
    const slug = categories.find((c) => c.id === values.primary_category_id)?.slug || "";
    preview.style.setProperty("--shop-soft", themeForCategory(slug).soft);
    const old = preview.querySelector("svg");
    const figure = createShopFigure({
      name: values.name.trim() || "Dükkânının adı",
      categorySlug: slug,
      decorative: true,
    });
    if (preview.dataset.slug !== slug) figure.classList.add("is-changed");
    preview.dataset.slug = slug;
    if (old) old.replaceWith(figure);
    else preview.prepend(figure);
    const where = [values.neighborhood, values.district].map((v) => v.trim()).filter(Boolean).join(", ");
    preview.querySelector("p").textContent = [where, formatHours(values)].filter(Boolean).join(", ");
  }
  preview.appendChild(createEl("p"));

  /* 1. adım: ad ve tür */
  const typeGroup = createEl("fieldset", {
    className: "type-grid",
    children: [createEl("legend", { className: "form-label", text: "Ne satıyorsun?" })],
  });
  for (const cat of categories) {
    const radio = createEl("input", {
      className: "sr-only",
      attrs: { type: "radio", name: "store-type", value: cat.id },
    });
    radio.checked = cat.id === values.primary_category_id;
    radio.addEventListener("change", () => update("primary_category_id", cat.id));
    const tile = createEl("label", {
      className: "type-tile",
      children: [radio, createFigureIcon(cat.slug), createEl("span", { text: cat.name })],
    });
    tile.style.setProperty("--shop-soft", themeForCategory(cat.slug).soft);
    typeGroup.appendChild(tile);
  }
  const stepOne = [
    field("sf-name", "Dükkânının adı", bind(input({ maxlength: 120, autocomplete: "organization" }), "name")),
    typeGroup,
    field(
      "sf-highlights",
      "Öne çıkanların (istersen)",
      bind(input({ maxlength: 260, placeholder: "Bakır cezve, kalay, sahan" }), "highlights"),
      "Virgülle ayır, en fazla 8 tane."
    ),
  ];

  /* 2. adım: yer ve saat */
  const days = createEl("fieldset", {
    className: "day-row",
    children: [createEl("legend", { className: "form-label", text: "Açık olduğun günler" })],
  });
  DAYS.forEach((name, i) => {
    const box = createEl("input", { className: "sr-only", attrs: { type: "checkbox" } });
    box.checked = values.open_days[i] === "1";
    box.addEventListener("change", () =>
      update("open_days", [...values.open_days].map((d, j) => (j === i ? String(Number(box.checked)) : d)).join(""))
    );
    days.appendChild(createEl("label", { className: "day-chip", children: [box, createEl("span", { text: name })] }));
  });
  const stepTwo = [
    createEl("div", {
      className: "grid-3",
      children: createPlacePicker("sf", {
        value: values,
        onChange: (where) => {
          Object.assign(values, where);
          if (isNew) writeDraft(values);
          drawPreview();
        },
      }).nodes,
    }),
    field("sf-address", "Açık adres", bind(input({ maxlength: 300, autocomplete: "street-address" }), "address")),
    days,
    createEl("div", {
      className: "grid-2",
      children: [
        field("sf-opens", "Açılış", bind(input({ type: "time" }), "opens_at")),
        field("sf-closes", "Kapanış", bind(input({ type: "time" }), "closes_at")),
      ],
    }),
  ];

  /* 3. adım: tanıtım ve teslimat */
  const check = (key, text) => {
    const box = createEl("input", { attrs: { type: "checkbox", id: `sf-${key}` } });
    box.checked = values[key];
    box.addEventListener("change", () => update(key, box.checked));
    return createEl("label", { className: "checkbox-row", children: [box, createEl("span", { text })] });
  };
  const about = createEl("textarea", { className: "textarea", attrs: { maxlength: 2000 } });
  const stepThree = [
    field("sf-tagline", "Tek cümleyle dükkânın", bind(input({ maxlength: 180, placeholder: "Elde dövme bakır, 40 yıllık usta" }), "tagline")),
    field("sf-description", "Dükkânını anlat (istersen)", bind(about, "description")),
    field("sf-phone", "Telefon (istersen)", bind(input({ type: "tel", maxlength: 20, autocomplete: "tel" }), "phone"), "Yazarsan dükkân sayfanda herkes görür."),
    createEl("div", {
      children: [check("offers_pickup", "Müşteri gelip dükkândan alabilir"), check("offers_local_delivery", "Mahalleye teslimat yapıyorum")],
    }),
  ];

  const panels = [stepOne, stepTwo, stepThree].map((children) => createEl("div", { className: "stack", children }));

  function problem(at) {
    const short = (key, min) => values[key].trim().length < min;
    if (at === 0) {
      if (short("name", 2)) return ["Dükkânının adını yaz (en az 2 harf).", "sf-name"];
      if (!values.primary_category_id) return ["Ne sattığını seç, figürün ona göre çizilsin.", null];
      const tags = values.highlights.split(",").map((t) => t.trim()).filter(Boolean);
      if (tags.length > 8) return ["En fazla 8 öne çıkan yazabilirsin.", "sf-highlights"];
      if (tags.some((t) => t.length < 2 || t.length > 30)) return ["Her öne çıkan 2 ile 30 harf arasında olmalı.", "sf-highlights"];
    } else if (at === 1) {
      for (const [key, label] of [["city", "İlini seç."], ["district", "İlçeni seç."], ["neighborhood", "Mahalleni yaz."]]) {
        if (short(key, 2)) return [label, `sf-${key}`];
      }
      if (short("address", 5)) return ["Açık adresi yaz (en az 5 harf).", "sf-address"];
      if (!values.open_days.includes("1")) return ["En az bir açık gün seç.", null];
      if (!values.opens_at || !values.closes_at) return ["Açılış ve kapanış saatini gir.", "sf-opens"];
      if (values.opens_at === values.closes_at) return ["Açılış ve kapanış aynı saat olamaz.", "sf-closes"];
    } else if (!values.offers_pickup && !values.offers_local_delivery) {
      return ["Gel-Al ya da teslimattan en az birini seç.", null];
    }
    return null;
  }
  function showProblem(found) {
    errorBox.hidden = !found;
    errorBox.textContent = found?.[0] || "";
    if (found?.[1]) form.querySelector(`#${found[1]}`)?.focus();
  }

  function drawStep({ focus = false } = {}) {
    clearElement(progress);
    STEPS.forEach((title, i) =>
      progress.appendChild(
        createEl("li", {
          className: i < step ? "is-done" : "",
          text: title,
          attrs: { "aria-current": i === step ? "step" : null },
        })
      )
    );
    panels.forEach((p, i) => {
      p.hidden = i !== step;
    });
    backBtn.textContent = step === 0 ? "Vazgeç" : "Geri";
    backBtn.hidden = step === 0 && !onCancel;
    nextBtn.textContent = step < 2 ? "Devam" : isNew ? "Dükkânımı aç" : "Değişiklikleri kaydet";
    showProblem(null);
    if (focus) panels[step].querySelector("input, select, textarea")?.focus();
  }

  backBtn.addEventListener("click", () => {
    if (step === 0) onCancel?.();
    else {
      step -= 1;
      drawStep({ focus: true });
    }
  });

  const form = createEl("form", {
    className: "store-form-body",
    attrs: { novalidate: true },
    children: [progress, ...panels, errorBox, createEl("div", { className: "cluster", children: [nextBtn, backBtn] })],
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const found = problem(step);
    if (found) return showProblem(found);
    if (step < 2) {
      step += 1;
      return drawStep({ focus: true });
    }
    nextBtn.disabled = true;
    try {
      const text = Object.fromEntries(
        Object.entries(values).map(([k, v]) => [k, typeof v === "string" ? v.trim() || null : v])
      );
      const { highlights, ...rest } = text;
      const tags = (highlights || "").split(",").map((t) => t.trim()).filter(Boolean);
      await onSubmit({ ...rest, sale_highlights: tags, working_hours: formatHours(values) });
      writeDraft(null);
    } catch (err) {
      showProblem([err.message || "Kaydedilemedi. Bilgileri kontrol edip tekrar dene.", null]);
      showToast(err.message || "Kaydedilemedi.", { type: "danger" });
    } finally {
      nextBtn.disabled = false;
    }
    return undefined;
  });

  container.replaceChildren(createEl("div", { className: "store-form", children: [preview, form] }));
  drawPreview();
  drawStep();
}
