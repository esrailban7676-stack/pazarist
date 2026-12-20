/**
 * Pazarist Ana Sayfa Denetleyicisi
 */
import { clearElement } from "../api/client.js";
import { addCartItem } from "../api/engagement.js";
import { discoverStores, searchProducts } from "../api/search.js";
import { renderCollectionStrip } from "../components/collectionStrip.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { createProductCard } from "../components/productCard.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { createStoreCard } from "../components/storeCard.js";
import { showToast } from "../components/toast.js";

const storesGrid = document.getElementById("home-stores-grid");
const productsGrid = document.getElementById("home-products-grid");
const collectionsGrid = document.getElementById("home-collections-grid");
const searchForm = document.getElementById("home-quick-search");
const searchInput = document.getElementById("home-search-input");

let currentUser = null;

async function handleAddToCart(product) {
  if (!currentUser) {
    showToast("Sepete ürün eklemek için müşteri hesabınızla giriş yapmalısınız.", {
      type: "warning",
    });
    window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname)}`;
    return;
  }
  if (currentUser.role !== "musteri") {
    showToast("Yalnızca müşteri hesapları sepete ürün ekleyebilir.", { type: "warning" });
    return;
  }
  try {
    const res = await addCartItem(product.id, 1);
    showToast(res.message || "Ürün sepetinize eklendi.", { type: "success" });
  } catch (err) {
    showToast(err.message || "Ürün sepete eklenemedi.", { type: "danger" });
  }
}

async function loadHomeData() {
  renderSkeletonCards(storesGrid, { count: 3, withMedia: false });
  renderSkeletonCards(productsGrid, { count: 4, withMedia: true });

  try {
    const [storesRes, productsRes] = await Promise.all([
      discoverStores({ limit: 6, page: 1 }),
      searchProducts({ limit: 8, page: 1, sort: "newest" }),
      renderCollectionStrip(collectionsGrid),
    ]);

    const stores = storesRes.items || [];
    clearElement(storesGrid);
    if (stores.length === 0) {
      renderEmptyState(storesGrid, {
        title: "Henüz doğrulanmış mağaza bulunmuyor",
        description: "Yakında mahallenizdeki yerel esnaflar burada yer alacak.",
        actionLabel: "Keşif Sayfasına Git",
        actionHref: "./kesif.html",
      });
    } else {
      for (const store of stores) {
        storesGrid.appendChild(createStoreCard(store));
      }
    }

    const products = productsRes.items || [];
    clearElement(productsGrid);
    if (products.length === 0) {
      renderEmptyState(productsGrid, {
        title: "Henüz listelenen ürün bulunmuyor",
        description: "Esnaflar ürün ekledikçe Ana Vitrin ve Arka Raf ürünleri burada görünecek.",
        actionLabel: "Keşif Sayfasına Git",
        actionHref: "./kesif.html",
      });
    } else {
      for (const product of products) {
        productsGrid.appendChild(
          createProductCard(product, {
            onAddToCart: handleAddToCart,
          })
        );
      }
    }
  } catch (err) {
    showToast(err.message || "Ana sayfa verileri yüklenemedi.", { type: "danger" });
    renderEmptyState(storesGrid, {
      title: "Veriler şu anda yüklenemedi",
      description: "Sunucu bağlantısını kontrol edip sayfayı yenileyebilirsiniz.",
      actionLabel: "Tekrar Dene",
      onAction: loadHomeData,
    });
    clearElement(productsGrid);
  }
}

searchForm?.addEventListener("submit", (e) => {
  e.preventDefault();
  const q = searchInput?.value?.trim() || "";
  const qs = q ? `?q=${encodeURIComponent(q)}` : "";
  window.location.href = `./kesif.html${qs}`;
});

initNavbar({ activePage: "home" }).then((user) => {
  currentUser = user;
  loadHomeData();
});
