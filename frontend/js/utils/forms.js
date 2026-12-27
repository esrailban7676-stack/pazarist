/** Pazarist form yardımcıları: hata gösterme ve gönderirken düğmeyi kilitleme. */

export const isEmail = (value) => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value);

/** Hata metnini gösterir, sorunlu alanı işaretleyip odağı oraya taşır. */
export function showError(box, message = "", field = null) {
  box.textContent = message;
  box.hidden = !message;
  box.closest("form, .auth-form")
    ?.querySelectorAll("[aria-invalid]")
    .forEach((el) => el.removeAttribute("aria-invalid"));
  if (!message) return;
  if (field) {
    field.setAttribute("aria-invalid", "true");
    field.focus();
  }
}

/** Sunucu hatasındaki alan bazlı açıklamayı tercih eder. */
export const errorText = (err) => err.details?.[0]?.message || err.message || "İşlem tamamlanamadı, tekrar dene.";

/** İstek sürerken düğmeyi kilitler; hata olursa eski hâline döndürüp hatayı iletir. */
export async function withBusy(button, busyText, task) {
  const label = button.textContent;
  button.disabled = true;
  button.textContent = busyText;
  try {
    return await task();
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}
