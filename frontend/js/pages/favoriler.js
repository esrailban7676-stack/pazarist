/** Pazarist Favori Dükkânlarım */
import { createEl, formatCurrency, requireRoleGuard } from "../api/client.js";
import { listFavorites } from "../api/community.js";
import { listFavoriteProducts, removeFavoriteProduct } from "../api/engagement.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { createShopCard } from "../components/shopCard.js";
import { badge, button, meta, pagedList, run } from "../utils/ui.js";

const grid = document.getElementById("favorites-grid");
const pagination = document.getElementById("favorites-pagination");
let currentUser = null;
let page = 1;

async function load() {
  try {
    const res = await listFavorites({ page, limit: 12 });
    if (res.items.length === 0 && page > 1) {
      page -= 1;
      load();
      return;
    }
    if (res.items.length === 0) {
      pagination.replaceChildren();
      renderEmptyState(grid, {
        title: "Henüz favorin yok",
        description: "Beğendiğin dükkânın kalbine dokun, burada toplansın.",
        actionLabel: "Sokağı gez",
        actionHref: "./sokak.html",
      });
      return;
    }
    grid.replaceChildren(
      ...res.items.map((store) =>
        createShopCard(store, { user: currentUser, isFavorite: true, onFavoriteChange: load })
      )
    );
    renderPagination(pagination, res.pagination, (next) => {
      page = next;
      load();
    });
  } catch (err) {
    renderEmptyState(grid, {
      title: "Favorilerin yüklenemedi",
      description: err.message || "Lütfen tekrar dene.",
      actionLabel: "Tekrar dene",
      onAction: load,
    });
  }
}

const products = pagedList(
  (next) => listFavoriteProducts({ page: next, limit: 10 }),
  (item, reload) =>
    createEl("article", {
      className: "row-card",
      children: [
        createEl("div", {
          children: [createEl("a", { text: item.product_name, attrs: { href: `./urun.html?id=${encodeURIComponent(item.product_id)}` } }), meta(item.store_name)],
        }),
        createEl("strong", { text: formatCurrency(item.price) }),
        badge(item.stock_quantity > 0 ? "Stokta" : "Tükendi", item.stock_quantity > 0 ? "success" : "danger"),
        button("Çıkar", "btn-ghost", async (el) => (await run(el, () => removeFavoriteProduct(item.product_id), "Favorilerinden çıktı.")) && reload(), `${item.product_name}: favorilerden çıkar`),
      ],
    }),
  { title: "Favori ürünün yok", description: "Ürün sayfasındaki kalbe dokun, fiyatı düşünce haber verelim." }
);
document.getElementById("favorite-products").append(...products.nodes);

requireRoleGuard(["musteri"]).then(async (user) => {
  if (!user) return;
  currentUser = user;
  await initNavbar({ activePage: "favorites" });
  load();
  products.load();
});
