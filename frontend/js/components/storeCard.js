/**
 * Pazarist Modüler Yerel Esnaf Mağaza Kartı Bileşeni (XSS-Güvenli)
 */
import { createEl, getCurrentUser } from "../api/client.js";
import { addFavoriteStore, removeFavoriteStore } from "../api/engagement.js";
import { showToast } from "./toast.js";

/**
 * Mağaza nesnesinden erişilebilir mağaza kartı DOM öğesi üretir.
 * @param {Record<string, any>} store
 * @param {{ isFavorited?: boolean, onFavoriteChange?: (storeId: number, favorited: boolean) => void }} [options]
 */
export function createStoreCard(store, options = {}) {
  const isVerified =
    store.verification_status === "onaylandi" || Boolean(store.is_verified);

  const badges = createEl("div", { className: "cluster" });
  if (isVerified) {
    badges.appendChild(
      createEl("span", {
        className: "badge badge-success",
        text: "✓ Doğrulanmış Yerel Esnaf",
      })
    );
  }
  if (store.offers_pickup) {
    badges.appendChild(
      createEl("span", { className: "badge badge-info", text: "Gel-Al" })
    );
  }
  if (store.offers_local_delivery) {
    badges.appendChild(
      createEl("span", { className: "badge badge-info", text: "Yerel Teslimat" })
    );
  }

  const title = createEl("h3", {
    className: "store-card-title",
    children: [
      createEl("a", {
        text: store.name || "Yerel Esnaf",
        attrs: { href: `./magaza.html?slug=${encodeURIComponent(store.slug)}` },
      }),
    ],
  });

  const locationParts = [store.neighborhood, store.district, store.city].filter(Boolean);
  const locationText = locationParts.join(", ");

  const children = [badges, title];

  if (store.tagline) {
    children.push(createEl("p", { className: "meta-text", text: store.tagline }));
  }

  if (locationText) {
    children.push(
      createEl("p", { className: "meta-text", text: `Konum: ${locationText}` })
    );
  }

  const avgRating = Number(store.average_rating ?? 0);
  const reviewCount = Number(store.review_count ?? 0);
  if (reviewCount > 0) {
    children.push(
      createEl("p", {
        className: "meta-text",
        text: `Puan: ${avgRating.toFixed(1)} / 5 (${reviewCount} değerlendirme)`,
      })
    );
  }

  const storeId = Number(store.store_id ?? store.id);
  let isFavorited = Boolean(options.isFavorited ?? store.is_favorited);

  const favBtn = createEl("button", {
    className: "btn-favorite",
    text: isFavorited ? "♥ Favoride" : "♡ Favorile",
    attrs: {
      type: "button",
      "aria-pressed": isFavorited ? "true" : "false",
      "aria-label": `${store.name || "Mağaza"} favorilere ekle/çıkar`,
    },
  });

  favBtn.addEventListener("click", async () => {
    const user = getCurrentUser();
    if (!user) {
      showToast("Mağazaları favorilere eklemek için giriş yapmalısınız.", { type: "warning" });
      return;
    }
    favBtn.disabled = true;
    try {
      if (isFavorited) {
        const res = await removeFavoriteStore(storeId);
        isFavorited = false;
        showToast(res.message || "Mağaza favorilerinizden çıkarıldı.", { type: "info" });
      } else {
        const res = await addFavoriteStore(storeId);
        isFavorited = true;
        showToast(res.message || "Mağaza favorilerinize eklendi.", { type: "success" });
      }
      favBtn.setAttribute("aria-pressed", isFavorited ? "true" : "false");
      favBtn.textContent = isFavorited ? "♥ Favoride" : "♡ Favorile";
      if (typeof options.onFavoriteChange === "function") {
        options.onFavoriteChange(storeId, isFavorited);
      }
    } catch (err) {
      showToast(err.message || "Favori işlemi tamamlanamadı.", { type: "danger" });
    } finally {
      favBtn.disabled = false;
    }
  });

  const actions = createEl("div", {
    className: "card-actions",
    children: [
      createEl("a", {
        className: "btn btn-sm",
        text: "Vitrini İncele",
        attrs: { href: `./magaza.html?slug=${encodeURIComponent(store.slug)}` },
      }),
      favBtn,
    ],
  });

  children.push(actions);

  return createEl("article", {
    className: "store-card",
    children: [createEl("div", { className: "store-card-body", children })],
  });
}
