/**
 * Pazarist Erişilebilir Favori Kalp Butonu Bileşeni (`aria-pressed`, 44x44px, 150-250ms)
 */
import { createEl, getSessionUser } from "../api/client.js";
import {
  addFavoriteProduct,
  addFavoriteStore,
  removeFavoriteProduct,
  removeFavoriteStore,
} from "../api/engagement.js";
import { showToast } from "./toast.js";

/**
 * Mağaza veya ürün için erişilebilir favori toggle butonu üretir.
 * @param {{
 *   type: "store" | "product",
 *   targetId: number,
 *   targetName?: string,
 *   initialPressed?: boolean,
 *   onChange?: (isFavorite: boolean) => void,
 * }} opts
 */
export function createFavoriteButton({
  type,
  targetId,
  targetName = "",
  initialPressed = false,
  onChange = null,
}) {
  let pressed = Boolean(initialPressed);
  let busy = false;

  const label =
    type === "store"
      ? `${targetName || "Mağazayı"} favorilere ekle/çıkar`
      : `${targetName || "Ürünü"} favorilere ekle/çıkar`;

  const btn = createEl("button", {
    className: "fav-btn",
    attrs: {
      type: "button",
      "aria-pressed": pressed ? "true" : "false",
      "aria-label": label,
      title: pressed ? "Favorilerden çıkar" : "Favorilere ekle",
    },
    children: [
      createEl("span", {
        className: "fav-btn-icon",
        text: pressed ? "♥" : "♡",
        attrs: { "aria-hidden": "true" },
      }),
      createEl("span", {
        className: "fav-btn-text",
        text: pressed ? "Favoride" : "Favorile",
      }),
    ],
  });

  btn.addEventListener("click", async () => {
    if (busy) return;
    const user = getSessionUser();
    if (!user) {
      showToast("Favorilerinize eklemek için önce giriş yapmalısınız.", { type: "warning" });
      window.location.href = `./giris.html?next=${encodeURIComponent(
        window.location.pathname + window.location.search
      )}`;
      return;
    }

    busy = true;
    btn.disabled = true;
    const nextState = !pressed;

    try {
      if (type === "store") {
        if (nextState) {
          await addFavoriteStore(targetId);
        } else {
          await removeFavoriteStore(targetId);
        }
      } else {
        if (nextState) {
          await addFavoriteProduct(targetId);
        } else {
          await removeFavoriteProduct(targetId);
        }
      }

      pressed = nextState;
      btn.setAttribute("aria-pressed", pressed ? "true" : "false");
      btn.setAttribute("title", pressed ? "Favorilerden çıkar" : "Favorilere ekle");
      const iconEl = btn.querySelector(".fav-btn-icon");
      const textEl = btn.querySelector(".fav-btn-text");
      if (iconEl) iconEl.textContent = pressed ? "♥" : "♡";
      if (textEl) textEl.textContent = pressed ? "Favoride" : "Favorile";

      showToast(
        pressed
          ? `${targetName || (type === "store" ? "Mağaza" : "Ürün")} favorilerinize eklendi.`
          : `${targetName || (type === "store" ? "Mağaza" : "Ürün")} favorilerinizden çıkarıldı.`,
        { type: pressed ? "success" : "info" }
      );
      if (typeof onChange === "function") {
        onChange(pressed);
      }
    } catch (err) {
      showToast(err?.message || "Favori işlemi tamamlanamadı.", { type: "danger" });
    } finally {
      busy = false;
      btn.disabled = false;
    }
  });

  return btn;
}
