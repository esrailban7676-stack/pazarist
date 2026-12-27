/**
 * Pazarist Ortak Üst Gezinme Çubuğu ve Alt Bilgi Bileşeni (XSS-Güvenli)
 */
import { clearElement, createEl, initSession } from "../api/client.js";
import { logoutUser } from "../api/auth.js";
import { getUnreadNotificationCount } from "../api/engagement.js";
import { initPwa } from "./pwa.js";

const ROLE_LABELS = Object.freeze({
  musteri: "Müşteri",
  esnaf: "Esnaf",
  admin: "Yönetici",
});

/**
 * Ortak navbar ve footer'ı başlatır ve aktif kullanıcıyı döndürür.
 * @param {{ activePage?: string }} [options]
 * @returns {Promise<Record<string, any> | null>}
 */
export async function initNavbar({ activePage = "" } = {}) {
  const headerEl = document.getElementById("site-header");
  const footerEl = document.getElementById("site-footer");

  const user = await initSession();

  if (headerEl) {
    renderHeader(headerEl, user, activePage);
    if (user) {
      getUnreadNotificationCount()
        .then((count) => {
          const badge = document.getElementById("nav-unread-badge");
          if (badge && count > 0) {
            badge.textContent = String(count);
            badge.hidden = false;
          }
        })
        .catch(() => {});
    }
  }

  if (footerEl) {
    renderFooter(footerEl);
  }

  initPwa();

  return user;
}

function makeNavLink(href, label, id, activePage, extraChildren = []) {
  const isCurrent = activePage === id;
  return createEl("a", {
    className: "nav-link",
    text: label,
    attrs: {
      href,
      "aria-current": isCurrent ? "page" : null,
    },
    children: extraChildren,
  });
}

/** Hesap menüsü: kişisel sayfalar, bildirimler ve çıkış. */
function createAccountMenu(user, activePage) {
  const items = [];
  if (user.role === "musteri") {
    items.push(
      makeNavLink("./siparislerim.html", "Siparişlerim", "orders", activePage),
      makeNavLink("./favoriler.html", "Favorilerim", "favorites", activePage),
      makeNavLink("./kumbara.html", "Kumbaram", "savings", activePage),
      makeNavLink("./butcem.html", "Bütçem", "budget", activePage),
      makeNavLink("./komsu-profilim.html", "Komşu rozetlerim", "neighbor", activePage)
    );
  }
  items.push(
    makeNavLink("./profil.html", "Profilim", "profile", activePage),
    makeNavLink("./bildirimler.html", "Bildirimler ", "notifications", activePage, [
      createEl("span", {
        className: "badge badge-danger",
        text: "0",
        attrs: { id: "nav-unread-badge", hidden: true },
      }),
    ])
  );
  const logoutBtn = createEl("button", {
    className: "nav-link",
    text: "Çıkış yap",
    attrs: { type: "button" },
  });
  logoutBtn.addEventListener("click", async () => {
    try {
      await logoutUser();
    } finally {
      window.location.href = "./index.html";
    }
  });
  items.push(logoutBtn);

  const firstName = String(user.full_name || user.email || ROLE_LABELS[user.role]).split(" ")[0];
  const menu = createEl("details", {
    className: "nav-account",
    children: [
      createEl("summary", { text: firstName }),
      createEl("div", { className: "nav-account-menu", children: items }),
    ],
  });
  document.addEventListener("click", (e) => {
    if (!menu.contains(e.target)) menu.open = false;
  });
  menu.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !menu.open) return;
    menu.open = false;
    menu.querySelector("summary").focus();
  });
  return menu;
}

function renderHeader(headerEl, user, activePage) {
  clearElement(headerEl);
  headerEl.className = "site-header";

  const brand = createEl("a", {
    className: "brand-link",
    attrs: { href: "./index.html" },
    children: [
      createEl("span", { className: "brand-mark", text: "P", attrs: { "aria-hidden": "true" } }),
      createEl("span", { text: "Pazarist" }),
    ],
  });

  const navLinks = createEl("div", { className: "nav-links" });
  for (const [href, label, id] of [
    ["./index.html", "Ana Sayfa", "home"],
    ["./kesif.html", "Keşfet", "discover"],
    ["./sokak.html", "Sokak", "street"],
    ["./var-mi.html", "Var mı?", "demands"],
    ["./tamir-rehberi.html", "Tamir", "repair"],
    ["./askida-mahalle.html", "Askıda", "askida"],
    ["./suzgec.html", "Akıllı Süzgeç", "suzgec"],
  ]) {
    navLinks.appendChild(makeNavLink(href, label, id, activePage));
  }

  const navActions = createEl("div", { className: "nav-actions" });
  if (user) {
    if (user.role === "musteri") {
      navActions.appendChild(makeNavLink("./dukkan-ac.html", "Dükkân aç", "open-store", activePage));
      navActions.appendChild(makeNavLink("./sepet.html", "Sepetim", "cart", activePage));
    } else if (user.role === "esnaf") {
      navActions.appendChild(makeNavLink("./esnaf-panel.html", "Dükkânım", "merchant", activePage));
    } else if (user.role === "admin") {
      navActions.appendChild(makeNavLink("./admin-panel.html", "Yönetim", "admin", activePage));
    }
    navActions.appendChild(createAccountMenu(user, activePage));
  } else {
    navActions.append(
      makeNavLink("./dukkan-ac.html", "Dükkân aç", "open-store", activePage),
      createEl("a", {
        className: "btn btn-outline",
        text: "Giriş yap",
        attrs: { href: "./giris.html" },
      }),
      createEl("a", { className: "btn", text: "Kayıt ol", attrs: { href: "./kayit.html" } })
    );
  }

  const menuEl = createEl("div", {
    className: "nav-menu",
    attrs: { id: "pazarist-nav-menu" },
    children: [navLinks, navActions],
  });

  const toggleBtn = createEl("button", {
    className: "nav-toggle",
    text: "Menü",
    attrs: {
      type: "button",
      "aria-expanded": "false",
      "aria-controls": "pazarist-nav-menu",
      "aria-label": "Gezinme menüsünü aç veya kapat",
    },
  });

  toggleBtn.addEventListener("click", () => {
    const isOpen = menuEl.classList.toggle("is-open");
    toggleBtn.setAttribute("aria-expanded", String(isOpen));
  });

  const inner = createEl("div", {
    className: "container navbar-inner",
    children: [brand, toggleBtn, menuEl],
  });

  headerEl.appendChild(inner);
}

const FOOTER_GROUPS = [
  ["Çarşı", [["./kesif.html", "Keşfet"], ["./sokak.html", "Mahalle sokağı"], ["./var-mi.html", "Mahallede var mı?"], ["./tamir-rehberi.html", "Tamir rehberi"], ["./askida-mahalle.html", "Askıda Mahalle"], ["./suzgec.html", "Akıllı Süzgeç"]]],
  ["Esnaf", [["./dukkan-ac.html", "Dükkân aç"], ["./esnaf-panel.html", "Esnaf paneli"], ["./kosullar.html", "Kullanım koşulları"]]],
  ["Pazarist", [["./hakkimizda.html", "Hakkımızda"], ["./iletisim.html", "İletişim"], ["./kvkk.html", "KVKK metni"]]],
];

function renderFooter(footerEl) {
  footerEl.className = "site-footer";
  footerEl.replaceChildren(
    createEl("div", {
      className: "container footer-inner",
      children: [
        createEl("div", {
          className: "footer-brand",
          children: [
            createEl("strong", { text: "Pazarist" }),
            createEl("p", { text: "Mahalle esnafının dijital vitrini." }),
            createEl("p", { text: "81 ilin esnafına açık." }),
          ],
        }),
        ...FOOTER_GROUPS.map(([title, links]) =>
          createEl("nav", {
            attrs: { "aria-label": title },
            children: [
              createEl("strong", { text: title }),
              ...links.map(([href, text]) => createEl("a", { text, attrs: { href } })),
            ],
          })
        ),
      ],
    }),
    createEl("p", {
      className: "container footer-note",
      text: `© ${new Date().getFullYear()} Pazarist. Okul projesidir; dükkânlar, ürünler ve kişiler örnektir.`,
    })
  );
}
