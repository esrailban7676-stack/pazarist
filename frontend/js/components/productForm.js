/** Pazarist Ürün Formu: ekleme ve düzenleme penceresi (fotoğraf, fiyat, stok, silme). */
import { createProduct, deleteMyProduct, deleteProductImage, setProductCoverImage, updateMyProduct, uploadProductImage } from "../api/catalog.js";
import { createEl, resolveMediaUrl } from "../api/client.js";
import { button, confirmButton, run } from "../utils/ui.js";
import { openModal } from "./modal.js";
import { createProductMedia } from "./productCard.js";
import { showToast } from "./toast.js";

const MAX_BYTES = 5 * 1024 * 1024;
const IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];

function group(id, label, control) {
  control.id = id;
  return createEl("div", {
    className: "form-group",
    children: [createEl("label", { className: "form-label", text: label, attrs: { for: id } }), control],
  });
}
function select(options, value) {
  const el = createEl("select", {
    className: "select",
    children: options.map(([v, text]) => createEl("option", { text, attrs: { value: v } })),
  });
  el.value = String(value);
  return el;
}

/** Kayıtlı fotoğraflar: kapağı seçme ve silme. */
function createGallery(product, onChanged) {
  const box = createEl("ul", { className: "photo-list", attrs: { "aria-label": "Ürünün fotoğrafları" } });
  const draw = (images) => {
    box.hidden = images.length === 0;
    box.replaceChildren(
      ...images.map((image, i) =>
        createEl("li", {
          children: [
            createEl("img", { attrs: { src: resolveMediaUrl(image.thumb_url), alt: image.alt_text || product.name } }),
            image.is_cover
              ? createEl("span", { className: "badge badge-success", text: "Kapak" })
              : button("Kapak yap", "btn-outline btn-sm", async (el) => {
                  if (await run(el, () => setProductCoverImage(product.id, image.id), "Kapak değişti.")) {
                    update(images.map((other) => ({ ...other, is_cover: other.id === image.id })));
                  }
                }, `${i + 1}. fotoğrafı kapak yap`),
            confirmButton("Sil", "Evet, sil", async (el) => {
              if (await run(el, () => deleteProductImage(product.id, image.id), "Fotoğraf silindi.")) {
                const rest = images.filter((other) => other.id !== image.id);
                if (image.is_cover && rest.length) rest[0] = { ...rest[0], is_cover: true };
                update(rest);
              }
            }, `${i + 1}. fotoğrafı sil`),
          ],
        })
      )
    );
  };
  const update = (images) => {
    draw(images);
    onChanged();
  };
  draw(product.images || []);
  return box;
}

/**
 * @param {{ product?: Record<string, any> | null, categories: Array<any>, defaultCategoryId?: number, onSaved: () => void }} opts
 */
export function openProductForm({ product = null, categories, defaultCategoryId, onSaved }) {
  const field = (attrs) => createEl("input", { className: "input", attrs });
  const name = field({ type: "text", maxlength: 150, value: product?.name });
  const price = field({ type: "number", min: "0.01", step: "0.01", inputmode: "decimal", value: product?.price });
  const stock = field({ type: "number", min: 0, step: 1, inputmode: "numeric", value: product?.stock_quantity ?? 5 });
  const category = select(categories.map((c) => [c.id, c.name]), product?.category_id ?? defaultCategoryId ?? categories[0]?.id);
  const place = select(
    [["vitrin", "Vitrinde dursun"], ["arka_raf", "Arka rafta dursun"], ["taslak", "Şimdilik gizli"]],
    product?.visibility_status ?? "vitrin"
  );
  const about = createEl("textarea", { className: "textarea", text: product?.description, attrs: { maxlength: 3000 } });
  const shelfNote = field({ type: "text", maxlength: 255, value: product?.shelf_note, placeholder: "Son üç adet, depodan çıktı" });
  const suspendable = createEl("input", { attrs: { type: "checkbox", checked: Boolean(product?.is_suspendable) } });
  const shelfGroup = group("pf-shelf", "Raf notu (istersen)", shelfNote);
  const syncShelf = () => {
    shelfGroup.hidden = place.value !== "arka_raf";
  };
  place.addEventListener("change", syncShelf);
  syncShelf();
  const file = field({ type: "file", accept: IMAGE_TYPES.join(",") });
  const photo = createEl("div", {
    className: "product-form-photo",
    children: [createProductMedia(product || { category: categories.find((c) => c.id === defaultCategoryId) })],
  });
  let previewUrl = null;
  file.addEventListener("change", () => {
    const chosen = file.files?.[0];
    if (!chosen) return;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(chosen);
    photo.replaceChildren(createEl("img", { attrs: { src: previewUrl, alt: "Seçtiğin fotoğraf" } }));
  });

  const error = createEl("p", { className: "form-error", attrs: { role: "alert", hidden: true } });
  const save = createEl("button", { className: "btn", text: product ? "Kaydet" : "Rafa koy", attrs: { type: "submit" } });
  const remove = product
    ? createEl("button", { className: "btn btn-ghost", text: "Ürünü sil", attrs: { type: "button" } })
    : null;

  const form = createEl("form", {
    className: "stack",
    attrs: { novalidate: true },
    children: [
      createEl("div", { className: "product-form-top", children: [photo, group("pf-file", product ? "Yeni fotoğraf ekle (en fazla 5 MB)" : "Fotoğraf (en fazla 5 MB)", file)] }),
      product ? createGallery(product, onSaved) : null,
      group("pf-name", "Ürün adı", name),
      createEl("div", { className: "grid-2", children: [group("pf-price", "Fiyat (TL)", price), group("pf-stock", "Stok adedi", stock)] }),
      createEl("div", { className: "grid-2", children: [group("pf-category", "Kategori", category), group("pf-place", "Nerede dursun?", place)] }),
      shelfGroup,
      group("pf-about", "Açıklama (istersen)", about),
      createEl("label", { className: "checkbox-row", children: [suspendable, "Komşular bu ürünü askıya bırakabilsin"] }),
      error,
      createEl("div", { className: "cluster", children: [save, remove] }),
    ],
  });
  const modal = openModal({
    title: product ? "Ürünü düzenle" : "Yeni ürün",
    body: form,
    onClose: () => previewUrl && URL.revokeObjectURL(previewUrl),
  });
  name.focus();

  const fail = (text) => {
    error.textContent = text;
    error.hidden = false;
  };

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    error.hidden = true;
    const chosen = file.files?.[0];
    if (name.value.trim().length < 2) return fail("Ürün adını yaz (en az 2 harf).");
    if (!(Number(price.value) > 0)) return fail("Fiyat 0'dan büyük olmalı.");
    if (stock.value === "" || !Number.isInteger(Number(stock.value)) || Number(stock.value) < 0) {
      return fail("Stok 0 ya da daha büyük bir tam sayı olmalı.");
    }
    if (chosen && !IMAGE_TYPES.includes(chosen.type)) return fail("Fotoğraf JPG, PNG ya da WebP olmalı.");
    if (chosen && chosen.size > MAX_BYTES) return fail("Fotoğraf 5 MB'tan küçük olmalı.");

    const body = {
      name: name.value.trim(),
      price: Number(price.value),
      stock_quantity: Number(stock.value),
      category_id: Number(category.value),
      visibility_status: place.value,
      description: about.value.trim() || null,
      shelf_note: place.value === "arka_raf" ? shelfNote.value.trim() || null : null,
      is_suspendable: suspendable.checked,
    };
    save.disabled = true;
    try {
      const saved = product ? await updateMyProduct(product.id, body) : await createProduct(body);
      if (chosen) {
        try {
          await uploadProductImage(saved.id, { file: chosen, altText: body.name, isCover: true });
        } catch (err) {
          showToast(`Ürün kaydedildi ama fotoğraf yüklenemedi: ${err.message}`, { type: "warning" });
          modal.close();
          return onSaved();
        }
      }
      showToast(product ? "Ürün güncellendi." : "Ürün rafa kondu.", { type: "success" });
      modal.close();
      onSaved();
    } catch (err) {
      fail(err.message || "Ürün kaydedilemedi.");
    } finally {
      save.disabled = false;
    }
    return undefined;
  });

  // Silme iki dokunuş ister: ilki sorar, ikincisi siler
  remove?.addEventListener("click", async () => {
    if (remove.dataset.sure !== "1") {
      remove.dataset.sure = "1";
      remove.className = "btn btn-danger";
      remove.textContent = "Emin misin? Evet, sil";
      return;
    }
    remove.disabled = true;
    try {
      await deleteMyProduct(product.id);
      showToast("Ürün silindi.", { type: "info" });
      modal.close();
      onSaved();
    } catch (err) {
      fail(err.message || "Ürün silinemedi.");
      remove.disabled = false;
    }
  });
}
