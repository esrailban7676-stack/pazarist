/**
 * Pazarist PWA Kurulum ve Service Worker Yöneticisi (XSS-Güvenli)
 */
import { createEl } from "../api/client.js";

const DISMISS_KEY = "pazarist_pwa_banner_dismissed_v1";
let deferredPrompt = null;
let initialized = false;

/**
 * Service Worker kaydını başlatır ve kapatılabilir "Ekle" banner'ını yönetir.
 */
export function initPwa() {
  if (initialized) return;
  initialized = true;

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch(() => {
      // Yerel dosya veya desteklenmeyen ortamda sessizce geç
    });
  }

  const isStandalone =
    window.matchMedia?.("(display-mode: standalone)")?.matches ||
    window.navigator.standalone === true;
  if (isStandalone) return;

  try {
    if (localStorage.getItem(DISMISS_KEY) === "1") return;
  } catch {
    // Depolama erişimi yoksa banner göstermeyi engelleme
  }

  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    deferredPrompt = event;
    // Bilgisayarda kutu dükkânların üstünü kapatıyordu; orada tarayıcının kendi düğmesi var
    if (window.matchMedia("(max-width: 1023px)").matches) renderInstallBanner();
  });

  window.addEventListener("appinstalled", () => {
    deferredPrompt = null;
    removeInstallBanner();
  });
}

function removeInstallBanner() {
  const existing = document.getElementById("pwa-install-banner");
  if (existing && existing.parentNode) {
    existing.parentNode.removeChild(existing);
  }
}

function renderInstallBanner() {
  if (document.getElementById("pwa-install-banner")) return;

  const installBtn = createEl("button", {
    className: "btn btn-sm",
    text: "Ekle",
    attrs: {
      type: "button",
      "aria-label": "Pazarist uygulamasını ana ekrana ekle",
    },
  });

  const dismissBtn = createEl("button", {
    className: "btn btn-outline btn-sm",
    text: "Şimdi değil",
    attrs: {
      type: "button",
      "aria-label": "Ana ekrana ekle bildirimini kapat",
    },
  });

  installBtn.addEventListener("click", async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    try {
      await deferredPrompt.userChoice;
    } finally {
      deferredPrompt = null;
      removeInstallBanner();
    }
  });

  dismissBtn.addEventListener("click", () => {
    try {
      localStorage.setItem(DISMISS_KEY, "1");
    } catch {
      // Yoksay
    }
    removeInstallBanner();
  });

  const banner = createEl("aside", {
    className: "pwa-install-banner",
    attrs: {
      id: "pwa-install-banner",
      role: "region",
      "aria-label": "Uygulamayı ana ekrana ekle",
    },
    children: [
      createEl("div", {
        className: "pwa-install-text",
        children: [
          createEl("strong", { text: "Pazarist'i ana ekranına ekle" }),
          createEl("span", {
            className: "meta-text",
            text: "Mahallene tek dokunuşla ulaş.",
          }),
        ],
      }),
      createEl("div", {
        className: "cluster",
        children: [installBtn, dismissBtn],
      }),
    ],
  });

  document.body.appendChild(banner);
}
