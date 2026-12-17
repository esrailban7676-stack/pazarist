/**
 * Pazarist Esnaf Dijital Vitrini Sayfa Denetleyicisi
 */
import { clearElement, createEl, formatCurrency, formatDateTime } from "../api/client.js";
import { listPublicStoreProducts } from "../api/catalog.js";
import {
  addCartItem,
  askProductQuestion,
  listProductQuestions,
  listStoreReviews,
} from "../api/engagement.js";
import { listStoreBundles } from "../api/promotions.js";
import { getStoreBySlug } from "../api/stores.js";
import { renderEmptyState } from "../components/emptyState.js";
import { createFavoriteButton } from "../components/favoriteButton.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createProductCard } from "../components/productCard.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const storeHeaderCard = document.getElementById("store-header-card");
const tabVitrin = document.getElementById("store-tab-vitrin");
const tabArkaRaf = document.getElementById("store-tab-arka-raf");
const tabBundles = document.getElementById("store-tab-bundles");
const tabReviews = document.getElementById("store-tab-reviews");

const productsSection = document.getElementById("store-products-section");
const productsGrid = document.getElementById("store-products-grid");
const productsPagination = document.getElementById("store-products-pagination");

const bundlesSection = document.getElementById("store-bundles-section");
const bundlesGrid = document.getElementById("store-bundles-grid");
const bundlesPagination = document.getElementById("store-bundles-pagination");

const reviewsSection = document.getElementById("store-reviews-section");
const reviewsSummaryEl = document.getElementById("store-reviews-summary");
const reviewsListEl = document.getElementById("store-reviews-list");
const reviewsPagination = document.getElementById("store-reviews-pagination");

const urlParams = new URLSearchParams(window.location.search);
const slug = urlParams.get("slug") || "";
const qrSrc = urlParams.get("src") || "";
const requestedTab = urlParams.get("tab") || "vitrin";
const initialTab =
  requestedTab === "arka_raf" || requestedTab === "reviews" ? requestedTab : "vitrin";
let currentUser = null;
let currentTab = initialTab;
let productPage = 1;
let bundlePage = 1;
let reviewPage = 1;

async function handleAddToCart(product) {
  if (!currentUser) {
    showToast("Sepete ürün eklemek için giriş yapmalısınız.", { type: "warning" });
    window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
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

async function handleAskQuestion(product) {
  const listContainer = createEl("div", {
    className: "stack",
    children: [createEl("p", { className: "meta-text", text: "Yanıtlanmış sorular yükleniyor..." })],
  });

  const formGroup = createEl("div", { className: "form-group" });
  const textarea = createEl("textarea", {
    className: "textarea",
    attrs: {
      id: "modal-question-input",
      minlength: 10,
      maxlength: 500,
      placeholder: "Esnafa bu ürün veya arka raf detayı hakkında sorunuzu yazın (en az 10 karakter)...",
    },
  });
  formGroup.appendChild(
    createEl("label", {
      className: "form-label",
      text: "Esnafa Yeni Soru Sor",
      attrs: { for: "modal-question-input" },
    })
  );
  formGroup.appendChild(textarea);

  const submitBtn = createEl("button", {
    className: "btn",
    text: "Soruyu Gönder",
    attrs: { type: "submit" },
  });

  const form = createEl("form", {
    className: "stack",
    children: [formGroup, submitBtn],
  });

  const modal = openModal({
    title: `${product.name} — Soru & Cevap`,
    body: [listContainer, createEl("hr", { className: "divider" }), form],
  });

  try {
    const res = await listProductQuestions(product.id, { page: 1, limit: 10 });
    clearElement(listContainer);
    const items = res.items || [];
    if (items.length === 0) {
      listContainer.appendChild(
        createEl("p", {
          className: "meta-text",
          text: "Bu ürün için henüz herkese açık yanıtlanmış soru bulunmuyor.",
        })
      );
    } else {
      for (const q of items) {
        listContainer.appendChild(
          createEl("div", {
            className: "card",
            children: [
              createEl("p", { text: `Soru: ${q.question_text}`, attrs: { style: "margin:0;font-weight:600" } }),
              createEl("p", {
                className: "meta-text",
                text: `Esnaf Yanıtı: ${q.answer_text || "-"}`,
                attrs: { style: "margin-top:0.25rem" },
              }),
            ],
          })
        );
      }
    }
  } catch {
    clearElement(listContainer);
    listContainer.appendChild(
      createEl("p", { className: "meta-text", text: "Sorular şu anda yüklenemedi." })
    );
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!currentUser) {
      showToast("Soru sormak için müşteri hesabınızla giriş yapmalısınız.", { type: "warning" });
      return;
    }
    const text = textarea.value.trim();
    if (text.length < 10) {
      showToast("Sorunuz en az 10 karakter olmalıdır.", { type: "warning" });
      return;
    }
    submitBtn.disabled = true;
    try {
      const res = await askProductQuestion(product.id, text);
      showToast(res.message || "Sorunuz esnafa iletildi.", { type: "success" });
      modal.close();
    } catch (err) {
      showToast(err.message || "Soru gönderilemedi.", { type: "danger" });
      submitBtn.disabled = false;
    }
  });
}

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
    const store = await getStoreBySlug(slug, { src: qrSrc });
    document.title = `${store.name} — Pazarist Dijital Vitrin`;
    clearElement(storeHeaderCard);

    const badges = createEl("div", { className: "cluster" });
    if (store.verification_status === "onaylandi" || store.is_verified) {
      badges.appendChild(
        createEl("span", { className: "badge badge-success", text: "✓ Doğrulanmış Yerel Esnaf" })
      );
    }
    if (store.offers_pickup) {
      badges.appendChild(createEl("span", { className: "badge badge-info", text: "Mağazadan Gel-Al" }));
    }
    if (store.offers_local_delivery) {
      badges.appendChild(createEl("span", { className: "badge badge-info", text: "Yerel Teslimat" }));
    }

    const title = createEl("h1", { className: "section-title", text: store.name });
    const children = [badges, title];

    if (store.tagline) {
      children.push(createEl("p", { className: "section-subtitle", text: store.tagline }));
    }
    if (store.description) {
      children.push(createEl("p", { text: store.description, attrs: { style: "margin:0" } }));
    }

    const metaGrid = createEl("div", { className: "cluster" });
    const loc = [store.address, store.neighborhood, store.district, store.city]
      .filter(Boolean)
      .join(", ");
    if (loc) {
      metaGrid.appendChild(createEl("span", { className: "badge", text: `Konum: ${loc}` }));
    }
    if (store.working_hours) {
      metaGrid.appendChild(
        createEl("span", { className: "badge", text: `Çalışma Saatleri: ${store.working_hours}` })
      );
    }
    if (store.review_count > 0) {
      metaGrid.appendChild(
        createEl("span", {
          className: "badge badge-warning",
          text: `★ ${Number(store.average_rating).toFixed(1)} (${store.review_count} yorum)`,
        })
      );
    }
    children.push(metaGrid);

    if (store.id) {
      children.push(
        createEl("div", {
          className: "cluster",
          children: [
            createFavoriteButton({
              type: "store",
              targetId: store.id,
              targetName: store.name,
            }),
          ],
        })
      );
    }

    for (const node of children) {
      storeHeaderCard.appendChild(node);
    }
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
      visibility: currentTab === "arka_raf" ? "arka_raf" : "vitrin",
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
            ? "Arka Rafta henüz ürün sergilenmiyor"
            : "Ana Vitrinde henüz ürün bulunmuyor",
        description: "Diğer sekmeyi kontrol edebilir veya yerel keşfe dönebilirsiniz.",
        actionLabel: "Diğer Mağazaları Keşfet",
        actionHref: "./kesif.html",
      });
      return;
    }

    for (const product of items) {
      productsGrid.appendChild(
        createProductCard(product, {
          onAddToCart: handleAddToCart,
          onAskQuestion: handleAskQuestion,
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

async function loadBundles() {
  if (!slug) return;
  renderSkeletonCards(bundlesGrid, 2);
  try {
    const res = await listStoreBundles(slug, { page: bundlePage, limit: 10 });
    clearElement(bundlesGrid);
    const items = res.items || [];
    if (items.length === 0) {
      clearElement(bundlesPagination);
      renderEmptyState(bundlesGrid, {
        title: "Aktif fırsat paketi bulunmuyor",
        description: "Esnafımız yakında arka raf ürünlerinden özel fırsat paketleri oluşturduğunda burada görünecektir.",
      });
      return;
    }

    for (const bundle of items) {
      const itemsUl = createEl("ul", {
        className: "stack",
        attrs: { style: "margin:0;padding-left:1.25rem;gap:0.25rem" },
        children: (bundle.items || []).map((bi) =>
          createEl("li", {
            text: `${bi.product_name} × ${bi.quantity} (${formatCurrency(bi.unit_price)})`,
          })
        ),
      });

      const addBundleBtn = createEl("button", {
        className: "btn btn-sm",
        text: bundle.is_in_stock ? "Paket Ürünlerini Sepete Ekle" : "Stok Yetersiz",
        attrs: { type: "button", disabled: !bundle.is_in_stock },
      });
      addBundleBtn.addEventListener("click", async () => {
        if (!currentUser) {
          showToast("Sepete eklemek için giriş yapmalısınız.", { type: "warning" });
          window.location.href = `./giris.html?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
          return;
        }
        if (currentUser.role !== "musteri") {
          showToast("Yalnızca müşteri hesapları sepete ürün ekleyebilir.", { type: "warning" });
          return;
        }
        addBundleBtn.disabled = true;
        try {
          for (const bi of bundle.items || []) {
            await addCartItem(bi.product_id, bi.quantity);
          }
          showToast(`'${bundle.title}' paketindeki ürünler sepetinize eklendi!`, { type: "success" });
        } catch (err) {
          showToast(err.message || "Paket sepete eklenemedi.", { type: "danger" });
        } finally {
          addBundleBtn.disabled = !bundle.is_in_stock;
        }
      });

      bundlesGrid.appendChild(
        createEl("article", {
          className: "bundle-card card stack",
          children: [
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [
                createEl("h3", { text: bundle.title, attrs: { style: "margin:0;font-size:var(--text-lg)" } }),
                createEl("span", {
                  className: "badge badge-success",
                  text: `%${bundle.savings_percentage} Tasarruf`,
                }),
              ],
            }),
            bundle.description
              ? createEl("p", { className: "meta-text", text: bundle.description, attrs: { style: "margin:0" } })
              : null,
            itemsUl,
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between;align-items:center" },
              children: [
                createEl("div", {
                  className: "cluster",
                  children: [
                    createEl("span", {
                      className: "meta-text",
                      text: formatCurrency(bundle.regular_total_price),
                      attrs: { style: "text-decoration:line-through" },
                    }),
                    createEl("strong", {
                      text: formatCurrency(bundle.bundle_price),
                      attrs: { style: "font-size:var(--text-xl);color:var(--color-primary)" },
                    }),
                  ],
                }),
                addBundleBtn,
              ],
            }),
          ],
        })
      );
    }

    renderPagination(bundlesPagination, res.pagination, (nextPage) => {
      bundlePage = nextPage;
      loadBundles();
    });
  } catch (err) {
    clearElement(bundlesGrid);
    showToast(err.message || "Fırsat paketleri yüklenemedi.", { type: "danger" });
  }
}

function setTab(nextTab) {
  currentTab = nextTab;
  tabVitrin?.setAttribute("aria-selected", String(nextTab === "vitrin"));
  tabArkaRaf?.setAttribute("aria-selected", String(nextTab === "arka_raf"));
  tabBundles?.setAttribute("aria-selected", String(nextTab === "bundles"));
  tabReviews?.setAttribute("aria-selected", String(nextTab === "reviews"));

  productsSection.hidden = nextTab !== "vitrin" && nextTab !== "arka_raf";
  bundlesSection.hidden = nextTab !== "bundles";
  reviewsSection.hidden = nextTab !== "reviews";

  if (nextTab === "reviews") {
    loadReviews();
  } else if (nextTab === "bundles") {
    bundlePage = 1;
    loadBundles();
  } else {
    productPage = 1;
    loadProducts();
  }
}

tabVitrin?.addEventListener("click", () => setTab("vitrin"));
tabArkaRaf?.addEventListener("click", () => setTab("arka_raf"));
tabBundles?.addEventListener("click", () => setTab("bundles"));
tabReviews?.addEventListener("click", () => setTab("reviews"));

initNavbar({ activePage: "store" }).then(async (user) => {
  currentUser = user;
  const ok = await loadStoreHeader();
  if (ok) {
    setTab(initialTab);
  }
});
