/**
 * Pazarist Giriş ve Kayıt Sayfaları Denetleyicisi
 */
import { loginUser, registerUser } from "../api/auth.js";
import { initNavbar } from "../components/navbar.js";
import { showToast } from "../components/toast.js";

const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");

function redirectByRole(user) {
  const params = new URLSearchParams(window.location.search);
  const next = params.get("next");
  if (next && next.startsWith("/") && !next.startsWith("//")) {
    window.location.href = next;
    return;
  }
  if (user?.role === "esnaf") {
    window.location.href = "./esnaf-panel.html";
  } else if (user?.role === "admin") {
    window.location.href = "./admin-panel.html";
  } else {
    window.location.href = "./kesif.html";
  }
}

if (loginForm) {
  initNavbar({ activePage: "login" }).then((user) => {
    if (user) redirectByRole(user);
  });

  const errorBox = document.getElementById("login-error-box");
  const submitBtn = document.getElementById("login-submit-btn");

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (errorBox) errorBox.hidden = true;

    const email = document.getElementById("login-email")?.value.trim() || "";
    const password = document.getElementById("login-password")?.value || "";

    if (!email || !password) {
      if (errorBox) {
        errorBox.textContent = "Lütfen e-posta adresinizi ve parolanızı girin.";
        errorBox.hidden = false;
      }
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Giriş yapılıyor...";

    try {
      const data = await loginUser({ email, password });
      showToast("Giriş başarılı. Yönlendiriliyorsunuz...", { type: "success" });
      redirectByRole(data.user);
    } catch (err) {
      if (errorBox) {
        errorBox.textContent = err.message || "Giriş yapılamadı.";
        errorBox.hidden = false;
      }
      submitBtn.disabled = false;
      submitBtn.textContent = "Giriş Yap";
    }
  });
}

if (registerForm) {
  initNavbar({ activePage: "register" });

  const errorBox = document.getElementById("register-error-box");
  const submitBtn = document.getElementById("register-submit-btn");

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (errorBox) errorBox.hidden = true;

    const role = document.getElementById("reg-role")?.value || "musteri";
    const full_name = document.getElementById("reg-name")?.value.trim() || "";
    const email = document.getElementById("reg-email")?.value.trim() || "";
    const phone = document.getElementById("reg-phone")?.value.trim() || null;
    const password = document.getElementById("reg-password")?.value || "";

    if (full_name.length < 2 || !email || password.length < 8) {
      if (errorBox) {
        errorBox.textContent =
          "Lütfen ad soyad (en az 2 karakter), geçerli e-posta ve en az 8 karakterli parola girin.";
        errorBox.hidden = false;
      }
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Hesap oluşturuluyor...";

    try {
      await registerUser({ email, password, full_name, phone, role });
      showToast("Hesabınız oluşturuldu. Şimdi giriş yapabilirsiniz.", { type: "success" });
      window.location.href = "./giris.html";
    } catch (err) {
      if (errorBox) {
        errorBox.textContent = err.message || "Kayıt tamamlanamadı.";
        errorBox.hidden = false;
      }
      submitBtn.disabled = false;
      submitBtn.textContent = "Hesap Oluştur";
    }
  });
}
