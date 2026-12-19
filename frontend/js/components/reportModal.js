/**
 * Pazarist İçerik Şikâyet ("Bildir") Modal Bileşeni (XSS-Güvenli)
 */
import { createEl } from "../api/client.js";
import { getSessionUser } from "../api/auth.js";
import { submitContentReport } from "../api/security.js";
import { openModal } from "./modal.js";
import { showToast } from "./toast.js";

const REASON_OPTIONS = Object.freeze([
  { value: "yaniltici_urun", label: "Yanıltıcı ürün bilgisi" },
  { value: "sahte_indirim", label: "Sahte indirim veya fiyat oyunu" },
  { value: "uygunsuz_yorum", label: "Uygunsuz / hakaret içeren yorum" },
  { value: "kural_disi_magaza", label: "Kural dışı mağaza davranışı" },
  { value: "diger", label: "Diğer" },
]);

/**
 * Ürün, yorum veya mağaza için "Bildir" modalını açar.
 * @param {{ targetType: "product" | "review" | "store", targetId: number, targetLabel?: string }} opts
 */
export function openReportModal({ targetType, targetId, targetLabel = "İçerik" }) {
  const user = getSessionUser();
  if (!user) {
    showToast("İçerik bildirmek için önce giriş yapmalısınız.", { type: "warning" });
    window.location.href = "./giris.html";
    return;
  }

  const reasonSelect = createEl("select", {
    className: "select",
    attrs: { id: "report-reason-select", required: true },
    children: REASON_OPTIONS.map((opt) =>
      createEl("option", { text: opt.label, attrs: { value: opt.value } })
    ),
  });

  if (targetType === "review") {
    reasonSelect.value = "uygunsuz_yorum";
  } else if (targetType === "store") {
    reasonSelect.value = "kural_disi_magaza";
  }

  const descInput = createEl("textarea", {
    className: "textarea",
    attrs: {
      id: "report-desc-input",
      minlength: 5,
      maxlength: 600,
      placeholder: "Şikâyet nedeninizi kısaca açıklayın (en az 5 karakter)...",
    },
  });

  const submitBtn = createEl("button", {
    className: "btn btn-danger",
    text: "Bildirimi Gönder",
    attrs: { type: "submit" },
  });

  const form = createEl("form", {
    className: "stack",
    children: [
      createEl("p", {
        className: "meta-text",
        text: `Bildirilen içerik: ${targetLabel}`,
      }),
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", {
            className: "form-label",
            text: "Bildirim Nedeni",
            attrs: { for: "report-reason-select" },
          }),
          reasonSelect,
        ],
      }),
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", {
            className: "form-label",
            text: "Açıklama (İsteğe Bağlı)",
            attrs: { for: "report-desc-input" },
          }),
          descInput,
        ],
      }),
      submitBtn,
    ],
  });

  const modal = openModal({
    title: "İçeriği Bildir",
    body: form,
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const description = descInput.value.trim();
    if (description && description.length < 5) {
      showToast("Açıklama alanı en az 5 karakter olmalıdır.", { type: "warning" });
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Gönderiliyor...";
    try {
      await submitContentReport({
        target_type: targetType,
        target_id: Number(targetId),
        reason_code: reasonSelect.value,
        description: description || undefined,
      });
      showToast("Bildiriminiz alındı. Moderasyon ekibimiz inceleyecektir.", { type: "success" });
      modal.close();
    } catch (err) {
      showToast(err.message || "Bildirim gönderilemedi.", { type: "danger" });
      submitBtn.disabled = false;
      submitBtn.textContent = "Bildirimi Gönder";
    }
  });
}
