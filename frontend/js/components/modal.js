/**
 * Pazarist Erişilebilir Modal Bileşeni (XSS-Güvenli)
 */
import { clearElement, createEl } from "../api/client.js";

let activeBackdrop = null;
let lastFocusedElement = null;

export function closeModal() {
  if (activeBackdrop && activeBackdrop.parentNode) {
    activeBackdrop.parentNode.removeChild(activeBackdrop);
  }
  activeBackdrop = null;
  if (lastFocusedElement && typeof lastFocusedElement.focus === "function") {
    lastFocusedElement.focus();
  }
  lastFocusedElement = null;
}

/**
 * Erişilebilir modal pencere açar.
 * @param {{
 *   title: string,
 *   body: Node | Array<Node>,
 *   onClose?: () => void,
 * }} opts
 */
export function openModal({ title, body, onClose }) {
  closeModal();
  lastFocusedElement = document.activeElement;

  const closeBtn = createEl("button", {
    className: "btn btn-outline btn-sm",
    text: "Kapat",
    attrs: {
      type: "button",
      "aria-label": "Pencereyi kapat",
    },
  });

  const bodyContainer = createEl("div", { className: "stack" });
  if (Array.isArray(body)) {
    for (const node of body) {
      if (node) bodyContainer.appendChild(node);
    }
  } else if (body) {
    bodyContainer.appendChild(body);
  }

  const dialog = createEl("div", {
    className: "modal-dialog",
    attrs: {
      role: "dialog",
      "aria-modal": "true",
      "aria-labelledby": "pazarist-modal-title",
    },
    children: [
      createEl("div", {
        className: "modal-header",
        children: [
          createEl("h2", {
            className: "modal-title",
            text: title,
            attrs: { id: "pazarist-modal-title" },
          }),
          closeBtn,
        ],
      }),
      bodyContainer,
    ],
  });

  const backdrop = createEl("div", {
    className: "modal-backdrop",
    children: [dialog],
  });

  const handleClose = () => {
    document.removeEventListener("keydown", onKeyDown);
    closeModal();
    if (typeof onClose === "function") onClose();
  };

  function getFocusableElements() {
    return Array.from(
      dialog.querySelectorAll(
        'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
      )
    ).filter((el) => el.offsetParent !== null);
  }

  function onKeyDown(e) {
    if (e.key === "Escape") {
      handleClose();
      return;
    }
    if (e.key === "Tab") {
      const focusable = getFocusableElements();
      if (focusable.length === 0) {
        e.preventDefault();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  }

  closeBtn.addEventListener("click", handleClose);
  backdrop.addEventListener("click", (e) => {
    if (e.target === backdrop) {
      handleClose();
    }
  });
  document.addEventListener("keydown", onKeyDown);

  activeBackdrop = backdrop;
  document.body.appendChild(backdrop);
  closeBtn.focus();

  return {
    close: handleClose,
    setBody(newNode) {
      clearElement(bodyContainer);
      if (newNode) bodyContainer.appendChild(newNode);
    },
  };
}
