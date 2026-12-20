/**
 * Pazarist PWA Kurulum & Service Worker Kayıt Yardımcısı (XSS-Güvenli)
 */
import { createEl } from "../api/client.js";
import { openModal } from "../components/modal.js";
import { showToast } from "../components/toast.js";

let deferredPrompt = null;

export function initPwaInstall(buttonId = "pwa-install-btn") {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  }

  const installBtn = document.getElementById(buttonId);
  if (!installBtn) return;

  const isStandalone =
    window.matchMedia?.("(display-mode: standalone)").matches ||
    window.navigator.standalone === true;

  if (isStandalone) {
    installBtn.hidden = true;
    return;
  }

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredPrompt = e;
    installBtn.hidden = false;
  });

  window.addEventListener("appinstalled", () => {
    deferredPrompt = null;
    installBtn.hidden = true;
    showToast("Pazarist mobil uygulama olarak cihazınıza kuruldu!", { type: "success" });
  });

  installBtn.addEventListener("click", async () => {
    if (deferredPrompt) {
      deferredPrompt.prompt();
      const choice = await deferredPrompt.userChoice;
      deferredPrompt = null;
      if (choice?.outcome === "accepted") {
        showToast("Uygulama ana ekranınıza ekleniyor...", { type: "success" });
      }
      return;
    }

    const steps = createEl("ol", {
      className: "stack",
      attrs: { style: "padding-left: 1.25rem; margin: 0" },
      children: [
        createEl("li", {
          text: "Android (Chrome): Sağ üst menüden (⋮) 'Ana ekrana ekle' veya 'Uygulamayı yükle' seçeneğine dokunun.",
        }),
        createEl("li", {
          text: "iPhone / iPad (Safari): Alt çubuktaki Paylaş (↑) simgesine dokunun ve 'Ana Ekrana Ekle'yi seçin.",
        }),
        createEl("li", {
          text: "Masaüstü (Chrome / Edge): Adres çubuğunun sağındaki 'Yükle' simgesine tıklayın.",
        }),
      ],
    });

    openModal({
      title: "Pazarist'i Telefona Mobil Uygulama Olarak Kur",
      body: [
        createEl("p", {
          className: "meta-text",
          text: "Pazarist bir PWA (Aşamalı Web Uygulaması) olarak mağaza gerektirmeden telefonunuza kurulabilir ve çevrimdışı önbellekle hızlı açılır.",
        }),
        steps,
      ],
    });
  });
}
