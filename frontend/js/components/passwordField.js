/**
 * Pazarist Parola Alanı: göster/gizle düğmesi ve canlı kural listesi.
 */
import { createEl } from "../api/client.js";

const RULES = {
  length: (v) => v.length >= 8,
  letter: (v) => /\p{L}/u.test(v),
  digit: (v) => /\d/.test(v),
};

export const isStrongPassword = (value) => Object.values(RULES).every((ok) => ok(value));

/** Sayfadaki `data-password` alanlarına düğme, `data-rules-for` listelerine canlı kontrol ekler. */
export function enhancePasswordFields(root = document) {
  for (const input of root.querySelectorAll("input[data-password]")) {
    const label = root.querySelector(`label[for="${input.id}"]`)?.textContent || "Parola";
    const toggle = createEl("button", {
      className: "pw-toggle",
      text: "Göster",
      attrs: { type: "button", "aria-pressed": "false", "aria-label": `${label}: göster` },
    });
    const wrap = createEl("div", { className: "pw-field" });
    input.replaceWith(wrap);
    wrap.append(input, toggle);
    toggle.addEventListener("click", () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      toggle.textContent = show ? "Gizle" : "Göster";
      toggle.setAttribute("aria-pressed", String(show));
    });
  }
  for (const list of root.querySelectorAll("[data-rules-for]")) {
    const input = document.getElementById(list.dataset.rulesFor);
    input.addEventListener("input", () => {
      for (const item of list.children) {
        item.classList.toggle("is-ok", RULES[item.dataset.rule](input.value));
      }
    });
  }
}
