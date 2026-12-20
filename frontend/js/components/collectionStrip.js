/**
 * Pazarist Yerel Topluluk Koleksiyonları Vitrin Şeridi Bileşeni (XSS-Güvenli)
 */
import { clearElement, createEl, formatPrice } from "../api/client.js";
import { getCollectionDetail, listCollections } from "../api/community.js";
import { renderEmptyState } from "./emptyState.js";
import { openModal } from "./modal.js";
import { renderSkeletonCards } from "./skeleton.js";
import { showToast } from "./toast.js";

async function openCollectionModal(slug) {
  try {
    const res = await getCollectionDetail(slug);
    const col = res.data;
    if (!col) return;

    const nodes = [];
    if (col.description) {
      nodes.push(createEl("p", { className: "meta-text", text: col.description }));
    }

    const items = col.items || [];
    if (items.length === 0) {
      const emptyWrap = createEl("div");
      renderEmptyState(emptyWrap, {
        title: "Bu koleksiyonda henüz ürün yok",
        description: "Editörlerimiz yakında mahalle esnafından seçkiler ekleyecek.",
      });
      nodes.push(emptyWrap);
    } else {
      const listEl = createEl("div", { className: "stack" });
      for (const item of items) {
        const prod = item.product;
        const row = createEl("article", {
          className: "card stack",
          children: [
            createEl("div", {
              className: "cluster",
              children: [
                createEl("strong", { text: prod.name }),
                createEl("span", {
                  className: "badge badge-vitrin",
                  text: formatPrice(prod.price),
                }),
              ],
            }),
            createEl("p", {
              className: "meta-text",
              text: `${prod.store_name} — ${prod.city} / ${prod.district}`,
            }),
            item.editor_note
              ? createEl("p", {
                  className: "meta-text",
                  text: `Editör Notu: ${item.editor_note}`,
                })
              : null,
            createEl("div", {
              className: "cluster",
              children: [
                createEl("a", {
                  className: "btn btn-outline btn-sm",
                  text: "Mağaza Vitrinine Git",
                  attrs: { href: `./magaza.html?slug=${encodeURIComponent(prod.store_slug)}` },
                }),
              ],
            }),
          ],
        });
        listEl.appendChild(row);
      }
      nodes.push(listEl);
    }

    openModal({
      title: col.title,
      body: nodes,
    });
  } catch (err) {
    showToast(err.message || "Koleksiyon detayları yüklenemedi.", { type: "danger" });
  }
}

/**
 * Verilen kapsayıcıya yayınlanmış Yerel Topluluk Koleksiyonları şeridini çizer.
 */
export async function renderCollectionStrip(containerEl, { city = "", district = "" } = {}) {
  if (!containerEl) return;
  renderSkeletonCards(containerEl, { count: 3, withMedia: false });

  try {
    const res = await listCollections({ city, district, page: 1, limit: 6 });
    const collections = res.items || [];
    clearElement(containerEl);

    if (collections.length === 0) {
      renderEmptyState(containerEl, {
        title: "Henüz yayınlanmış koleksiyon bulunmuyor",
        description: "Mevsimlik ve tematik mahalle seçkileri yakında burada sergilenecek.",
      });
      return;
    }

    for (const col of collections) {
      const locationText = [col.city, col.district].filter(Boolean).join(" / ") || "Tüm Mahalleler";
      const openBtn = createEl("button", {
        className: "btn btn-outline btn-sm",
        text: `Seçkiyi İncele (${col.item_count} ürün)`,
        attrs: { type: "button" },
      });
      openBtn.addEventListener("click", () => openCollectionModal(col.slug));

      const card = createEl("article", {
        className: "card stack",
        children: [
          createEl("div", {
            className: "cluster",
            children: [
              createEl("span", { className: "badge badge-arka-raf", text: "Yerel Seçki" }),
              createEl("span", { className: "meta-text", text: locationText }),
            ],
          }),
          createEl("h3", { text: col.title }),
          createEl("p", {
            className: "meta-text",
            text: col.description || "Mahalle esnafından özenle seçilmiş ürünler.",
          }),
          createEl("div", { children: [openBtn] }),
        ],
      });
      containerEl.appendChild(card);
    }
  } catch (err) {
    clearElement(containerEl);
    renderEmptyState(containerEl, {
      title: "Koleksiyonlar şu anda yüklenemedi",
      description: err.message || "Lütfen daha sonra tekrar deneyin.",
    });
  }
}
