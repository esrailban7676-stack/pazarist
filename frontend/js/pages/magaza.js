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
import { listPublicStoreBundles } from "../api/promotions.js";
import { getStoreBySlug } from "../api/stores.js";
import { listPublicStoreStories } from "../api/stories.js";
import { renderEmptyState } from "../components/emptyState.js";
import { createFavoriteButton } from "../components/favoriteButton.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createProductCard } from "../components/productCard.js";
import { openReportModal } from "../components/reportModal.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const storeHeaderCard = document.getElementById("store-header-card");
const tabVitrin = document.getElementById("store-tab-vitrin");
const tabArkaRaf = document.getElementById("store-tab-arka-raf");
const tabBundles = document.getElementById("store-tab-bundles");
const tabReviews = document.getElementById("store-tab-reviews");
const tabStories = document.getElementById("store-tab-stories");

const productsSection = document.getElementById("store-products-section");
const productsGrid = document.getElementById("store-products-grid");
const productsPagination = document.getElementById("store-products-pagination");

const reviewsSection = document.getElementById("store-reviews-section");
const reviewsSummaryEl = document.getElementById("store-reviews-summary");
const reviewsListEl = document.getElementById("store-reviews-list");
const reviewsPagination = document.getElementById("store-reviews-pagination");

const storiesSection = document.getElementById("store-stories-section");
const storiesListEl = document.getElementById("store-stories-list");
const storiesPagination = document.getElementById("store-stories-pagination");
const bundlesSection = document.getElementById("store-bundles-section");
const bundlesListEl = document.getElementById("store-bundles-list");

const urlParams = new URLSearchParams(window.location.search);
const slug = urlParams.get("slug") || "";
const qrSrc = urlParams.get("src") || "";
const requestedTab = urlParams.get("tab") || "vitrin";
const initialTab =
  requestedTab === "arka_raf" ||
  requestedTab === "reviews" ||
  requestedTab === "stories" ||
  requestedTab === "bundles"
    ? requestedTab
    : "vitrin";
let currentUser = null;
let currentTab = initialTab;
let productPage = 1;
let reviewPage = 1;
let storyPage = 1;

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
      const reportReviewBtn = createEl("button", {
        className: "btn btn-outline btn-sm",
        text: "Bildir",
        attrs: { type: "button", "aria-label": "Yorumu bildir" },
      });
      reportReviewBtn.addEventListener("click", () => {
        openReportModal({
          targetType: "review",
          targetId: rev.id,
          targetLabel: `${rev.reviewer_name || "Müşteri"} yorumu`,
        });
      });

      reviewsListEl.appendChild(
        createEl("article", {
          className: "card stack",
          children: [
            createEl("div", {
              className: "section-header",
              children: [
                createEl("div", {
                  className: "cluster",
                  children: [
                    createEl("strong", { text: rev.reviewer_name || "Müşteri" }),
                    createEl("span", { className: "badge badge-warning", text: `★ ${rev.rating} / 5` }),
                    createEl("span", { className: "meta-text", text: formatDateTime(rev.created_at) }),
                  ],
                }),
                reportReviewBtn,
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

async function loadStories() {
  if (!slug || !storiesListEl) return;
  renderSkeletonCards(storiesListEl, 2);
  try {
    const res = await listPublicStoreStories(slug, { page: storyPage, limit: 10 });
    const items = res.items || [];
    clearElement(storiesListEl);
    if (items.length === 0) {
      clearElement(storiesPagination);
      renderEmptyState(storiesListEl, {
        title: "Henüz zanaat hikâyesi paylaşılmamış",
        description: "Esnaf dükkânın veya arka raftaki ürünlerin hikâyesini eklediğinde burada yer alır.",
      });
      return;
    }

    for (const story of items) {
      const cardChildren = [];
      if (story.image_url) {
        cardChildren.push(
          createEl("img", {
            attrs: {
              src: story.image_url,
              alt: `${story.title} zanaat görseli`,
              loading: "lazy",
              style: "width:100%; max-height:220px; object-fit:cover; border-radius:var(--radius-sm)",
            },
          })
        );
      }
      const metaBadges = [];
      if (story.years_of_craft !== null && story.years_of_craft !== undefined) {
        metaBadges.push(
          createEl("span", {
            className: "badge badge-success",
            text: `${story.years_of_craft} Yıllık Zanaat`,
          })
        );
      }
      if (story.product_name) {
        metaBadges.push(
          createEl("span", {
            className: "badge",
            text: `İlgili Ürün: ${story.product_name}`,
          })
        );
      }
      cardChildren.push(
        createEl("h3", {
          text: story.title,
          attrs: { style: "margin:0; font-size:var(--text-lg)" },
        })
      );
      if (metaBadges.length > 0) {
        cardChildren.push(createEl("div", { className: "cluster", children: metaBadges }));
      }
      cardChildren.push(
        createEl("p", {
          text: story.story_text,
          attrs: { style: "margin:0; line-height:1.6" },
        })
      );
      if (story.care_tip) {
        cardChildren.push(
          createEl("div", {
            className: "card",
            attrs: { style: "background:var(--color-surface-alt, #f8fafc); padding:0.75rem" },
            children: [
              createEl("strong", { text: "Ustanın Bakım Önerisi: ", attrs: { style: "font-size:0.9rem" } }),
              createEl("span", { text: story.care_tip, attrs: { style: "font-size:0.9rem" } }),
            ],
          })
        );
      }

      storiesListEl.appendChild(
        createEl("article", {
          className: "card card-lg stack",
          children: cardChildren,
        })
      );
    }

    renderPagination(storiesPagination, res.pagination, (nextPage) => {
      storyPage = nextPage;
      loadStories();
    });
  } catch (err) {
    clearElement(storiesListEl);
    showToast(err.message || "Zanaat hikâyeleri yüklenemedi.", { type: "danger" });
async function loadBundles() {
  if (!bundlesListEl) return;
  renderSkeletonCards(bundlesListEl, { count: 2, withMedia: false });
  try {
    const res = await listPublicStoreBundles(slug, { page: 1, limit: 12 });
    const items = res.items || [];
    clearElement(bundlesListEl);
    if (items.length === 0) {
      renderEmptyState(bundlesListEl, {
        title: "Aktif fırsat paketi bulunmuyor",
        description: "Bu mağaza henüz Arka Raf Fırsat Paketi yayınlamamış.",
      });
      return;
    }
    for (const bundle of items) {
      const itemList = createEl("ul", {
        className: "stack",
        attrs: { style: "margin:0;padding-left:1.25rem;gap:0.25rem" },
      });
      for (const bi of bundle.items || []) {
        itemList.appendChild(
          createEl("li", {
            text: `${bi.product_name} × ${bi.quantity} (${formatCurrency(bi.unit_price)})`,
          })
        );
      }
      bundlesListEl.appendChild(
        createEl("article", {
          className: "card bundle-card stack",
          children: [
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [
                createEl("h3", { text: bundle.title, attrs: { style: "margin:0;font-size:var(--text-lg)" } }),
                createEl("span", {
                  className: bundle.is_in_stock ? "badge badge-discount" : "badge badge-danger",
                  text: bundle.is_in_stock
                    ? `%${bundle.savings_percent} Avantaj`
                    : "Stok Yetersiz",
                }),
              ],
            }),
            bundle.description ? createEl("p", { className: "meta-text", text: bundle.description }) : null,
            itemList,
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [
                createEl("strong", {
                  text: `Paket Fiyatı: ${formatCurrency(bundle.bundle_price)}`,
                }),
                createEl("span", {
                  className: "meta-text",
                  text: `Tekil Toplam: ${formatCurrency(bundle.normal_total_price)} · Tasarruf: ${formatCurrency(bundle.savings_amount)}`,
                }),
              ],
            }),
          ],
        })
      );
    }
  } catch (err) {
    showToast(err.message || "Fırsat paketleri yüklenemedi.", { type: "danger" });
  }
}

function setTab(nextTab) {
  currentTab = nextTab;
  tabVitrin?.setAttribute("aria-selected", String(nextTab === "vitrin"));
  tabArkaRaf?.setAttribute("aria-selected", String(nextTab === "arka_raf"));
  tabBundles?.setAttribute("aria-selected", String(nextTab === "bundles"));
  tabReviews?.setAttribute("aria-selected", String(nextTab === "reviews"));
  tabStories?.setAttribute("aria-selected", String(nextTab === "stories"));

  productsSection.hidden =
    nextTab === "reviews" || nextTab === "bundles" || nextTab === "stories";
  reviewsSection.hidden = nextTab !== "reviews";
  if (bundlesSection) bundlesSection.hidden = nextTab !== "bundles";
  if (storiesSection) storiesSection.hidden = nextTab !== "stories";

  if (nextTab === "reviews") {
    loadReviews();
  } else if (nextTab === "stories") {
    storyPage = 1;
    loadStories();
  } else if (nextTab === "bundles") {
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
tabStories?.addEventListener("click", () => setTab("stories"));

initNavbar({ activePage: "store" }).then(async (user) => {
  currentUser = user;
  const ok = await loadStoreHeader();
  if (ok) {
    setTab(initialTab);
  }
});
