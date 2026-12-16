/**
 * Pazarist Sayfalama (Pagination) Bileşeni (XSS-Güvenli)
 */
import { clearElement, createEl } from "../api/client.js";

/**
 * API'den dönen pagination meta verisiyle sayfalama denetimleri çizer.
 * @param {HTMLElement | null} container
 * @param {{ page: number, total_pages: number, total_items?: number, has_prev?: boolean, has_next?: boolean } | null} meta
 * @param {(nextPage: number) => void} onPageChange
 */
export function renderPagination(container, meta, onPageChange) {
  if (!container) return;
  clearElement(container);

  if (!meta || (meta.total_pages ?? 1) <= 1) {
    return;
  }

  const currentPage = Number(meta.page) || 1;
  const totalPages = Number(meta.total_pages) || 1;
  const hasPrev = Boolean(meta.has_prev ?? currentPage > 1);
  const hasNext = Boolean(meta.has_next ?? currentPage < totalPages);

  const prevBtn = createEl("button", {
    className: "btn btn-outline btn-sm",
    text: "← Önceki",
    attrs: {
      type: "button",
      disabled: !hasPrev,
      "aria-label": "Önceki sayfa",
    },
  });
  prevBtn.addEventListener("click", () => {
    if (hasPrev) onPageChange(currentPage - 1);
  });

  const infoText =
    meta.total_items !== undefined
      ? `Sayfa ${currentPage} / ${totalPages} (Toplam ${meta.total_items} kayıt)`
      : `Sayfa ${currentPage} / ${totalPages}`;

  const infoEl = createEl("span", {
    className: "page-info",
    text: infoText,
  });

  const nextBtn = createEl("button", {
    className: "btn btn-outline btn-sm",
    text: "Sonraki →",
    attrs: {
      type: "button",
      disabled: !hasNext,
      "aria-label": "Sonraki sayfa",
    },
  });
  nextBtn.addEventListener("click", () => {
    if (hasNext) onPageChange(currentPage + 1);
  });

  const nav = createEl("nav", {
    className: "pagination",
    attrs: { "aria-label": "Sayfalama" },
    children: [prevBtn, infoEl, nextBtn],
  });

  container.appendChild(nav);
}
