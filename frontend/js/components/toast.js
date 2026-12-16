/**
 * Pazarist Toast Bildirim Bileşeni (XSS-Güvenli)
 */
import { createEl } from "../api/client.js";

let containerEl = null;

function ensureContainer() {
  if (containerEl && document.body.contains(containerEl)) {
    return containerEl;
  }
  containerEl = createEl("div", {
    className: "toast-container",
    attrs: {
      id: "pazarist-toast-container",
      role: "status",
      "aria-live": "polite",
      "aria-atomic": "false",
    },
  });
  document.body.appendChild(containerEl);
  return containerEl;
}

/**
 * Ekranda erişilebilir bir bildirim balonu gösterir.
 * @param {string} message
 * @param {{ type?: "success" | "warning" | "danger" | "info", durationMs?: number }} [options]
 */
export function showToast(message, { type = "info", durationMs = 4500 } = {}) {
  const container = ensureContainer();
  const safeType = ["success", "warning", "danger", "info"].includes(type) ? type : "info";

  const closeBtn = createEl("button", {
    className: "toast-close",
    text: "×",
    attrs: {
      type: "button",
      "aria-label": "Bildirimi kapat",
    },
  });

  const toast = createEl("div", {
    className: `toast toast-${safeType}`,
    attrs: { role: safeType === "danger" ? "alert" : "status" },
    children: [
      createEl("span", { text: message }),
      closeBtn,
    ],
  });

  const removeToast = () => {
    if (toast.parentNode) {
      toast.parentNode.removeChild(toast);
    }
  };

  closeBtn.addEventListener("click", removeToast);
  container.appendChild(toast);

  if (durationMs > 0) {
    window.setTimeout(removeToast, durationMs);
  }
}
