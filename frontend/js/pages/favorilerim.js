/**
 * Pazarist Favorilerim Sayfası (Favori Mağazalar ve Favori Ürünler)
 */
import { clearElement, createEl } from "../api/client.js";
import {
  addCartItem,
  listFavoriteProducts,
  listFavoriteStores,
  removeFavoriteStore,
} from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createProductCard } from "../components/productCard.js";
import { renderCardSkeletons } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const state = {
  tab: "stores",
  page: 1,
};

document.addEventListener("DOMContentLoaded", async () => {
  const user = await initNavbar({ activePage: "favorites" });
  const container = document.getElementById("favorites-container");
  const paginationEl = document.getElementById("favorites-pagination");
  const tabStoresBtn = document.getElementById("fav-tab-stores");
  const tabProductsBtn = document.getElementById("fav-tab-products");

  if (!user) {
    renderEmptyState(container, {
      title: "Favorilerinizi görmek için giriş yapın",
      description:
        "Beğendiğiniz yerel esnaf mağazalarını ve ürünleri takip etmek için hesabınıza giriş yapabilirsiniz.",
      actionText: "Giriş Yap",
      actionHref: "./giris.html?next=./favorilerim.html",
    });
    return;
  }

  function setTab(nextTab) {
    state.tab = nextTab;
    state.page = 1;
    tabStoresBtn?.setAttribute("aria-selected", nextTab === "stores" ? "true" : "false");
    tabProductsBtn?.setAttribute("aria-selected", nextTab === "products" ? "true" : "false");
    loadCurrentTab();
  }

  tabStoresBtn?.addEventListener("click", () => setTab("stores"));
  tabProductsBtn?.addEventListener("click", () => setTab("products"));

  async function loadCurrentTab() {
    renderCardSkeletons(container, 4);
    clearElement(paginationEl);

    try {
      if (state.tab === "stores") {
        const res = await listFavoriteStores({ page: state.page, limit: 12 });
        clearElement(container);
        const items = res.items || [];
        if (items.length === 0) {
          renderEmptyState(container, {
            title: "Henüz favori mağazanız yok",
            description:
              "Yakınınızdaki yerel esnaf vitrinlerini keşfedip kalp simgesine dokunarak takip listesi oluşturabilirsiniz.",
            actionText: "Mağazaları Keşfet",
            actionHref: "./kesif.html",
          });
          return;
        }
        items.forEach((store) => {
          container.appendChild(createFavoriteStoreCard(store));
        });
        renderPagination(paginationEl, res.pagination, (nextPage) => {
          state.page = nextPage;
          loadCurrentTab();
        });
      } else {
        const res = await listFavoriteProducts({ page: state.page, limit: 12 });
        clearElement(container);
        const items = res.items || [];
        if (items.length === 0) {
          renderEmptyState(container, {
            title: "Henüz favori ürününüz yok",
            description:
              "İlginizi çeken ürünleri favorilerinize ekleyin; fiyatı en az %5 düştüğünde veya tekrar stoğa girdiğinde bildirim alın.",
            actionText: "Ürünleri Keşfet",
            actionHref: "./kesif.html",
          });
          return;
        }
        items.forEach((product) => {
          const card = createProductCard(
            { ...product, id: product.product_id, is_favorite: true },
            {
              onAddToCart: async (p) => {
                try {
                  await addCartItem(p.id, 1);
                  showToast(`${p.name} sepetinize eklendi.`, { type: "success" });
                } catch (err) {
                  showToast(err?.message || "Sepete eklenemedi.", { type: "error" });
                }
              },
              onFavoriteChange: (_p, isFav) => {
                if (!isFav) loadCurrentTab();
              },
            }
          );
          container.appendChild(card);
        });
        renderPagination(paginationEl, res.pagination, (nextPage) => {
          state.page = nextPage;
          loadCurrentTab();
        });
      }
    } catch (err) {
      clearElement(container);
      renderEmptyState(container, {
        title: "Favoriler yüklenemedi",
        description: err?.message || "Lütfen sayfayı yenileyip tekrar deneyin.",
      });
    }
  }

  function createFavoriteStoreCard(store) {
    const removeBtn = createEl("button", {
      className: "btn-favorite",
      text: "♥ Favoriden Çıkar",
      attrs: {
        type: "button",
        "aria-pressed": "true",
        "aria-label": `${store.name} mağazasını favorilerden çıkar`,
      },
    });
    removeBtn.addEventListener("click", async () => {
      removeBtn.disabled = true;
      try {
        await removeFavoriteStore(store.store_id);
        showToast("Mağaza favorilerinizden çıkarıldı.", { type: "info" });
        loadCurrentTab();
      } catch (err) {
        removeBtn.disabled = false;
        showToast(err?.message || "İşlem tamamlanamadı.", { type: "error" });
      }
    });

    const locationText = [store.neighborhood, store.district, store.city]
      .filter(Boolean)
      .join(", ");

    return createEl("article", {
      className: "store-card",
      children: [
        createEl("div", {
          className: "store-card-body",
          children: [
            store.is_verified
              ? createEl("span", {
                  className: "badge badge-success",
                  text: "✓ Doğrulanmış Yerel Esnaf",
                })
              : null,
            createEl("h3", {
              className: "store-card-title",
              children: [
                createEl("a", {
                  text: store.name,
                  attrs: { href: `./magaza.html?slug=${encodeURIComponent(store.slug)}` },
                }),
              ],
            }),
            store.tagline
              ? createEl("p", { className: "meta-text", text: store.tagline })
              : null,
            locationText
              ? createEl("p", { className: "meta-text", text: `Konum: ${locationText}` })
              : null,
            createEl("div", {
              className: "card-actions",
              children: [
                createEl("a", {
                  className: "btn btn-sm",
                  text: "Vitrini İncele",
                  attrs: { href: `./magaza.html?slug=${encodeURIComponent(store.slug)}` },
                }),
                removeBtn,
              ],
            }),
          ],
        }),
      ],
    });
  }

  loadCurrentTab();
});
