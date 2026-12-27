/**
 * Pazarist Ana Sayfa Denetleyicisi
 */
import { clearElement, createEl } from "../api/client.js";
import { listCategories } from "../api/catalog.js";
import { getFavoriteIds } from "../api/community.js";
import { discoverStores, searchProducts } from "../api/search.js";
import { listFeaturedStories } from "../api/stories.js";
import { renderCollectionStrip } from "../components/collectionStrip.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { createProductCard } from "../components/productCard.js";
import { createShopCard } from "../components/shopCard.js";
import { createFigureIcon, createShopFigure } from "../components/shopFigure.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { createStoryCard } from "../components/storyCard.js";
import { showToast } from "../components/toast.js";
import { createAddToCart } from "../utils/cart.js";
import { STORE_THEMES, themeForCategory } from "../utils/storeThemes.js";

const street = document.getElementById("home-street");
const storesGrid = document.getElementById("home-stores-grid");
const productsGrid = document.getElementById("home-products-grid");
const categoriesNav = document.getElementById("home-categories");
const searchForm = document.getElementById("home-quick-search");
const searchInput = document.getElementById("home-search-input");

const MAX_STORES = 6;
const MAX_PRODUCTS = 4;

/** Girişteki dekoratif dükkânlar (soldan sağa). */
const STREET_SHOPS = [
  "kirtasiye-ve-kitap",
  "tuhafiye-ve-tekstil",
  "aktar-ve-dogal-urunler",
  "butik-ve-aksesuar",
  "oyuncak-ve-hobi",
];

let currentUser = null;
const addToCart = createAddToCart(() => currentUser);

function renderStreet() {
  if (!street) return;
  street.replaceChildren(
    ...STREET_SHOPS.map((slug) =>
      createShopFigure({ name: themeForCategory(slug).label, categorySlug: slug, decorative: true })
    )
  );
}

function createCategoryTile({ slug, name, href }) {
  const tile = createEl("a", {
    className: "home-cat",
    attrs: { href },
    children: [createFigureIcon(slug), createEl("span", { text: name })],
  });
  tile.style.setProperty("--shop-soft", themeForCategory(slug).soft);
  return tile;
}

async function loadCategories() {
  if (!categoriesNav) return;
  clearElement(categoriesNav);
  for (let i = 0; i < 8; i += 1) {
    categoriesNav.appendChild(
      createEl("span", { className: "skeleton home-cats-skeleton", attrs: { "aria-hidden": "true" } })
    );
  }

  let tiles = [];
  try {
    const cats = (await listCategories({ view: "flat" })) || [];
    const topLevel = cats.filter((c) => c.parent_id == null);
    tiles = (topLevel.length ? topLevel : cats).map((cat) => ({
      slug: cat.slug,
      name: cat.name,
      href: `./kesif.html?category_id=${encodeURIComponent(cat.id)}`,
    }));
  } catch {
    // Sunucu kapalıysa kategoriler yine görünür ve aramaya götürür.
    tiles = Object.entries(STORE_THEMES).map(([slug, theme]) => ({
      slug,
      name: theme.label,
      href: "./kesif.html",
    }));
  }
  categoriesNav.replaceChildren(...tiles.map(createCategoryTile));
  categoriesNav.closest("section").hidden = tiles.length === 0;
}

function renderStores(stores, products, favoriteIds = new Set()) {
  const categoryByStore = new Map();
  for (const product of products) {
    if (product.category?.slug && !categoryByStore.has(product.store_id)) {
      categoryByStore.set(product.store_id, product.category.slug);
    }
  }
  const visible = stores.slice(0, MAX_STORES);
  const cards = visible.map((store) =>
    createShopCard(store, {
      categorySlug: categoryByStore.get(store.id),
      user: currentUser,
      isFavorite: favoriteIds.has(store.id),
    })
  );
  if (cards.length === 0) {
    renderEmptyState(storesGrid, {
      title: "Henüz açılmış dükkân yok",
      description: "Onaylanan dükkânlar burada görünecek.",
    });
    return;
  }
  storesGrid.replaceChildren(...cards);
}

function renderProducts(products) {
  if (products.length === 0) {
    renderEmptyState(productsGrid, {
      title: "Raflar yeni yeni doluyor",
      description: "Esnaflar ürün ekledikçe burada görünecek.",
    });
    return;
  }
  productsGrid.replaceChildren(...products.slice(0, MAX_PRODUCTS).map((product) => createProductCard(product, { onAddToCart: addToCart })));
}

async function loadHomeData() {
  renderSkeletonCards(storesGrid, { count: 3, withMedia: true });
  renderSkeletonCards(productsGrid, { count: MAX_PRODUCTS, withMedia: true });

  try {
    const [storesRes, productsRes, favoriteIds] = await Promise.all([
      discoverStores({ limit: MAX_STORES, page: 1 }),
      searchProducts({ limit: 24, page: 1, sort: "newest" }),
      getFavoriteIds(currentUser),
    ]);
    const products = productsRes.items || [];
    renderStores(storesRes.items || [], products, favoriteIds);
    renderProducts(products);
  } catch (err) {
    showToast(err.message || "Ana sayfa verileri yüklenemedi.", { type: "danger" });
    renderStores([], []);
    renderEmptyState(productsGrid, {
      title: "Ürünler şu anda yüklenemedi",
      description: "Sunucunun çalıştığından emin olup tekrar dene.",
      actionLabel: "Tekrar dene",
      onAction: loadHomeData,
    });
  }
}

searchForm?.addEventListener("submit", (e) => {
  e.preventDefault();
  const q = searchInput?.value?.trim() || "";
  const qs = q ? `?q=${encodeURIComponent(q)}` : "";
  window.location.href = `./kesif.html${qs}`;
});

async function loadStories() {
  const section = document.getElementById("home-stories");
  try {
    const items = (await listFeaturedStories({ limit: 3 })).items || [];
    section.querySelector("[data-list]").replaceChildren(...items.map((s) => createStoryCard(s, { showStore: true })));
    section.hidden = items.length === 0;
  } catch {
    section.hidden = true;
  }
}

document
  .querySelector("#home-open [data-figure]")
  .appendChild(createShopFigure({ name: "Senin dükkânın", decorative: true, empty: true }));
renderStreet();
loadCategories();
loadStories();
renderCollectionStrip(document.getElementById("home-collections"));

initNavbar({ activePage: "home" }).then((user) => {
  currentUser = user;
  // Dükkân açma daveti ziyaretçiye ve müşteriye görünür; esnafın zaten dükkânı var
  document.getElementById("home-open").hidden = Boolean(user) && user.role !== "musteri";
  loadHomeData();
});
