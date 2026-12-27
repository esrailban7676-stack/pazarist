/** Dükkân aç: esnafa özel tanıtım sayfası. */
import { logoutUser } from "../api/auth.js";
import { createEl } from "../api/client.js";
import { initNavbar } from "../components/navbar.js";
import { createShopFigure } from "../components/shopFigure.js";
import { showToast } from "../components/toast.js";

document
  .getElementById("open-figure")
  .appendChild(createShopFigure({ name: "Senin dükkânın", categorySlug: "butik-ve-aksesuar", decorative: true }));

initNavbar({ activePage: "open-store" }).then((user) => {
  const cta = document.querySelector("[data-open-cta]");
  if (user?.role === "esnaf") {
    cta.textContent = "Esnaf paneline git";
    cta.href = "./esnaf-panel.html";
  } else if (user) {
    // Müşteri ya da yönetici hesabıyla dükkân açılamaz: ayrı bir esnaf hesabı gerekir
    cta.textContent = "Çıkış yap ve esnaf hesabı aç";
    cta.before(createEl("p", { text: "Dükkân için ayrı bir esnaf hesabı gerekir, başka bir e-posta kullan." }));
    cta.addEventListener("click", async (e) => {
      e.preventDefault();
      try {
        await logoutUser();
        window.location.href = cta.href;
      } catch (err) {
        showToast(err.message || "Çıkış yapılamadı, tekrar dene.", { type: "danger" });
      }
    });
  }
});
