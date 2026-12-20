/**
 * Pazarist Ana Sayfa Denetleyicisi
 */
import { clearElement, createEl } from "../api/client.js";
import { addCartItem } from "../api/engagement.js";
import { discoverStores, listCities, searchProducts } from "../api/search.js";
import { listFeaturedStories } from "../api/stories.js";
import { renderCollectionStrip } from "../components/collectionStrip.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { createProductCard } from "../components/productCard.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { createStoreCard } from "../components/storeCard.js";
import { showToast } from "../components/toast.js";
import { initPwaInstall } from "../utils/pwa.js";

const storesGrid = document.getElementById("home-stores-grid");
const productsGrid = document.getElementById("home-products-grid");
const storiesGrid = document.getElementById("home-stories-grid");
const collectionsGrid = document.getElementById("home-collections-grid");
const searchForm = document.getElementById("home-quick-search");
const citySelect = document.getElementById("home-city-select");
const searchInput = document.getElementById("home-search-input");

const DEMO_STORIES_FALLBACK = [
  {
    title: "35 Yıllık Çekiç İzinin Öyküsü",
    store_name: "Ahmet Usta Bakır Atölyesi",
    years_of_craft: 35,
    image_url: "./assets/images/story-bakir.webp",
    story_text: "Her bir bakır cezve elde dövülüp kalaylanır; iyi bakılan bakır bir ömür mutfakta kalır.",
    care_tip: "Elde ılık suyla yıkayın, sert tel sünger kullanmayın.",
  },
  {
    title: "Kuzguncuk Fırınından Toprak Güveç",
    store_name: "Mehmet Usta Çömlek Evi",
    years_of_craft: 22,
    image_url: "./assets/images/story-comlek.webp",
    story_text: "Katkısız Anadolu kiliyle şekillenen güveçler odun ateşinde yavaşça pişirilir.",
    care_tip: "İlk kullanımdan önce içini zeytinyağı ile yağlayıp fırınlayın.",
  },
  {
    title: "Soğuk Sıkım Erken Hasat",
    store_name: "Ege Mahalle Bakkaliyesi",
    years_of_craft: 18,
    image_url: "./assets/images/story-zeytin.webp",
    story_text: "Aynı gün sıkılan zeytinler koyu cam şişelerde, doğal aroması korunarak komşulara sunulur.",
    care_tip: "Serin ve güneş görmeyen dolapta muhafaza edin.",
  },
];

function renderFeaturedStories(stories) {
  if (!storiesGrid) return;
  clearElement(storiesGrid);
  const list = stories && stories.length > 0 ? stories : DEMO_STORIES_FALLBACK;
  const fallbackImgs = [
    "./assets/images/story-bakir.webp",
    "./assets/images/story-comlek.webp",
    "./assets/images/story-zeytin.webp",
  ];
  list.forEach((st, idx) => {
    const imgSrc = st.image_url || fallbackImgs[idx % fallbackImgs.length];
    const children = [
      createEl("img", {
        attrs: {
          src: imgSrc,
          alt: `${st.store_name || "Yerel Esnaf"} — ${st.title}`,
          loading: "lazy",
          style: "width: 100%; height: 180px; object-fit: cover; border-radius: var(--radius-sm)",
        },
      }),
      createEl("div", {
        className: "cluster",
        attrs: { style: "justify-content: space-between; align-items: center" },
        children: [
          createEl("span", { className: "badge badge-vitrin", text: st.store_name || "Yerel Esnaf" }),
          st.years_of_craft
            ? createEl("span", { className: "badge badge-success", text: `${st.years_of_craft} Yıl` })
            : createEl("span", { className: "badge", text: "Zanaat" }),
        ],
      }),
      createEl("h3", { text: st.title, attrs: { style: "margin: 0; font-size: var(--text-lg)" } }),
      createEl("p", { className: "meta-text", text: st.story_text, attrs: { style: "margin: 0" } }),
    ];
    if (st.care_tip) {
      children.push(
        createEl("p", {
          text: `Bakım: ${st.care_tip}`,
          attrs: { style: "margin: 0; font-size: var(--text-xs); font-weight: 600; color: var(--color-secondary)" },
        })
      );
    }
    if (st.store_slug) {
      children.push(
        createEl("a", {
          className: "btn btn-outline btn-sm",
          text: "Dükkânı Ziyaret Et",
          attrs: { href: `./magaza.html?slug=${encodeURIComponent(st.store_slug)}` },
        })
      );
    }
    storiesGrid.appendChild(createEl("article", { className: "card stack", children }));
  });
}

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
    const [storesRes, productsRes, storiesRes] = await Promise.all([
      discoverStores({ limit: 6, page: 1 }),
      searchProducts({ limit: 8, page: 1, sort: "newest" }),
      listFeaturedStories({ limit: 3, page: 1 }).catch(() => ({ items: [] })),
      renderCollectionStrip(collectionsGrid),
    ]);

    renderFeaturedStories(storiesRes.items || []);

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

async function loadCityOptions() {
  if (!citySelect) return;
  try {
    const cities = await listCities();
    for (const item of cities || []) {
      citySelect.appendChild(
        createEl("option", {
          text: item.city,
          attrs: { value: item.city },
        })
      );
    }
  } catch {
    // sessizce geç
  }
}

searchForm?.addEventListener("submit", (e) => {
  e.preventDefault();
  const params = new URLSearchParams();
  const city = citySelect?.value?.trim() || "";
  const q = searchInput?.value?.trim() || "";
  if (city) params.set("city", city);
  if (q) params.set("q", q);
  const qs = params.toString() ? `?${params.toString()}` : "";
  window.location.href = `./kesif.html${qs}`;
});

initNavbar({ activePage: "home" }).then((user) => {
  currentUser = user;
  loadCityOptions();
  loadHomeData();
  initPwaInstall("pwa-install-btn");
});
