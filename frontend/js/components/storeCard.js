/**
 * Pazarist Modüler Yerel Esnaf Mağaza Kartı Bileşeni (XSS-Güvenli)
 */
import { createEl } from "../api/client.js";
import { createFavoriteButton } from "./favoriteButton.js";

/**
 * Mağaza nesnesinden erişilebilir mağaza kartı DOM öğesi üretir.
 * @param {Record<string, any>} store
 */
export function createStoreCard(store) {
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

  const actions = createEl("div", {
    className: "card-actions",
    children: [
      createEl("a", {
        className: "btn btn-sm",
        text: "Vitrini İncele",
        attrs: { href: `./magaza.html?slug=${encodeURIComponent(store.slug)}` },
      }),
      ...(store.id
        ? [
            createFavoriteButton({
              type: "store",
              targetId: store.id,
              targetName: store.name,
              initialPressed: Boolean(store.is_favorite),
            }),
          ]
        : []),
    ],
  });

  children.push(actions);

  return createEl("article", {
    className: "store-card",
    children: [createEl("div", { className: "store-card-body", children })],
  });
}
