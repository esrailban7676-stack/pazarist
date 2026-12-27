/** Dükkânı ya da ürünü takip etme düğmesi (kalp). */
import { setFavorite } from "../api/community.js";
import { addFavoriteProduct, removeFavoriteProduct } from "../api/engagement.js";
import { createEl } from "../api/client.js";
import { showToast } from "./toast.js";

const setProductFavorite = (id, on) => (on ? addFavoriteProduct(id) : removeFavoriteProduct(id));

/** @param {{ id: number, name: string }} item @param {{ kind?: "store" | "product", user?: object | null, isFavorite?: boolean, onChange?: (on: boolean) => void }} [opts] */
export function createFavoriteButton(item, { kind = "store", user, isFavorite = false, onChange } = {}) {
  const save = kind === "product" ? setProductFavorite : setFavorite;
  const noun = kind === "product" ? "ürününü" : "dükkânını";
  let active = isFavorite;
  const button = createEl("button", { className: "fav-btn", attrs: { type: "button" } });
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const heart = document.createElementNS("http://www.w3.org/2000/svg", "path");
  heart.setAttribute("d", "M12 20.5C5 15.5 2.8 12 2.8 8.6A4.9 4.9 0 0 1 12 6.4a4.9 4.9 0 0 1 9.2 2.2c0 3.4-2.2 6.9-9.2 11.9Z");
  heart.setAttribute("stroke-linejoin", "round");
  svg.appendChild(heart);
  button.appendChild(svg);

  const sync = () => {
    button.setAttribute("aria-pressed", String(active));
    button.setAttribute("aria-label", `${item.name} ${noun} ${active ? "takipten çıkar" : "takip et"}`);
  };
  sync();

  button.addEventListener("click", async () => {
    if (!user) {
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.href = `./giris.html?next=${next}`;
      return;
    }
    button.disabled = true;
    try {
      const res = await save(item.id, !active);
      active = !active;
      sync();
      showToast(res.message, { type: "success" });
      onChange?.(active);
    } catch (err) {
      showToast(err.message || "Favoriler güncellenemedi.", { type: "danger" });
    } finally {
      button.disabled = false;
    }
  });
  return button;
}

/** Kalp yalnızca müşteriye ve ziyaretçiye gösterilir. */
export function canFavorite(user) {
  return !user || user.role === "musteri";
}
