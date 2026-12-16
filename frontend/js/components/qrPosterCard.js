/**
 * Pazarist Esnaf Paneli — "Vitrin QR Afişini İndir / Yazdır" Modüler Bileşeni
 */
import { clearElement, createEl } from "../api/client.js";
import { fetchMyStoreQrPoster } from "../api/stores.js";
import { showToast } from "./toast.js";

/**
 * Esnaf panelinde QR kodlu vitrin & arka raf afişi indirme/yazdırma kartını oluşturur.
 * @param {HTMLElement} container
 * @param {{ slug?: string, qrVitrinScans?: number, qrArkaRafScans?: number }} [options]
 */
export function renderQrPosterCard(container, options = {}) {
  if (!container) return;
  clearElement(container);

  let currentTarget = "vitrin";
  let currentFormat = "png";
  let currentBlobUrl = null;

  const targetSelect = createEl("select", {
    className: "select",
    attrs: { id: "qr-target-select", "aria-label": "QR Afiş Hedefi" },
    children: [
      createEl("option", { text: "Ana Vitrin (/magaza/slug)", attrs: { value: "vitrin" } }),
      createEl("option", {
        text: "Arka Raftan Sergile (/magaza/slug?tab=arka_raf)",
        attrs: { value: "arka_raf" },
      }),
    ],
  });

  const formatSelect = createEl("select", {
    className: "select",
    attrs: { id: "qr-format-select", "aria-label": "Dosya Formatı" },
    children: [
      createEl("option", { text: "PNG Afiş (Yüksek Çözünürlük)", attrs: { value: "png" } }),
      createEl("option", { text: "SVG Afiş (Vektörel Baskı)", attrs: { value: "svg" } }),
    ],
  });

  const previewImg = createEl("img", {
    className: "qr-poster-preview-img",
    attrs: { alt: "Mağaza QR Afiş Önizlemesi", hidden: "true" },
  });
  const previewStatus = createEl("p", {
    className: "meta-text",
    text: "Önizleme oluşturuluyor...",
  });

  const downloadBtn = createEl("button", {
    className: "btn",
    text: "QR Afişini İndir",
    attrs: { type: "button" },
  });
  const printBtn = createEl("button", {
    className: "btn btn-secondary",
    text: "Afişi Yazdır",
    attrs: { type: "button" },
  });

  const scanStats = createEl("p", {
    className: "meta-text",
    text: `QR Tarama Özeti — Vitrin: ${Number(options.qrVitrinScans ?? 0)} · Arka Raf: ${Number(
      options.qrArkaRafScans ?? 0
    )}`,
  });

  let lastFilename = "pazarist-vitrin-afis.png";

  async function refreshPreview() {
    previewStatus.hidden = false;
    previewStatus.textContent = "QR afişi hazırlanıyor...";
    previewImg.hidden = true;
    try {
      const { blob, filename } = await fetchMyStoreQrPoster({
        target: currentTarget,
        format: currentFormat,
        mode: "poster",
      });
      lastFilename = filename;
      if (currentBlobUrl) {
        URL.revokeObjectURL(currentBlobUrl);
      }
      currentBlobUrl = URL.createObjectURL(blob);
      previewImg.src = currentBlobUrl;
      previewImg.hidden = false;
      previewStatus.hidden = true;
    } catch (err) {
      previewStatus.textContent = err?.message || "QR afişi önizlemesi yüklenemedi.";
    }
  }

  targetSelect.addEventListener("change", () => {
    currentTarget = targetSelect.value;
    refreshPreview();
  });

  formatSelect.addEventListener("change", () => {
    currentFormat = formatSelect.value;
    refreshPreview();
  });

  downloadBtn.addEventListener("click", async () => {
    try {
      if (!currentBlobUrl) {
        await refreshPreview();
      }
      if (!currentBlobUrl) return;
      const a = document.createElement("a");
      a.href = currentBlobUrl;
      a.download = lastFilename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      showToast("QR vitrin afişiniz indirildi.", { type: "success" });
    } catch {
      showToast("Afiş indirilemedi. Lütfen tekrar deneyin.", { type: "danger" });
    }
  });

  printBtn.addEventListener("click", () => {
    if (!currentBlobUrl) {
      showToast("Yazdırmak için önce afiş önizlemesinin yüklenmesini bekleyin.", {
        type: "warning",
      });
      return;
    }
    const win = window.open(currentBlobUrl, "_blank", "noopener");
    if (win) {
      win.addEventListener("load", () => {
        win.print();
      });
    } else {
      showToast("Tarayıcı yazdırma penceresi açılamadı; açılır pencere iznini kontrol edin.", {
        type: "warning",
      });
    }
  });

  const controls = createEl("div", {
    className: "grid-2",
    children: [
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", {
            className: "form-label",
            text: "QR Hedef Vitrin",
            attrs: { for: "qr-target-select" },
          }),
          targetSelect,
        ],
      }),
      createEl("div", {
        className: "form-group",
        children: [
          createEl("label", {
            className: "form-label",
            text: "Dosya Formatı",
            attrs: { for: "qr-format-select" },
          }),
          formatSelect,
        ],
      }),
    ],
  });

  const actions = createEl("div", {
    className: "cluster",
    children: [downloadBtn, printBtn],
  });

  const previewBox = createEl("div", {
    className: "qr-poster-preview",
    children: [previewStatus, previewImg],
  });

  container.appendChild(
    createEl("div", {
      className: "stack",
      children: [controls, actions, scanStats, previewBox],
    })
  );

  refreshPreview();
}
