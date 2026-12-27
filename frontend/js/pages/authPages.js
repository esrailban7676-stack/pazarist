/**
 * Pazarist Giriş, Kayıt ve Parola Yenileme Sayfaları
 */
import { loginUser, registerUser, requestPasswordReset, resetPassword } from "../api/auth.js";
import { initNavbar } from "../components/navbar.js";
import { enhancePasswordFields, isStrongPassword } from "../components/passwordField.js";
import { createShopFigure } from "../components/shopFigure.js";
import { errorText, isEmail, showError, withBusy } from "../utils/forms.js";

const byId = (id) => document.getElementById(id);
const params = new URLSearchParams(window.location.search);
const errorBox = byId("auth-error");
const noteBox = byId("auth-note");

const loginForm = byId("login-form");
const registerForm = byId("register-form");
const forgotForm = byId("forgot-form");
const resetForm = byId("reset-form");

/** Yalnızca aynı sitedeki adrese dönülür (açık yönlendirme koruması). */
function safeNext() {
  const next = params.get("next");
  if (!next || !URL.canParse(next, window.location.origin)) return null;
  const url = new URL(next, window.location.origin);
  return url.origin === window.location.origin ? url.pathname + url.search : null;
}

const HOME_BY_ROLE = { esnaf: "./esnaf-panel.html", admin: "./admin-panel.html", musteri: "./index.html" };

function goInside(user) {
  window.location.replace(safeNext() || HOME_BY_ROLE[user.role] || "./index.html");
}

function note(text) {
  noteBox.textContent = text;
  noteBox.hidden = !text;
}

function drawScene(role) {
  byId("auth-scene").replaceChildren(
    role === "esnaf"
      ? createShopFigure({ name: "Senin dükkânın", categorySlug: "butik-ve-aksesuar", decorative: true })
      : createShopFigure({ name: "Pazarist", categorySlug: "oyuncak-ve-hobi", decorative: true })
  );
}

enhancePasswordFields();
drawScene("musteri");
for (const link of document.querySelectorAll("a[data-keep-next]")) {
  const next = safeNext();
  if (next) link.href += `?next=${encodeURIComponent(next)}`;
}
initNavbar({ activePage: "login" }).then((user) => {
  if (user) goInside(user);
});

if (loginForm) {
  if (params.get("durum") === "parola") note("Parolan değişti. Yeni parolanla giriş yap.");
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const email = byId("login-email");
    const password = byId("login-password");
    if (!isEmail(email.value.trim())) return showError(errorBox, "E-posta adresini kontrol et.", email);
    if (!password.value) return showError(errorBox, "Parolanı yaz.", password);
    const codeGroup = byId("login-code-group");
    const code = byId("login-code");
    if (!codeGroup.hidden && !/^\d{6}$/.test(code.value.trim())) return showError(errorBox, "6 haneli kodu yaz.", code);
    showError(errorBox);
    try {
      const data = await withBusy(e.submitter, "Giriş yapılıyor…", () =>
        loginUser({ email: email.value.trim(), password: password.value, code: codeGroup.hidden ? "" : code.value.trim() })
      );
      goInside(data.user);
    } catch (err) {
      // 428: parola doğru, hesapta iki aşamalı giriş açık
      if (err.status === 428) {
        codeGroup.hidden = false;
        code.focus();
        return;
      }
      code.value = "";
      showError(errorBox, errorText(err));
    }
  });
}

if (registerForm) {
  const roles = registerForm.elements.role;
  if (params.get("rol") === "esnaf") roles.value = "esnaf";
  drawScene(roles.value);
  registerForm.addEventListener("change", () => drawScene(roles.value));

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = byId("reg-name");
    const email = byId("reg-email");
    const phone = byId("reg-phone");
    const password = byId("reg-password");
    const again = byId("reg-password2");
    const terms = byId("reg-terms");
    const problem = [
      [name.value.trim().length < 2, "Adını ve soyadını yaz.", name],
      [!isEmail(email.value.trim()), "E-posta adresini kontrol et.", email],
      [phone.value.trim() && !/^[0-9+\-\s()]{7,20}$/.test(phone.value.trim()), "Telefon numaranı kontrol et ya da boş bırak.", phone],
      [!isStrongPassword(password.value), "Parolan en az 8 karakter olmalı, bir harf ve bir rakam içermeli.", password],
      [password.value !== again.value, "İki parola aynı değil.", again],
      [!terms.checked, "Devam etmek için koşulları ve KVKK metnini kabul etmelisin.", terms],
    ].find(([failed]) => failed);
    if (problem) return showError(errorBox, problem[1], problem[2]);
    showError(errorBox);

    const credentials = { email: email.value.trim(), password: password.value };
    try {
      await withBusy(e.submitter, "Hesabın açılıyor…", async () => {
        await registerUser({
          ...credentials,
          full_name: name.value.trim(),
          phone: phone.value.trim() || null,
          role: roles.value,
          terms_accepted: true,
        });
        goInside((await loginUser(credentials)).user);
      });
    } catch (err) {
      showError(errorBox, errorText(err));
      errorBox.scrollIntoView({ block: "center" });
    }
  });
}

if (forgotForm) {
  let email = "";
  forgotForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = byId("forgot-email");
    email = input.value.trim();
    if (!isEmail(email)) return showError(errorBox, "E-posta adresini kontrol et.", input);
    showError(errorBox);
    try {
      const res = await withBusy(e.submitter, "Gönderiliyor…", () => requestPasswordReset(email));
      note(res.message);
      forgotForm.hidden = true;
      resetForm.hidden = false;
      byId("reset-code").focus();
    } catch (err) {
      showError(errorBox, errorText(err));
    }
  });

  resetForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const code = byId("reset-code");
    const password = byId("reset-password");
    if (!/^\d{6}$/.test(code.value.trim())) return showError(errorBox, "Kod 6 rakamdan oluşur.", code);
    if (!isStrongPassword(password.value)) {
      return showError(errorBox, "Parolan en az 8 karakter olmalı, bir harf ve bir rakam içermeli.", password);
    }
    showError(errorBox);
    try {
      await withBusy(e.submitter, "Değiştiriliyor…", () =>
        resetPassword({ email, code: code.value.trim(), new_password: password.value })
      );
      window.location.replace("./giris.html?durum=parola");
    } catch (err) {
      showError(errorBox, errorText(err), code);
    }
  });

  byId("reset-again").addEventListener("click", () => {
    note("");
    showError(errorBox);
    byId("reset-code").value = "";
    resetForm.hidden = true;
    forgotForm.hidden = false;
    byId("forgot-email").focus();
  });
}
