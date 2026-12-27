/** Dükkân aç: esnafa özel tanıtım sayfası. */
import { initNavbar } from "../components/navbar.js";
import { createShopFigure } from "../components/shopFigure.js";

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
    cta.replaceWith(
      Object.assign(document.createElement("p"), {
        textContent: "Dükkân için ayrı bir esnaf hesabı gerekir. Çıkış yapıp yeni hesap açabilirsin.",
      })
    );
  }
});
