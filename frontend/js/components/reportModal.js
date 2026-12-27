/** Pazarist Bildir penceresi: ürün, yorum ya da dükkân şikâyeti. */
import { getSessionUser } from "../api/auth.js";
import { submitContentReport } from "../api/security.js";
import { field, meta, select, simpleForm, textarea } from "../utils/ui.js";
import { openModal } from "./modal.js";
import { showToast } from "./toast.js";

const REASONS = [
  ["yaniltici_urun", "Ürün bilgisi yanıltıcı"],
  ["sahte_indirim", "İndirim gerçek değil"],
  ["uygunsuz_yorum", "Yorum uygunsuz"],
  ["kural_disi_magaza", "Dükkân kurallara uymuyor"],
  ["diger", "Başka bir sorun"],
];
const FIRST = { product: "yaniltici_urun", review: "uygunsuz_yorum", store: "kural_disi_magaza" };

/** @param {{ targetType: "product" | "review" | "store", targetId: number, targetLabel: string }} opts */
export function openReportModal({ targetType, targetId, targetLabel }) {
  if (!getSessionUser()) {
    const next = encodeURIComponent(window.location.pathname + window.location.search);
    window.location.href = `./giris.html?next=${next}`;
    return;
  }
  const reason = select(REASONS, FIRST[targetType]);
  const about = textarea({ maxlength: 600 });
  const form = simpleForm({
    fields: [meta(targetLabel), field("rp-reason", "Sorun ne?", reason), field("rp-about", "Anlatmak istersen", about)],
    submitText: "Bildir",
    validate: () => (about.value.trim() && about.value.trim().length < 5 ? "Açıklama en az 5 karakter olmalı." : ""),
    onSubmit: async () => {
      await submitContentReport({ target_type: targetType, target_id: targetId, reason_code: reason.value, description: about.value.trim() || null });
      modal.close();
      showToast("Bildirimin yönetime ulaştı.", { type: "success" });
    },
  });
  const modal = openModal({ title: "Bildir", body: form });
}
