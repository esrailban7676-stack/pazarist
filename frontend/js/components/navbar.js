/**
 * Pazarist Ortak Üst Gezinme Çubuğu ve Alt Bilgi Bileşeni (XSS-Güvenli)
 */
import { clearElement, createEl, initSession } from "../api/client.js";
import { logoutUser } from "../api/auth.js";
import { getUnreadNotificationCount } from "../api/engagement.js";
import { showToast } from "./toast.js";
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

function getRootPrefix() {
  return window.location.pathname.includes("/pages/") ? "../" : "./";
}

function renderHeader(headerEl, user, activePage) {
  clearElement(headerEl);
  headerEl.className = "site-header";
  const prefix = getRootPrefix();

  const brand = createEl("a", {
    className: "brand-link",
    attrs: { href: `${prefix}index.html` },
    children: [
      createEl("span", { className: "brand-mark", text: "P", attrs: { "aria-hidden": "true" } }),
      createEl("span", { text: "Pazarist" }),
    ],
  });

  const navLinks = createEl("div", { className: "nav-links" });
  navLinks.appendChild(makeNavLink(`${prefix}index.html`, "Ana Sayfa", "home", activePage));
  navLinks.appendChild(makeNavLink(`${prefix}kesif.html`, "Keşfet", "discover", activePage));
  navLinks.appendChild(makeNavLink(`${prefix}suzgec.html`, "Akıllı Süzgeç", "suzgec", activePage));
  navLinks.appendChild(makeNavLink(`${prefix}mahallede-var-mi.html`, "Mahallede Var mı?", "demands", activePage));
  navLinks.appendChild(makeNavLink(`${prefix}tamir-rehberi.html`, "Tamir Rehberi", "repair", activePage));
  navLinks.appendChild(makeNavLink(`${prefix}askida-mahalle.html`, "Askıda Mahalle", "askida", activePage));

  if (user?.role === "musteri") {
    navLinks.appendChild(makeNavLink(`${prefix}favorilerim.html`, "Favorilerim", "favorites", activePage));
    navLinks.appendChild(makeNavLink(`${prefix}pages/butcem.html`, "Bütçem", "budget", activePage));
    navLinks.appendChild(makeNavLink(`${prefix}sepet.html`, "Sepetim", "cart", activePage));
    navLinks.appendChild(makeNavLink(`${prefix}siparislerim.html`, "Siparişlerim", "orders", activePage));
    navLinks.appendChild(makeNavLink(`${prefix}komsu-profilim.html`, "Komşu Profilim", "neighbor", activePage));
  } else if (user?.role === "esnaf") {
    navLinks.appendChild(makeNavLink(`${prefix}esnaf-panel.html`, "Esnaf Paneli", "merchant", activePage));
    navLinks.appendChild(makeNavLink(`${prefix}komsu-profilim.html`, "Komşu Profilim", "neighbor", activePage));
  } else if (user?.role === "admin") {
    navLinks.appendChild(makeNavLink(`${prefix}admin-panel.html`, "Admin Paneli", "admin", activePage));
    navLinks.appendChild(makeNavLink(`${prefix}komsu-profilim.html`, "Komşu Profilim", "neighbor", activePage));
  }

  const navActions = createEl("div", { className: "nav-actions" });

  if (user) {
    const unreadBadge = createEl("span", {
      className: "badge badge-danger",
      text: "0",
      attrs: { id: "nav-unread-badge", hidden: true },
    });
    const notifLink = makeNavLink(`${prefix}bildirimler.html`, "Bildirimler ", "notifications", activePage, [
      unreadBadge,
    ]);
    navActions.appendChild(notifLink);
    navActions.appendChild(
      makeNavLink("./hesap-gizlilik.html", "Hesap & Gizlilik", "privacy", activePage)
    );

    const roleText = ROLE_LABELS[user.role] || "Üye";
    navActions.appendChild(
      createEl("span", {
        className: "nav-user-pill",
        text: `${user.full_name || user.email} (${roleText})`,
      })
    );

    const logoutBtn = createEl("button", {
      className: "btn btn-outline btn-sm",
      text: "Çıkış Yap",
      attrs: { type: "button" },
    });
    logoutBtn.addEventListener("click", async () => {
      try {
        await logoutUser();
        showToast("Oturumunuz güvenli biçimde kapatıldı.", { type: "info" });
        window.location.href = `${prefix}index.html`;
      } catch {
        window.location.href = `${prefix}index.html`;
      }
    });
    navActions.appendChild(logoutBtn);
  } else {
    navActions.appendChild(
      createEl("a", {
        className: "btn btn-outline btn-sm",
        text: "Giriş Yap",
        attrs: { href: "./giris.html" },
      })
    );
    navActions.appendChild(
      createEl("a", {
        className: "btn btn-sm",
        text: "Kayıt Ol",
        attrs: { href: "./kayit.html" },
      })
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

function renderFooter(footerEl) {
  clearElement(footerEl);
  footerEl.className = "site-footer";
  const inner = createEl("div", {
    className: "container footer-inner",
    children: [
      createEl("span", {
        text: "Pazarist — Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu",
      }),
      createEl("div", {
        className: "cluster",
        children: [
          createEl("a", { text: "Keşfet", attrs: { href: "./kesif.html" } }),
          createEl("a", { text: "Akıllı Süzgeç", attrs: { href: "./suzgec.html" } }),
          createEl("a", { text: "Esnaf Başvurusu", attrs: { href: "./kayit.html" } }),
        ],
      }),
    ],
  });
  footerEl.appendChild(inner);
}
