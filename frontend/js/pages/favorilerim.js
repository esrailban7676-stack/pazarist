/**
 * Pazarist Favori Mağazalar ve Ürünler Sayfa Denetleyicisi
 */
import { clearElement, requireAuthGuard } from "../api/client.js";
import { addCartItem, listFavoriteProducts, listFavoriteStores } from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createProductCard } from "../components/productCard.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { createStoreCard } from "../components/storeCard.js";
import { showToast } from "../components/toast.js";

const tabStoresBtn = document.getElementById("fav-tab-stores");
const tabProductsBtn = document.getElementById("fav-tab-products");
const sectionStores = document.getElementById("fav-section-stores");
const sectionProducts = document.getElementById("fav-section-products");

const storesGrid = document.getElementById("fav-stores-grid");
const storesPagination = document.getElementById("fav-stores-pagination");
const productsGrid = document.getElementById("fav-products-grid");
const productsPagination = document.getElementById("fav-products-pagination");

let currentUser = null;
let storePage = 1;
let productPage = 1;

async function loadFavoriteStores() {
  renderSkeletonCards(storesGrid, 3);
  try {
    const res = await listFavoriteStores({ page: storePage, limit: 12 });
    const items = res.items || [];
    clearElement(storesGrid);

    if (!items.length) {
      clearElement(storesPagination);
      renderEmptyState(storesGrid, {
        title: "Henüz favori mağazanız yok",
        description: "Mahallenizdeki yerel esnafları keşfedip kalp simgesine basarak favorilerinize ekleyebilirsiniz.",
        actionLabel: "Mağazaları Keşfet",
        actionHref: "./kesif.html",
      });
      return;
    }

    for (const store of items) {
      storesGrid.appendChild(
        createStoreCard(store, {
          isFavorited: true,
          onFavoriteChange: (_storeId, favorited) => {
            if (!favorited) {
              loadFavoriteStores();
            }
          },
        })
      );
    }

    renderPagination(storesPagination, res.pagination, (nextPage) => {
      storePage = nextPage;
      loadFavoriteStores();
    });
  } catch (err) {
    clearElement(storesGrid);
    showToast(err.message || "Favori mağazalar yüklenemedi.", { type: "danger" });
  }
}

async function handleAddToCart(product) {
  if (!currentUser || currentUser.role !== "musteri") {
    showToast("Yalnızca müşteri hesapları sepete ürün ekleyebilir.", { type: "warning" });
    return;
  }
  try {
    const res = await addCartItem(product.product_id || product.id, 1);
    showToast(res.message || "Ürün sepetinize eklendi.", { type: "success" });
  } catch (err) {
    showToast(err.message || "Ürün sepete eklenemedi.", { type: "danger" });
  }
}

async function loadFavoriteProducts() {
  renderSkeletonCards(productsGrid, 3);
  try {
    const res = await listFavoriteProducts({ page: productPage, limit: 12 });
    const items = res.items || [];
    clearElement(productsGrid);

    if (!items.length) {
      clearElement(productsPagination);
      renderEmptyState(productsGrid, {
        title: "Henüz favori ürününüz yok",
        description: "Beğendiğiniz ürünleri favorileyerek %5 ve üzeri fiyat düşüşlerinden ve stok yenilemelerinden anında haberdar olun.",
        actionLabel: "Ürünleri Keşfet",
        actionHref: "./kesif.html",
      });
      return;
    }

    for (const item of items) {
      const cardData = {
        ...item,
        id: item.product_id,
      };
      productsGrid.appendChild(
        createProductCard(cardData, {
          isFavorited: true,
          onAddToCart: currentUser?.role === "musteri" ? handleAddToCart : undefined,
          onFavoriteChange: (_productId, favorited) => {
            if (!favorited) {
              loadFavoriteProducts();
            }
          },
        })
      );
    }

    renderPagination(productsPagination, res.pagination, (nextPage) => {
      productPage = nextPage;
      loadFavoriteProducts();
    });
  } catch (err) {
    clearElement(productsGrid);
    showToast(err.message || "Favori ürünler yüklenemedi.", { type: "danger" });
  }
}

function setTab(tab) {
  tabStoresBtn?.setAttribute("aria-selected", String(tab === "stores"));
  tabProductsBtn?.setAttribute("aria-selected", String(tab === "products"));

  sectionStores.hidden = tab !== "stores";
  sectionProducts.hidden = tab !== "products";

  if (tab === "stores") loadFavoriteStores();
  else loadFavoriteProducts();
}

tabStoresBtn?.addEventListener("click", () => setTab("stores"));
tabProductsBtn?.addEventListener("click", () => setTab("products"));

requireAuthGuard().then(async (user) => {
  if (!user) return;
  currentUser = user;
  await initNavbar({ activePage: "favorites" });
  setTab("stores");
});
