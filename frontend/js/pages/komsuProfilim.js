/**
 * Pazarist Bilinçli Komşu Profili Sayfa Denetleyicisi (XSS-Güvenli)
 */
import {
  clearElement,
  createEl,
  formatCurrency,
  formatDateTime,
  requireAuthGuard,
} from "../api/client.js";
import { getMyNeighborSummary } from "../api/profile.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";

const manifestoCardEl = document.getElementById("neighbor-manifesto-card");
const statsGridEl = document.getElementById("neighbor-stats-grid");
const badgesGridEl = document.getElementById("neighbor-badges-grid");

function renderStatCard(label, value, note) {
  return createEl("article", {
    className: "card stack",
    children: [
      createEl("span", { className: "meta-text", text: label }),
      createEl("strong", {
        text: String(value),
        attrs: { style: "font-size: var(--text-2xl); color: var(--color-primary)" },
      }),
      createEl("span", { className: "meta-text", text: note }),
    ],
  });
}

function renderBadgeCard(badge) {
  const statusBadge = createEl("span", {
    className: badge.is_earned ? "badge badge-success" : "badge",
    text: badge.is_earned ? "Kazanıldı" : "İlerleniyor",
  });

  const progressText = `${badge.progress_current} / ${badge.progress_target}`;
  const earnedText = badge.earned_at
    ? `Kazanılma tarihi: ${formatDateTime(badge.earned_at)}`
    : badge.criteria_note;

  return createEl("article", {
    className: "card card-lg stack",
    attrs: {
      "aria-label": `${badge.badge_name} rozeti`,
    },
    children: [
      createEl("div", {
        className: "cluster",
        attrs: { style: "justify-content: space-between; align-items: center" },
        children: [
          createEl("h3", {
            text: badge.badge_name,
            attrs: { style: "margin: 0; font-size: var(--text-lg)" },
          }),
          statusBadge,
        ],
      }),
      createEl("p", { text: badge.description, attrs: { style: "margin: 0" } }),
      createEl("div", {
        className: "cluster",
        attrs: { style: "justify-content: space-between; align-items: center" },
        children: [
          createEl("span", { className: "meta-text", text: earnedText }),
          createEl("span", { className: "badge", text: `İlerleme: ${progressText}` }),
        ],
      }),
    ],
  });
}

async function loadNeighborProfile() {
  renderSkeletonCards(badgesGridEl, 4);
  try {
    const summary = await getMyNeighborSummary();

    clearElement(manifestoCardEl);
    manifestoCardEl.appendChild(
      createEl("div", {
        className: "cluster",
        attrs: { style: "justify-content: space-between; align-items: center" },
        children: [
          createEl("h2", {
            text: `${summary.full_name} — Bilinçli Komşu Özeti`,
            attrs: { style: "margin: 0; font-size: var(--text-xl)" },
          }),
          createEl("span", {
            className: "badge badge-success",
            text: `${summary.earned_badges_count} / ${summary.total_badges_count} Rozet`,
          }),
        ],
      })
    );
    manifestoCardEl.appendChild(
      createEl("p", {
        className: "meta-text",
        text: summary.neighbor_manifesto,
        attrs: { style: "margin: 0; line-height: 1.6" },
      })
    );

    const stats = summary.stats || {};
    clearElement(statsGridEl);
    statsGridEl.appendChild(
      renderStatCard(
        "72 Saat Bekleme Listesi",
        stats.waitlist_abandoned ?? 0,
        `Toplam ${stats.waitlist_total ?? 0} düşünceli beklemeden vazgeçildi`
      )
    );
    statsGridEl.appendChild(
      renderStatCard(
        "Tahmini Tasarruf",
        formatCurrency(stats.estimated_saved_amount ?? 0),
        "Dürtüsel alımdan vazgeçilerek korunan bütçe"
      )
    );
    statsGridEl.appendChild(
      renderStatCard(
        "Gel-Al Yerel Sipariş",
        stats.pickup_orders_count ?? 0,
        "Doğrudan dükkândan teslim alınan siparişler"
      )
    );
    statsGridEl.appendChild(
      renderStatCard(
        "Onarım & Dayanışma",
        (stats.repair_preference_count ?? 0) + (stats.solidarity_contribution_count ?? 0),
        "Tamir/bakım ve Askıda Mahalle katkıları"
      )
    );

    clearElement(badgesGridEl);
    const badges = summary.badges || [];
    if (badges.length === 0) {
      renderEmptyState(badgesGridEl, {
        title: "Henüz rozet bilgisi yüklenemedi",
        description: "Lütfen sayfayı yenileyerek tekrar deneyin.",
      });
      return;
    }

    for (const badge of badges) {
      badgesGridEl.appendChild(renderBadgeCard(badge));
    }
  } catch (err) {
    clearElement(manifestoCardEl);
    clearElement(badgesGridEl);
    showToast(err.message || "Komşu profili yüklenemedi.", { type: "danger" });
    renderEmptyState(badgesGridEl, {
      title: "Komşu profili şu anda görüntülenemiyor",
      description: err.message || "Lütfen daha sonra tekrar deneyin.",
    });
  }
}

requireAuthGuard().then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "neighbor" });
  await loadNeighborProfile();
});
