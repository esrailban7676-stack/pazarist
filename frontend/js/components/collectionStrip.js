/** Pazarist Mahalle Seçkileri: yöneticinin hazırladığı ürün listeleri. */
import { createEl, formatCurrency } from "../api/client.js";
import { getCollectionDetail, listCollections } from "../api/community.js";
import { errorText } from "../utils/forms.js";
import { button, meta } from "../utils/ui.js";
import { openModal } from "./modal.js";
import { showToast } from "./toast.js";

async function openCollection(slug) {
  try {
    const col = await getCollectionDetail(slug);
    openModal({
      title: col.title,
      body: [
        col.description ? meta(col.description) : null,
        ...col.items.map(({ product, editor_note: note }) =>
          createEl("article", {
            className: "row-card",
            children: [
              createEl("div", {
                children: [
                  createEl("a", { text: product.name, attrs: { href: `./urun.html?id=${encodeURIComponent(product.id)}` } }),
                  meta([product.store_name, note].filter(Boolean).join(". ")),
                ],
              }),
              createEl("strong", { text: formatCurrency(product.price) }),
            ],
          })
        ),
        col.items.length ? null : meta("Bu seçkide henüz ürün yok."),
      ],
    });
  } catch (err) {
    showToast(errorText(err), { type: "danger" });
  }
}

/** Seçki varsa bölümü gösterir, yoksa gizli bırakır. */
export async function renderCollectionStrip(section) {
  if (!section) return;
  try {
    const items = (await listCollections({ limit: 4 })).items.filter((c) => c.item_count > 0);
    section.querySelector("[data-list]").replaceChildren(
      ...items.map((col) =>
        createEl("article", {
          className: "collection-card",
          children: [createEl("h3", { text: col.title }), col.description ? createEl("p", { text: col.description }) : null, button(`${col.item_count} ürüne bak`, "btn-outline", () => openCollection(col.slug), `${col.title}: ${col.item_count} ürüne bak`)],
        })
      )
    );
    section.hidden = items.length === 0;
  } catch {
    section.hidden = true;
  }
}
