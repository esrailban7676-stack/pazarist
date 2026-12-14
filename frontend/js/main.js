/**
 * Pazarist Faz 1 Ön Yüz Giriş Modülü (JavaScript ES2023+)
 * Güvenlik: Kullanıcı/API verileri yalnızca textContent ile DOM'a yazılır (XSS koruması).
 */
import { HEALTH_ENDPOINT } from "./config.js";

const statusEl = document.getElementById("api-status");
const refreshBtn = document.getElementById("refresh-health-btn");

async function checkApiHealth() {
  if (!statusEl) return;

  statusEl.dataset.state = "loading";
  statusEl.textContent = "Sunucu ve veritabanı bağlantısı kontrol ediliyor...";

  try {
    const response = await fetch(HEALTH_ENDPOINT, {
      method: "GET",
      headers: { Accept: "application/json" },
    });
    const payload = await response.json();

    if (response.ok && payload.success) {
      statusEl.dataset.state = "ok";
      statusEl.textContent = `Çevrimiçi — ${payload.message}`;
    } else {
      statusEl.dataset.state = "error";
      statusEl.textContent =
        payload.message || "Sunucu şu anda yanıt veremiyor. Lütfen daha sonra tekrar deneyin.";
    }
  } catch {
    statusEl.dataset.state = "error";
    statusEl.textContent =
      "API sunucusuna ulaşılamadı. Backend servisinin çalıştığından emin olun (uvicorn app.main:app).";
  }
}

refreshBtn?.addEventListener("click", checkApiHealth);
checkApiHealth();
