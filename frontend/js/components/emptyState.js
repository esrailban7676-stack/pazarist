/**
 * Pazarist Boş Durum (Empty State) Bileşeni (XSS-Güvenli)
 */
import { clearElement, createEl } from "../api/client.js";

/**
 * Yönlendirici boş durum kutusu oluşturur ve kapsayıcıya yerleştirir.
 * @param {HTMLElement | null} container
 * @param {{
 *   title: string,
 *   description: string,
 *   actionLabel?: string,
 *   actionHref?: string,
 *   onAction?: () => void,
 * }} opts
 */
export function renderEmptyState(
  container,
  { title, description, actionLabel, actionHref, onAction }
) {
  if (!container) return;
  clearElement(container);

  const children = [
    createEl("h3", { className: "empty-state-title", text: title }),
    createEl("p", { className: "empty-state-desc", text: description }),
  ];

  if (actionLabel && actionHref) {
    children.push(
      createEl("a", {
        className: "btn btn-outline",
        text: actionLabel,
        attrs: { href: actionHref },
      })
    );
  } else if (actionLabel && typeof onAction === "function") {
    const btn = createEl("button", {
      className: "btn btn-outline",
      text: actionLabel,
      attrs: { type: "button" },
    });
    btn.addEventListener("click", onAction);
    children.push(btn);
  }

  const box = createEl("div", {
    className: "empty-state",
    children,
  });
  container.appendChild(box);
}
