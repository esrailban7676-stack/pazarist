/**
 * Pazarist Kumbaram: bekleyip vazgeçilen ürünlerin parası ve tasarruf hedefi.
 */
import { createEl, formatCurrency, formatDateTime, requireRoleGuard } from "../api/client.js";
import { getSavings, setSavingsGoal } from "../api/community.js";
import { createJarFigure } from "../components/jarFigure.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { showToast } from "../components/toast.js";

const byId = (id) => document.getElementById(id);
const form = byId("goal-form");

function render(data, { fillForm = false } = {}) {
  const saved = Number(data.total_saved);
  const target = Number(data.goal?.target_amount || 0);
  const ratio = target > 0 ? Math.min(1, saved / target) : Math.min(1, data.entry_count / 10);

  byId("jar-figure").replaceChildren(createJarFigure(ratio, data.entry_count > 0));
  byId("jar-total").textContent = formatCurrency(saved);
  byId("jar-text").textContent = !data.goal
    ? "Bir hedef koy, kumbaran ona doğru dolsun."
    : saved >= target
      ? `${data.goal.title} için hedefine ulaştın!`
      : `${data.goal.title} için ${formatCurrency(target - saved)} kaldı.`;
  if (fillForm && data.goal) {
    byId("goal-title").value = data.goal.title;
    byId("goal-amount").value = Number(data.goal.target_amount);
  }

  if (data.entries.length === 0) {
    renderEmptyState(byId("jar-list"), {
      title: "Kumbaran boş",
      description: "Bir ürünü 72 saat beklet. Vazgeçersen parası buraya düşer.",
      actionLabel: "Bir ürünü süz",
      actionHref: "./suzgec.html",
    });
    return;
  }
  byId("jar-list").replaceChildren(
    createEl("ul", {
      className: "jar-list",
      children: data.entries.map((entry) =>
        createEl("li", {
          children: [
            createEl("span", {
              children: [
                createEl("strong", { text: entry.product_name }),
                createEl("span", { text: formatDateTime(entry.decided_at) }),
              ],
            }),
            createEl("strong", { text: `+${formatCurrency(entry.amount)}` }),
          ],
        })
      ),
    })
  );
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const title = byId("goal-title").value.trim();
  const target = Number(byId("goal-amount").value);
  if (title.length < 2 || !(target > 0)) {
    showToast("Hedefinin adını ve tutarını yaz.", { type: "warning" });
    return;
  }
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    render(await setSavingsGoal({ title, target_amount: target }));
    showToast("Hedefin kaydedildi.", { type: "success" });
  } catch (err) {
    showToast(err.message || "Hedef kaydedilemedi.", { type: "danger" });
  } finally {
    button.disabled = false;
  }
});

requireRoleGuard(["musteri"]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "savings" });
  try {
    render(await getSavings(), { fillForm: true });
  } catch (err) {
    renderEmptyState(byId("jar-list"), {
      title: "Kumbaran yüklenemedi",
      description: err.message || "Lütfen tekrar dene.",
      actionLabel: "Tekrar dene",
      onAction: () => window.location.reload(),
    });
  }
});
