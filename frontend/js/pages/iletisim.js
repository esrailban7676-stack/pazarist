/**
 * Pazarist İletişim Formu
 */
import { apiPost } from "../api/client.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { CONTACT_ENDPOINTS } from "../config.js";
import { errorText, isEmail, showError, withBusy } from "../utils/forms.js";

const byId = (id) => document.getElementById(id);
const form = byId("contact-form");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = byId("ct-name");
  const email = byId("ct-email");
  const message = byId("ct-message");
  const box = byId("contact-error");
  if (name.value.trim().length < 2) return showError(box, "Adını yaz.", name);
  if (!isEmail(email.value.trim())) return showError(box, "E-posta adresini kontrol et.", email);
  if (message.value.trim().length < 10) return showError(box, "Mesajını biraz daha açık yaz (en az 10 karakter).", message);
  showError(box);
  try {
    await withBusy(e.submitter, "Gönderiliyor…", () =>
      apiPost(CONTACT_ENDPOINTS.create, {
        full_name: name.value.trim(),
        email: email.value.trim(),
        message: message.value.trim(),
      })
    );
    form.hidden = true;
    byId("contact-done").hidden = false;
    renderEmptyState(byId("contact-done"), {
      title: "Mesajın bize ulaştı",
      description: "Teşekkürler. Okuyup yazdığın e-posta adresinden döneceğiz.",
      actionLabel: "Ana sayfaya dön",
      actionHref: "./index.html",
    });
  } catch (err) {
    showError(box, errorText(err));
  }
});

initNavbar({ activePage: "contact" }).then((user) => {
  if (!user) return;
  byId("ct-name").value = user.full_name;
  byId("ct-email").value = user.email;
});
