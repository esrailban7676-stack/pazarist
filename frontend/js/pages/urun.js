/**
 * Pazarist Ürün Sayfası
 */
import { getPublicProduct, listPublicStoreProducts } from "../api/catalog.js";
import { clearElement, createEl, formatCurrency } from "../api/client.js";
import { askProductQuestion, listFavoriteProducts, listProductQuestions, requestStockAlert } from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { canFavorite, createFavoriteButton } from "../components/favoriteButton.js";
import { initNavbar } from "../components/navbar.js";
import { openPriceHistoryModal } from "../components/priceHistoryModal.js";
import { createProductCard, createProductMedia, productTag } from "../components/productCard.js";
import { openReportModal } from "../components/reportModal.js";
import { createShopFigure } from "../components/shopFigure.js";
import { showToast } from "../components/toast.js";
import { createAddToCart } from "../utils/cart.js";
import { themeForCategory } from "../utils/storeThemes.js";
import { button, formatDay, run } from "../utils/ui.js";

const view = document.getElementById("product-view");
const questionsSection = document.getElementById("product-questions");
const questionsList = document.getElementById("questions-list");
const questionForm = document.getElementById("question-form");
const questionInput = document.getElementById("question-input");
const moreSection = document.getElementById("more-products");
const moreGrid = document.getElementById("more-grid");

const productId = Number(new URLSearchParams(window.location.search).get("id"));
let currentUser = null;
let isFavoriteProduct = false;

/** Tükenen ürün için "gelince haber ver" isteği. */
function createStockAlertButton(product) {
  return button("Gelince haber ver", "", async (el) => {
    if (!currentUser) {
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.href = `./giris.html?next=${next}`;
      return;
    }
    if (await run(el, () => requestStockAlert(product.id), "Ürün rafa dönünce sana haber vereceğiz.")) {
      el.disabled = true;
      el.textContent = "Haber vereceğiz";
    }
  });
}
const addToCart = createAddToCart(() => currentUser);

function renderProduct(product) {
  document.title = `${product.name} | Pazarist`;
  const slug = product.category?.slug || "";
  const soft = themeForCategory(slug).soft;
  const inStock = Number(product.stock_quantity) > 0;
  const tag = productTag(product);

  const photo = createEl("div", {
    className: "product-photo",
    children: [createProductMedia(product, { eager: true })],
  });
  photo.style.setProperty("--shop-soft", soft);

  const buy = createEl("button", {
    className: "btn",
    text: inStock ? "Sepete ekle" : "Tükendi",
    attrs: { type: "button", disabled: !inStock },
  });
  buy.addEventListener("click", () => addToCart(product));

  const storeLink = createEl("a", {
    className: "product-store",
    attrs: { href: `./magaza.html?slug=${encodeURIComponent(product.store.slug)}` },
    children: [
      createShopFigure({ name: product.store.name, categorySlug: slug, decorative: true }),
      createEl("span", {
        children: [
          createEl("strong", { text: product.store.name }),
          createEl("span", { text: `${product.store.neighborhood}, ${product.store.district}` }),
        ],
      }),
    ],
  });
  storeLink.style.setProperty("--shop-soft", soft);

  view.replaceChildren(
    photo,
    createEl("div", {
      className: "product-info",
      children: [
        createEl("h1", { text: product.name }),
        createEl("span", { className: "price", text: formatCurrency(product.price) }),
        createEl("span", {
          className: `badge ${!inStock ? "badge-danger" : tag.startsWith("Son") ? "badge-warning" : "badge-success"}`,
          text: !inStock || tag.startsWith("Son") ? tag : "Stokta var",
        }),
        product.is_discounted ? createEl("p", { children: [createEl("strong", { text: product.discount_badge || "İndirimde" })] }) : null,
        product.price_updated_at ? createEl("p", { className: "meta-text", text: `Fiyat ${formatDay(product.price_updated_at)} tarihinde güncellendi.` }) : null,
        product.visibility_status === "arka_raf"
          ? createEl("p", { text: product.shelf_note || "Bu ürün dükkânın arka rafından geliyor." })
          : null,
        product.description
          ? createEl("p", { className: "pre-line", text: product.description })
          : null,
        createEl("div", {
          className: "cluster",
          children: [
            inStock ? buy : createStockAlertButton(product),
            createEl("a", {
              className: "btn btn-outline",
              text: "Önce süzgeçten geçir",
              attrs: { href: `./suzgec.html?product_id=${product.id}` },
            }),
            canFavorite(currentUser)
              ? createFavoriteButton(product, { kind: "product", user: currentUser, isFavorite: isFavoriteProduct })
              : null,
          ],
        }),
        createEl("div", {
          className: "cluster",
          children: [
            button("Fiyat geçmişi", "btn-ghost", () => openPriceHistoryModal(product)),
            product.is_suspendable ? createEl("a", { className: "btn btn-ghost", text: "Komşun için askıya bırak", attrs: { href: "./askida-mahalle.html" } }) : null,
            button("Bildir", "btn-ghost", () => openReportModal({ targetType: "product", targetId: product.id, targetLabel: product.name }), "Bu ürünü bildir"),
          ],
        }),
        storeLink,
      ],
    })
  );
}

async function loadQuestions() {
  try {
    const items = (await listProductQuestions(productId, { limit: 10 })).items || [];
    clearElement(questionsList);
    if (items.length === 0) {
      questionsList.appendChild(createEl("p", { className: "meta-text", text: "Henüz soru yok, ilk sen sor." }));
    }
    for (const q of items) {
      questionsList.appendChild(
        createEl("article", {
          className: "card",
          children: [
            createEl("strong", { text: q.question_text }),
            createEl("p", { text: q.answer_text || "", attrs: { style: "margin:0.25rem 0 0" } }),
          ],
        })
      );
    }
  } catch {
    questionsList.replaceChildren(
      createEl("p", { className: "meta-text", text: "Sorular şu anda yüklenemedi." })
    );
  }
  questionsSection.hidden = false;
}

async function loadMore(product) {
  try {
    const res = await listPublicStoreProducts(product.store.slug, { limit: 5 });
    const others = (res.items || []).filter((p) => p.id !== product.id).slice(0, 4);
    moreGrid.replaceChildren(
      ...others.map((p) => createProductCard(p, { onAddToCart: addToCart, showStore: false }))
    );
    moreSection.hidden = others.length === 0;
  } catch {
    moreSection.hidden = true;
  }
}

questionForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = questionInput.value.trim();
  if (!currentUser) {
    const next = encodeURIComponent(window.location.pathname + window.location.search);
    window.location.href = `./giris.html?next=${next}`;
    return;
  }
  if (text.length < 10) {
    showToast("Sorun en az 10 karakter olmalı.", { type: "warning" });
    return;
  }
  const button = questionForm.querySelector("button");
  button.disabled = true;
  try {
    const res = await askProductQuestion(productId, text);
    questionInput.value = "";
    showToast("Sorun esnafa iletildi.", { type: "success" });
  } catch (err) {
    showToast(err.message || "Soru gönderilemedi.", { type: "danger" });
  } finally {
    button.disabled = false;
  }
});

initNavbar({ activePage: "product" }).then(async (user) => {
  currentUser = user;
  questionForm.hidden = Boolean(user) && user.role !== "musteri";
  try {
    if (!productId) throw new Error("Bu adreste bir ürün yok.");
    const [product, favorites] = await Promise.all([
      getPublicProduct(productId),
      user?.role === "musteri" ? listFavoriteProducts({ limit: 50 }).catch(() => ({ items: [] })) : { items: [] },
    ]);
    isFavoriteProduct = favorites.items.some((f) => f.product_id === product.id);
    renderProduct(product);
    await Promise.all([loadQuestions(), loadMore(product)]);
  } catch (err) {
    renderEmptyState(view, {
      title: "Ürün bulunamadı",
      description: err.message || "Kaldırılmış ya da satıştan çekilmiş olabilir.",
      actionLabel: "Diğer ürünlere bak",
      actionHref: "./kesif.html",
    });
  }
});
