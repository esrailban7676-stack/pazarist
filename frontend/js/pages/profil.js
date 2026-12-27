/**
 * Pazarist Profil Sayfası: hesap bilgileri ve parola değiştirme
 */
import { changePassword, clearSessionState, updateProfile } from "../api/auth.js";
import { createEl, formatDateTime, requireRoleGuard } from "../api/client.js";
import { deleteMyAccount, exportMyPrivacyData } from "../api/security.js";
import { openModal } from "../components/modal.js";
import { initNavbar } from "../components/navbar.js";
import { enhancePasswordFields, isStrongPassword } from "../components/passwordField.js";
import { showToast } from "../components/toast.js";
import { errorText, showError, withBusy } from "../utils/forms.js";
import { field, input, meta, run, simpleForm } from "../utils/ui.js";

const byId = (id) => document.getElementById(id);
const ROLE_TEXT = { musteri: "Müşteri", esnaf: "Esnaf", admin: "Yönetici" };
const SHORTCUTS = {
  musteri: [["./siparislerim.html", "Siparişlerim"], ["./favoriler.html", "Favorilerim"], ["./butcem.html", "Bütçem"], ["./komsu-profilim.html", "Rozetlerim"]],
  esnaf: [["./esnaf-panel.html", "Dükkânım"], ["./esnaf-panel.html?sekme=siparisler", "Siparişler"]],
  admin: [["./admin-panel.html", "Yönetim"]],
};

function renderHead(user) {
  byId("profile-head").replaceChildren(
    createEl("div", {
      className: "profile-initial",
      text: user.full_name.charAt(0).toLocaleUpperCase("tr-TR"),
      attrs: { "aria-hidden": "true" },
    }),
    createEl("div", {
      children: [
        createEl("h1", { text: user.full_name, attrs: { id: "profile-name" } }),
        createEl("p", { text: `${ROLE_TEXT[user.role]}, ${formatDateTime(user.created_at).slice(0, 10)} tarihinden beri burada` }),
        createEl("div", {
          className: "cluster",
          children: SHORTCUTS[user.role].map(([href, text]) =>
            createEl("a", { className: "btn btn-outline", text, attrs: { href } })
          ),
        }),
      ],
    })
  );
}

byId("profile-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = byId("pf-name");
  const phone = byId("pf-phone");
  const box = byId("profile-error");
  if (name.value.trim().length < 2) return showError(box, "Adını ve soyadını yaz.", name);
  showError(box);
  try {
    const user = await withBusy(e.submitter, "Kaydediliyor…", () =>
      updateProfile({ full_name: name.value.trim(), phone: phone.value.trim() || null })
    );
    renderHead(user);
    initNavbar({ activePage: "profile" });
    showToast("Bilgilerin güncellendi.", { type: "success" });
  } catch (err) {
    showError(box, errorText(err));
  }
});

byId("password-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const current = byId("pw-current");
  const next = byId("pw-new");
  const box = byId("password-error");
  if (!current.value) return showError(box, "Şu anki parolanı yaz.", current);
  if (!isStrongPassword(next.value)) {
    return showError(box, "Yeni parolan en az 8 karakter olmalı, bir harf ve bir rakam içermeli.", next);
  }
  showError(box);
  try {
    await withBusy(e.submitter, "Değiştiriliyor…", () =>
      changePassword({ current_password: current.value, new_password: next.value })
    );
    window.location.replace("./giris.html?durum=parola");
  } catch (err) {
    showError(box, errorText(err));
  }
});

byId("export-data").addEventListener("click", (e) =>
  run(e.currentTarget, async () => {
    const { data } = await exportMyPrivacyData();
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const link = createEl("a", { attrs: { href: url, download: "pazarist-verilerim.json" } });
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }, "Verilerin indirildi.")
);

byId("delete-account").addEventListener("click", () => {
  const password = input({ type: "password", autocomplete: "current-password" });
  const form = simpleForm({
    fields: [
      meta("Adın, e-postan ve telefonun kalıcı olarak silinir. Geçmiş siparişler, kime ait olduğu belli olmadan esnafın kaydında kalır. Bu işlem geri alınamaz."),
      field("dl-password", "Onaylamak için parolanı yaz", password),
    ],
    submitText: "Hesabımı kalıcı olarak sil",
    validate: () => (password.value ? "" : "Parolanı yaz."),
    onSubmit: async () => {
      await deleteMyAccount({ current_password: password.value });
      clearSessionState();
      window.location.replace("./index.html");
    },
  });
  form.querySelector("button[type=submit]").classList.add("btn-danger");
  openModal({ title: "Hesabını sil", body: form });
  password.focus();
});

enhancePasswordFields();
requireRoleGuard([]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "profile" });
  renderHead(user);
  byId("pf-name").value = user.full_name;
  byId("pf-email").value = user.email;
  byId("pf-phone").value = user.phone || "";
});
