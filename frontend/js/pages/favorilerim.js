/**
 * Pazarist Favori Mağazalar ve Favori Ürünler Sayfa Denetleyicisi
 */
import { clearElement, requireAuthGuard } from "../api/client.js";
import { listFavoriteProducts, listFavoriteStores } from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createProductCard } from "../components/productCard.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { createStoreCard } from "../components/storeCard.js";
import { showToast } from "../components/toast.js";

const tabProductsBtn = document.getElementById("fav-tab-products");
const tabStoresBtn = document.getElementById("fav-tab-stores");
const sectionProducts = document.getElementById("fav-section-products");
const sectionStores = document.getElementById("fav-section-stores");

const productsGrid = document.getElementById("fav-products-grid");
const productsPagination = document.getElementById("fav-products-pagination");
const storesGrid = document.getElementById("fav-stores-grid");
const storesPagination = document.getElementById("fav-stores-pagination");

let productsPage = 1;
let storesPage = 1;

async function loadFavoriteProducts() {
  renderSkeletonCards(productsGrid, { count: 6, withMedia: true });
  try {
    const res = await listFavoriteProducts({ page: productsPage, limit: 12 });
    clearElement(productsGrid);
    const items = res.items || [];
    if (items.length === 0) {
      renderEmptyState(productsGrid, {
        title: "Henüz favori ürününüz yok",
        description:
          "Beğendiğiniz ürünleri kalp simgesiyle favorilerinize ekleyin; %5 ve üzeri fiyat düşüşlerinde ya da ürün tekrar stoka girdiğinde anında haber alın.",
        actionLabel: "Ürünleri Keşfet",
        actionHref: "./kesif.html",
      });
      clearElement(productsPagination);
      return;
    }

    for (const item of items) {
      const normalized = {
        id: item.product_id,
        name: item.product_name,
        slug: item.product_slug,
        store_id: item.store_id,
        store_name: item.store_name,
        store_slug: item.store_slug,
        price: item.price,
        stock_quantity: item.stock_quantity,
        visibility_status: item.visibility_status,
        cover_image_url: item.cover_image_url,
        is_favorite: true,
      };
      productsGrid.appendChild(createProductCard(normalized));
    }

    renderPagination(productsPagination, res.pagination, (nextPage) => {
      productsPage = nextPage;
      loadFavoriteProducts();
    });
  } catch (err) {
    showToast(err?.message || "Favori ürünler yüklenemedi.", { type: "danger" });
  }
}

async function loadFavoriteStores() {
  renderSkeletonCards(storesGrid, { count: 4, withMedia: false });
  try {
    const res = await listFavoriteStores({ page: storesPage, limit: 12 });
    clearElement(storesGrid);
    const items = res.items || [];
    if (items.length === 0) {
      renderEmptyState(storesGrid, {
        title: "Henüz favori mağazanız yok",
        description:
          "Mahallenizdeki yerel esnafları favorilerinize ekleyerek dijital vitrinlerine ve arka raf fırsatlarına tek tıkla ulaşabilirsiniz.",
        actionLabel: "Esnafları Keşfet",
        actionHref: "./kesif.html",
      });
      clearElement(storesPagination);
      return;
    }

    for (const item of items) {
      const normalized = {
        id: item.store_id,
        name: item.store_name,
        slug: item.store_slug,
        tagline: item.tagline,
        city: item.city,
        district: item.district,
        neighborhood: item.neighborhood,
        logo_url: item.logo_url,
        average_rating: item.average_rating,
        review_count: item.review_count,
        offers_pickup: item.offers_pickup,
        offers_local_delivery: item.offers_local_delivery,
        is_verified: true,
        is_favorite: true,
      };
      storesGrid.appendChild(createStoreCard(normalized));
    }

    renderPagination(storesPagination, res.pagination, (nextPage) => {
      storesPage = nextPage;
      loadFavoriteStores();
    });
  } catch (err) {
    showToast(err?.message || "Favori mağazalar yüklenemedi.", { type: "danger" });
  }
}

function setTab(tab) {
  tabProductsBtn?.setAttribute("aria-selected", String(tab === "products"));
  tabStoresBtn?.setAttribute("aria-selected", String(tab === "stores"));
  if (sectionProducts) sectionProducts.hidden = tab !== "products";
  if (sectionStores) sectionStores.hidden = tab !== "stores";

  if (tab === "products") {
    loadFavoriteProducts();
  } else {
    loadFavoriteStores();
  }
}

tabProductsBtn?.addEventListener("click", () => setTab("products"));
tabStoresBtn?.addEventListener("click", () => setTab("stores"));

requireAuthGuard().then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "favorites" });
  setTab("products");
});
