/**
 * Pazarist Hesap ve Gizlilik (KVKK) Sayfa Denetleyicisi
 */
import { clearSessionState } from "../api/auth.js";
import { clearElement, createEl, formatDateTime, requireRoleGuard } from "../api/client.js";
import { deleteMyAccount, exportMyPrivacyData } from "../api/security.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { showToast } from "../components/toast.js";

const profileSummaryEl = document.getElementById("privacy-profile-summary");
const exportBtn = document.getElementById("export-data-btn");
const exportPreviewBox = document.getElementById("export-preview-box");
const deleteForm = document.getElementById("delete-account-form");
const passwordInput = document.getElementById("delete-current-password");
const deleteBtn = document.getElementById("delete-account-btn");

function renderProfile(user) {
  if (!profileSummaryEl) return;
  clearElement(profileSummaryEl);
  profileSummaryEl.appendChild(
    createEl("div", {
      className: "cluster",
      children: [
        createEl("span", { className: "badge", text: `Rol: ${user.role}` }),
        createEl("span", { className: "meta-text", text: `E-posta: ${user.email}` }),
        createEl("span", { className: "meta-text", text: `Ad Soyad: ${user.full_name}` }),
      ],
    })
  );
  if (user.created_at) {
    profileSummaryEl.appendChild(
      createEl("p", {
        className: "meta-text",
        text: `Kayıt Tarihi: ${formatDateTime(user.created_at)}`,
        attrs: { style: "margin:0" },
      })
    );
  }
}

function triggerJsonDownload(dataObj) {
  const jsonText = JSON.stringify(dataObj, null, 2);
  const blob = new Blob([jsonText], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `pazarist-kvkk-verilerim-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

exportBtn?.addEventListener("click", async () => {
  exportBtn.disabled = true;
  exportBtn.textContent = "Hazırlanıyor...";
  try {
    const res = await exportMyPrivacyData();
    const payload = res.data;
    triggerJsonDownload(payload);

    if (exportPreviewBox) {
      clearElement(exportPreviewBox);
      exportPreviewBox.hidden = false;
      exportPreviewBox.appendChild(
        createEl("p", {
          className: "meta-text",
          text: `Son dışa aktarma: ${formatDateTime(payload.exported_at)} — Sipariş: ${payload.orders.length}, Akıllı Süzgeç: ${payload.smart_filters.length}, Bekleme Listesi: ${payload.waitlist_items.length}, Soru: ${payload.questions.length}, Yorum: ${payload.reviews.length}`,
          attrs: { style: "margin:0" },
        })
      );
    }
    showToast("Kişisel verileriniz JSON dosyası olarak indirildi.", { type: "success" });
  } catch (err) {
    showToast(err.message || "Veri dışa aktarma başarısız oldu.", { type: "danger" });
  } finally {
    exportBtn.disabled = false;
    exportBtn.textContent = "Verilerimi JSON Olarak İndir";
  }
});

deleteForm?.addEventListener("submit", (e) => {
  e.preventDefault();
  const currentPassword = passwordInput?.value || "";
  if (!currentPassword) {
    showToast("Lütfen mevcut parolanızı girin.", { type: "warning" });
    return;
  }

  const confirmBtn = createEl("button", {
    className: "btn btn-danger",
    text: "Evet, Hesabımı Anonimleştir",
    attrs: { type: "button" },
  });
  const cancelBtn = createEl("button", {
    className: "btn btn-outline",
    text: "Vazgeç",
    attrs: { type: "button" },
  });

  const modalBody = createEl("div", {
    className: "stack",
    children: [
      createEl("p", {
        text: "Hesabınızı sildiğinizde tüm kişisel bilgileriniz anonimleştirilecek ve mevcut oturumlarınız kapatılacaktır. Devam etmek istiyor musunuz?",
      }),
      createEl("div", {
        className: "cluster",
        children: [confirmBtn, cancelBtn],
      }),
    ],
  });

  const modal = openModal({
    title: "Hesap Silme Onayı",
    body: modalBody,
  });

  cancelBtn.addEventListener("click", () => modal.close());
  confirmBtn.addEventListener("click", async () => {
    confirmBtn.disabled = true;
    confirmBtn.textContent = "İşleniyor...";
    if (deleteBtn) deleteBtn.disabled = true;
    try {
      await deleteMyAccount({ current_password: currentPassword });
      clearSessionState();
      modal.close();
      showToast("Hesabınız KVKK kapsamında güvenli biçimde anonimleştirildi.", { type: "info" });
      window.location.href = "./index.html";
    } catch (err) {
      showToast(err.message || "Hesap silme işlemi tamamlanamadı.", { type: "danger" });
      confirmBtn.disabled = false;
      confirmBtn.textContent = "Evet, Hesabımı Anonimleştir";
      if (deleteBtn) deleteBtn.disabled = false;
    }
  });
});

async function bootstrap() {
  const user = await requireRoleGuard(["musteri", "esnaf", "admin"]);
  if (!user) return;
  await initNavbar({ activePage: "privacy" });
  renderProfile(user);
}

bootstrap();
