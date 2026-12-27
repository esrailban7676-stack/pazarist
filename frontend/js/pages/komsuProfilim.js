/**
 * Pazarist Komşu Rozetlerim: mahalleye katkı ve kazanılan rozetler
 */
import { createEl, formatCurrency, requireRoleGuard } from "../api/client.js";
import { getMyNeighborSummary } from "../api/profile.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { errorText } from "../utils/forms.js";
import { formatDay, meta, statCard } from "../utils/ui.js";

const byId = (id) => document.getElementById(id);

function badgeCard(item) {
  const ratio = Math.min(1, item.progress_current / Math.max(1, item.progress_target));
  const fill = createEl("span", { className: "meter-fill" });
  fill.style.width = `${ratio * 100}%`;
  return createEl("article", {
    className: item.is_earned ? "neighbor-badge is-earned" : "neighbor-badge",
    children: [
      createEl("h3", { text: item.badge_name }),
      createEl("p", { text: item.description }),
      createEl("div", {
        className: "meter",
        attrs: { role: "progressbar", "aria-label": item.badge_name, "aria-valuemin": 0, "aria-valuemax": item.progress_target, "aria-valuenow": Math.min(item.progress_current, item.progress_target) },
        children: [fill],
      }),
      meta(item.is_earned && item.earned_at ? `${formatDay(item.earned_at)} tarihinde kazandın` : `${item.progress_current} / ${item.progress_target}. ${item.criteria_note}`),
    ],
  });
}

async function load() {
  try {
    const data = await getMyNeighborSummary();
    const s = data.stats;
    byId("neighbor-lead").textContent = `${data.total_badges_count} rozetten ${data.earned_badges_count} tanesi sende.`;
    byId("neighbor-stats").replaceChildren(
      statCard("Vazgeçip tuttuğun", formatCurrency(s.estimated_saved_amount), `${s.waitlist_abandoned} üründen vazgeçtin`),
      statCard("Dükkândan aldığın", s.pickup_orders_count, "Gel-Al sipariş"),
      statCard("Tamir ettirdiğin", s.repair_preference_count, "Yenisini almadan önce"),
      statCard("Askıya bıraktığın", s.solidarity_contribution_count, "Komşuna destek")
    );
    byId("neighbor-badges").replaceChildren(...data.badges.map(badgeCard));
  } catch (err) {
    renderEmptyState(byId("neighbor-badges"), { title: "Rozetlerin yüklenemedi", description: errorText(err), actionLabel: "Tekrar dene", onAction: load });
  }
}

requireRoleGuard([]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "neighbor" });
  load();
});
