/**
 * Pazarist Esnaf Dijital Vitrini Sayfa Denetleyicisi
 */
import { clearElement, createEl, formatCurrency, formatDateTime } from "../api/client.js";
import { listPublicStoreProducts } from "../api/catalog.js";
import { listStoreReviews } from "../api/engagement.js";
import { getFavoriteIds } from "../api/community.js";
import { listPublicStoreBundles } from "../api/promotions.js";
import { getMyStore, getStoreBySlug } from "../api/stores.js";
import { listPublicStoreStories } from "../api/stories.js";
import { renderEmptyState } from "../components/emptyState.js";
import { canFavorite, createFavoriteButton } from "../components/favoriteButton.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createProductCard } from "../components/productCard.js";
import { openReportModal } from "../components/reportModal.js";
import { createOpenState } from "../components/shopCard.js";
import { createShopFigure } from "../components/shopFigure.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { createStoryCard } from "../components/storyCard.js";
import { showToast } from "../components/toast.js";
import { createAddToCart } from "../utils/cart.js";
import { formatHours, storeOpenState } from "../utils/storeHours.js";
import { resolveStoreCategory, themeForCategory } from "../utils/storeThemes.js";
import { badge, button, meta, pagedList, row } from "../utils/ui.js";

const storeHeaderCard = document.getElementById("store-header-card");
const tabVitrin = document.getElementById("store-tab-vitrin");
const tabArkaRaf = document.getElementById("store-tab-arka-raf");
const tabReviews = document.getElementById("store-tab-reviews");

const productsSection = document.getElementById("store-products-section");
const productsGrid = document.getElementById("store-products-grid");
const productsPagination = document.getElementById("store-products-pagination");

const reviewsSection = document.getElementById("store-reviews-section");
const reviewsSummaryEl = document.getElementById("store-reviews-summary");
const reviewsListEl = document.getElementById("store-reviews-list");
const reviewsPagination = document.getElementById("store-reviews-pagination");

const query = new URLSearchParams(window.location.search);
const slug = query.get("slug") || "";

const bundles = pagedList(
  (page) => listPublicStoreBundles(slug, { page, limit: 6 }),
  (bundle) =>
    createEl("article", {
      className: "card stack",
      children: [
        row(createEl("h3", { className: "card-heading", text: bundle.title }), badge(bundle.is_in_stock ? `Yüzde ${bundle.savings_percent} ucuz` : "Stok yetmiyor", bundle.is_in_stock ? "success" : "warning")),
        bundle.description ? createEl("p", { text: bundle.description, attrs: { style: "margin:0" } }) : null,
        meta(bundle.items.map((i) => (i.quantity > 1 ? `${i.quantity} ${i.product_name}` : i.product_name)).join(", ")),
        createEl("p", { attrs: { style: "margin:0" }, children: [createEl("strong", { text: formatCurrency(bundle.bundle_price) }), ` (tek tek ${formatCurrency(bundle.normal_total_price)})`] }),
        meta("Paketi dükkândan alabilirsin."),
      ],
    }),
  { title: "Paket yok", description: "Bu dükkân henüz paket hazırlamamış." },
  { className: "grid-2" }
);
const stories = pagedList(
  (page) => listPublicStoreStories(slug, { page, limit: 6 }),
  (story) => createStoryCard(story),
  { title: "Hikâye yok", description: "Usta henüz hikâyesini anlatmamış." },
  { className: "grid-2" }
);
const EXTRA_TABS = {
  bundles: [document.getElementById("store-tab-bundles"), document.getElementById("store-bundles-section"), bundles],
  stories: [document.getElementById("store-tab-stories"), document.getElementById("store-stories-section"), stories],
};
for (const [, section, list] of Object.values(EXTRA_TABS)) section.append(...list.nodes);
let currentUser = null;
let favoriteIds = new Set();
let ownStoreId = null;
const addToCart = createAddToCart(() => currentUser);
let currentTab = "vitrin";
let productPage = 1;
let reviewPage = 1;

async function loadStoreHeader() {
  if (!slug) {
    clearElement(storeHeaderCard);
    renderEmptyState(storeHeaderCard, {
      title: "Mağaza bulunamadı",
      description: "Geçerli bir mağaza adresi seçilmedi.",
      actionLabel: "Keşif Sayfasına Dön",
      actionHref: "./kesif.html",
    });
    return false;
  }

  try {
    const store = await getStoreBySlug(slug, { src: query.get("src") || "" });
    document.title = `${store.name} — Pazarist`;
    clearElement(storeHeaderCard);

    const slugOfType = resolveStoreCategory(store);
    const address = [store.address, store.neighborhood, store.district, store.city].filter(Boolean).join(", ");
    const facts = [
      store.offers_pickup && "Gel-Al",
      store.offers_local_delivery && "Teslimat",
      store.review_count > 0 &&
        `${Number(store.average_rating).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} puan, ${store.review_count} yorum`,
      store.scorecard?.completed_order_count > 0 && `${store.scorecard.completed_order_count} tamamlanan sipariş`,
      store.scorecard?.member_for_label,
    ].filter(Boolean);
    const isOwner = currentUser?.role === "esnaf" && ownStoreId === store.id;

    storeHeaderCard.style.setProperty("--shop-soft", themeForCategory(slugOfType).soft);
    storeHeaderCard.append(
      createShopFigure({ name: store.name, categorySlug: slugOfType, open: storeOpenState(store).open }),
      createEl("div", {
        className: "shop-head-copy",
        children: [
          createEl("h1", { text: store.name }),
          store.tagline ? createEl("p", { text: store.tagline }) : null,
          createOpenState(store),
          store.description ? createEl("p", { className: "pre-line", text: store.description }) : null,
          createEl("p", { text: address }),
          store.sale_highlights?.length ? createEl("p", { text: `Öne çıkanlar: ${store.sale_highlights.join(", ")}` }) : null,
          formatHours(store) ? createEl("p", { text: formatHours(store) }) : null,
          store.phone
            ? createEl("a", { text: store.phone, attrs: { href: `tel:${store.phone.replace(/[^+\d]/g, "")}` } })
            : null,
          createEl("ul", {
            className: "shop-card-facts",
            children: facts.map((text) => createEl("li", { text })),
          }),
          canFavorite(currentUser)
            ? createFavoriteButton(store, { user: currentUser, isFavorite: favoriteIds.has(store.id) })
            : null,
          isOwner
            ? createEl("a", { className: "btn", text: "Dükkânımı yönet", attrs: { href: "./esnaf-panel.html" } })
            : button("Bu dükkânı bildir", "btn-ghost btn-sm", () => openReportModal({ targetType: "store", targetId: store.id, targetLabel: store.name })),
        ],
      })
    );
    return true;
  } catch (err) {
    clearElement(storeHeaderCard);
    renderEmptyState(storeHeaderCard, {
      title: "Mağaza vitrini yüklenemedi",
      description: err.message || "Mağaza bulunamadı veya şu anda kapalı.",
      actionLabel: "Keşif Sayfasına Dön",
      actionHref: "./kesif.html",
    });
    return false;
  }
}

async function loadProducts() {
  renderSkeletonCards(productsGrid, { count: 6, withMedia: true });
  try {
    const res = await listPublicStoreProducts(slug, {
      visibility_status: currentTab === "arka_raf" ? "arka_raf" : "vitrin",
      page: productPage,
      limit: 12,
    });
    const items = res.items || [];
    clearElement(productsGrid);

    if (items.length === 0) {
      clearElement(productsPagination);
      renderEmptyState(productsGrid, {
        title:
          currentTab === "arka_raf"
            ? "Arka rafta ürün yok"
            : "Vitrin henüz boş",
        description: "Diğer sekmeye bak ya da başka dükkânları gez.",
        actionLabel: "Diğer Mağazaları Keşfet",
        actionHref: "./kesif.html",
      });
      return;
    }

    for (const product of items) {
      productsGrid.appendChild(
        createProductCard(product, {
          onAddToCart: addToCart,
          showStore: false,
        })
      );
    }

    renderPagination(productsPagination, res.pagination, (nextPage) => {
      productPage = nextPage;
      loadProducts();
    });
  } catch (err) {
    showToast(err.message || "Ürünler yüklenemedi.", { type: "danger" });
  }
}

async function loadReviews() {
  clearElement(reviewsSummaryEl);
  clearElement(reviewsListEl);
  reviewsSummaryEl.appendChild(createEl("p", { className: "meta-text", text: "Yorumlar yükleniyor..." }));

  try {
    const res = await listStoreReviews(slug, { page: reviewPage, limit: 10 });
    const summary = res.summary;
    const items = res.items || [];

    clearElement(reviewsSummaryEl);
    if (summary) {
      reviewsSummaryEl.appendChild(
        createEl("div", {
          className: "cluster",
          children: [
            createEl("strong", {
              text: `Ortalama Puan: ${Number(summary.average_rating).toFixed(1)} / 5`,
              attrs: { style: "font-size:1.25rem" },
            }),
            createEl("span", {
              className: "badge",
              text: `${summary.review_count} doğrulanmış sipariş değerlendirmesi`,
            }),
          ],
        })
      );
    }

    clearElement(reviewsListEl);
    if (items.length === 0) {
      clearElement(reviewsPagination);
      renderEmptyState(reviewsListEl, {
        title: "Henüz müşteri değerlendirmesi yok",
        description: "Bu mağazadan tamamlanan ilk siparişlerin ardından yorumlar burada listelenir.",
      });
      return;
    }

    for (const rev of items) {
      reviewsListEl.appendChild(
        createEl("article", {
          className: "card stack",
          children: [
            createEl("div", {
              className: "cluster",
              children: [
                createEl("strong", { text: rev.reviewer_name || "Müşteri" }),
                createEl("span", { className: "badge badge-warning", text: `★ ${rev.rating} / 5` }),
                createEl("span", { className: "meta-text", text: formatDateTime(rev.created_at) }),
              ],
            }),
            createEl("p", { text: rev.comment, attrs: { style: "margin:0" } }),
            createEl("div", {
              children: [button("Bildir", "btn-ghost btn-sm", () => openReportModal({ targetType: "review", targetId: rev.id, targetLabel: `${rev.reviewer_name || "Müşteri"} yorumu` }), "Bu yorumu bildir")],
            }),
          ],
        })
      );
    }

    renderPagination(reviewsPagination, res.pagination, (nextPage) => {
      reviewPage = nextPage;
      loadReviews();
    });
  } catch (err) {
    showToast(err.message || "Yorumlar yüklenemedi.", { type: "danger" });
  }
}

function setTab(nextTab) {
  currentTab = nextTab;
  tabVitrin?.setAttribute("aria-selected", String(nextTab === "vitrin"));
  tabArkaRaf?.setAttribute("aria-selected", String(nextTab === "arka_raf"));
  tabReviews?.setAttribute("aria-selected", String(nextTab === "reviews"));

  for (const [key, [tab, section]] of Object.entries(EXTRA_TABS)) {
    tab.setAttribute("aria-selected", String(key === nextTab));
    section.hidden = key !== nextTab;
  }

  if (Object.hasOwn(EXTRA_TABS, nextTab)) {
    productsSection.hidden = true;
    reviewsSection.hidden = true;
    EXTRA_TABS[nextTab][2].load();
  } else if (nextTab === "reviews") {
    productsSection.hidden = true;
    reviewsSection.hidden = false;
    loadReviews();
  } else {
    productsSection.hidden = false;
    reviewsSection.hidden = true;
    productPage = 1;
    loadProducts();
  }
}

tabVitrin?.addEventListener("click", () => setTab("vitrin"));
tabArkaRaf?.addEventListener("click", () => setTab("arka_raf"));
tabReviews?.addEventListener("click", () => setTab("reviews"));
for (const [key, [tab]] of Object.entries(EXTRA_TABS)) tab.addEventListener("click", () => setTab(key));

initNavbar({ activePage: "store" }).then(async (user) => {
  currentUser = user;
  favoriteIds = await getFavoriteIds(user);
  if (user?.role === "esnaf") {
    ownStoreId = await getMyStore().then((s) => s.id, () => null);
  }
  const ok = await loadStoreHeader();
  if (ok) {
    const wanted = query.get("tab");
    setTab(["arka_raf", "reviews", "bundles", "stories"].includes(wanted) ? wanted : "vitrin");
  }
});
