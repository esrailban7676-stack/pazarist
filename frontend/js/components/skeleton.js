/**
 * Pazarist Yükleniyor (Skeleton) Bileşeni
 */
import { clearElement, createEl } from "../api/client.js";

/**
 * Belirtilen sayıda iskelet kartı kapsayıcıya yerleştirir.
 * @param {HTMLElement | null} container
 * @param {{ count?: number, withMedia?: boolean }} [options]
 */
export function renderSkeletonCards(container, { count = 6, withMedia = true } = {}) {
  if (!container) return;
  clearElement(container);

  const total = Math.max(1, Math.min(24, Number(count) || 6));
  for (let i = 0; i < total; i += 1) {
    const children = [];
    if (withMedia) {
      children.push(createEl("div", { className: "skeleton skeleton-media" }));
    }
    children.push(
      createEl("div", { className: "skeleton skeleton-line" }),
      createEl("div", { className: "skeleton skeleton-line short" })
    );
    const card = createEl("div", {
      className: "skeleton-card",
      attrs: { "aria-hidden": "true" },
      children,
    });
    container.appendChild(card);
  }
}
