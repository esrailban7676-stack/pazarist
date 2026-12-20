/**
 * Pazarist "Önce Tamir Et / Yenile" Yerel Usta Rehberi ve Etki Kartı Sayfası (XSS-Güvenli)
 */
import { clearElement, createEl } from "../api/client.js";
import {
  createRepairAppointment,
  getCustomerImpact,
  listMyRepairAppointments,
  listPublicRepairServices,
} from "../api/repair.js";
import { getCategories, getCities, getDistricts } from "../api/search.js";
import { renderEmptyState } from "../components/emptyState.js";
import { renderCustomerImpactCard } from "../components/impactCard.js";
import { initNavbar } from "../components/navbar.js";
import { renderPagination } from "../components/pagination.js";
import { renderSkeletonCards } from "../components/skeleton.js";
import { showToast } from "../components/toast.js";
import { debounce } from "../utils/debounce.js";

const searchInput = document.getElementById("repair-q");
const citySelect = document.getElementById("repair-city");
const districtSelect = document.getElementById("repair-district");
const categorySelect = document.getElementById("repair-category");
const servicesGrid = document.getElementById("repair-services-grid");
const paginationEl = document.getElementById("repair-services-pagination");
const totalHintEl = document.getElementById("repair-total-hint");
const impactSection = document.getElementById("customer-impact-section");
const appointmentsSection = document.getElementById("my-appointments-section");
const appointmentsList = document.getElementById("my-appointments-list");

const bookingModal = document.getElementById("repair-booking-modal");
const bookingCloseBtn = document.getElementById("booking-modal-close");
const bookingForm = document.getElementById("repair-booking-form");
const bookingServiceIdInput = document.getElementById("booking-service-id");
const bookingSummaryEl = document.getElementById("booking-service-summary");
const bookingItemDesc = document.getElementById("booking-item-desc");
const bookingDateInput = document.getElementById("booking-preferred-date");
const bookingSubmitBtn = document.getElementById("booking-submit-btn");

let currentUser = null;
let currentPage = 1;
let activeController = null;

function formatPriceRange(minP, maxP) {
  const minStr = Number(minP).toLocaleString("tr-TR");
  const maxStr = Number(maxP).toLocaleString("tr-TR");
  return `${minStr} TL – ${maxStr} TL`;
}

function openBookingModal(service) {
  if (!currentUser || currentUser.role !== "musteri") {
    showToast("Tamir randevusu oluşturmak için müşteri hesabıyla giriş yapmalısınız.", {
      type: "warning",
    });
    return;
  }
  bookingServiceIdInput.value = String(service.id);
  bookingSummaryEl.textContent = `${service.store_name} — ${service.title} (${formatPriceRange(
    service.estimated_min_price,
    service.estimated_max_price
  )})`;
  bookingItemDesc.value = "";
  bookingDateInput.min = new Date().toISOString().split("T")[0];
  bookingDateInput.value = bookingDateInput.min;
  bookingModal.hidden = false;
  bookingItemDesc.focus();
}

function closeBookingModal() {
  bookingModal.hidden = true;
}

function renderServiceCard(service) {
  const card = createEl("article", { className: "card stack" });

  const badgeRow = createEl("div", {
    className: "row-between",
    children: [
      createEl("span", { className: "badge badge-arka-raf", text: service.category_name }),
      service.store_verified
        ? createEl("span", { className: "badge badge-success", text: "Doğrulanmış Usta" })
        : createEl("span", { className: "badge badge-outline", text: "Yerel Esnaf" }),
    ],
  });

  const title = createEl("h3", {
    text: service.title,
    attrs: { style: "margin:0;font-size:var(--text-lg)" },
  });

  const storeLink = createEl("a", {
    className: "text-link",
    text: `${service.store_name} (${service.store_district} / ${service.store_neighborhood})`,
    attrs: { href: `./magaza.html?slug=${encodeURIComponent(service.store_slug)}` },
  });

  const desc = createEl("p", {
    className: "text-muted",
    text:
      service.description ||
      "Mahallenizde özenli ve garantili tamir / bakım hizmeti.",
    attrs: { style: "margin:0" },
  });

  const meta = createEl("div", {
    className: "row-between",
    children: [
      createEl("strong", {
        text: formatPriceRange(service.estimated_min_price, service.estimated_max_price),
      }),
      createEl("span", {
        className: "text-muted",
        text: `Tahmini ${service.turnaround_days} gün`,
      }),
    ],
  });

  const bookBtn = createEl("button", {
    className: "btn btn-primary",
    text: "Tamir Randevusu Al",
    attrs: { type: "button" },
  });
  bookBtn.addEventListener("click", () => openBookingModal(service));

  card.appendChild(badgeRow);
  card.appendChild(title);
  card.appendChild(storeLink);
  card.appendChild(desc);
  card.appendChild(meta);
  card.appendChild(bookBtn);
  return card;
}

async function loadServices() {
  if (activeController) {
    activeController.abort();
  }
  activeController = new AbortController();

  renderSkeletonCards(servicesGrid, { count: 6, withMedia: false });
  try {
    const res = await listPublicRepairServices(
      {
        q: searchInput.value.trim(),
        city: citySelect.value,
        district: districtSelect.value,
        category_id: categorySelect.value,
        page: currentPage,
        limit: 12,
      },
      { signal: activeController.signal }
    );
    const items = res.items || [];
    const total = res.pagination?.total_items ?? res.pagination?.total ?? items.length;
    totalHintEl.textContent = `${total} tamir hizmeti bulundu`;

    clearElement(servicesGrid);
    if (items.length === 0) {
      clearElement(paginationEl);
      renderEmptyState(servicesGrid, {
        title: "Eşleşen tamir ustası bulunamadı",
        description:
          "Farklı bir ilçe, kategori veya arama kelimesi deneyerek mahallenizdeki ustaları keşfedebilirsiniz.",
      });
      return;
    }

    for (const item of items) {
      servicesGrid.appendChild(renderServiceCard(item));
    }

    renderPagination(paginationEl, res.pagination, (nextPage) => {
      currentPage = nextPage;
      loadServices();
    });
  } catch (err) {
    if (err?.name === "AbortError") return;
    clearElement(servicesGrid);
    showToast(err.message || "Tamir ustaları yüklenemedi.", { type: "danger" });
  }
}

async function loadCustomerImpactAndAppointments() {
  if (!currentUser || currentUser.role !== "musteri") {
    return;
  }

  try {
    const impactRes = await getCustomerImpact();
    if (impactRes?.data) {
      renderCustomerImpactCard(impactSection, impactRes.data);
    }
  } catch {
    // Etki kartı yüklenemezse sayfayı bloklama
  }

  appointmentsSection.hidden = false;
  clearElement(appointmentsList);
  try {
    const res = await listMyRepairAppointments({ page: 1, limit: 10 });
    const items = res.items || [];
    if (items.length === 0) {
      renderEmptyState(appointmentsList, {
        title: "Henüz tamir randevunuz yok",
        description:
          "Yukarıdaki yerel ustalardan birini seçerek ilk tamir / bakım talebinizi oluşturabilirsiniz.",
      });
      return;
    }

    for (const appt of items) {
      const row = createEl("article", { className: "card stack" });
      row.appendChild(
        createEl("div", {
          className: "row-between",
          children: [
            createEl("strong", { text: `${appt.service_title} — ${appt.store_name}` }),
            createEl("span", { className: "badge badge-info", text: appt.status_label }),
          ],
        })
      );
      row.appendChild(createEl("p", { text: appt.item_description, attrs: { style: "margin:0" } }));
      row.appendChild(
        createEl("p", {
          className: "text-muted",
          text: `Tercih edilen tarih: ${appt.preferred_date}${
            appt.merchant_note ? ` | Usta notu: ${appt.merchant_note}` : ""
          }`,
          attrs: { style: "margin:0" },
        })
      );
      appointmentsList.appendChild(row);
    }
  } catch {
    // Sessiz geç
  }
}

async function initFilters() {
  try {
    const [citiesRes, catsRes] = await Promise.all([
      getCities().catch(() => ({ data: [] })),
      getCategories({ view: "flat" }).catch(() => ({ data: [] })),
    ]);

    const cities = citiesRes?.data || citiesRes?.items || [];
    for (const city of cities) {
      const name = typeof city === "string" ? city : city.name;
      if (name) {
        citySelect.appendChild(createEl("option", { text: name, attrs: { value: name } }));
      }
    }

    const categories = catsRes?.data || catsRes?.items || [];
    for (const cat of categories) {
      categorySelect.appendChild(
        createEl("option", { text: cat.name, attrs: { value: String(cat.id) } })
      );
    }
  } catch {
    // Filtre listesi yüklenemezse devam et
  }
}

citySelect.addEventListener("change", async () => {
  clearElement(districtSelect);
  districtSelect.appendChild(createEl("option", { text: "Tüm İlçeler", attrs: { value: "" } }));
  districtSelect.disabled = !citySelect.value;

  if (citySelect.value) {
    try {
      const res = await getDistricts(citySelect.value);
      const districts = res?.data || res?.items || [];
      for (const dist of districts) {
        const name = typeof dist === "string" ? dist : dist.name;
        if (name) {
          districtSelect.appendChild(createEl("option", { text: name, attrs: { value: name } }));
        }
      }
    } catch {
      // Yoksay
    }
  }
  currentPage = 1;
  loadServices();
});

districtSelect.addEventListener("change", () => {
  currentPage = 1;
  loadServices();
});

categorySelect.addEventListener("change", () => {
  currentPage = 1;
  loadServices();
});

const debouncedSearch = debounce(() => {
  currentPage = 1;
  loadServices();
}, 320);

searchInput.addEventListener("input", debouncedSearch);

bookingCloseBtn.addEventListener("click", closeBookingModal);
bookingModal.addEventListener("click", (e) => {
  if (e.target === bookingModal) closeBookingModal();
});

bookingForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const serviceId = Number(bookingServiceIdInput.value);
  if (!serviceId) return;

  bookingSubmitBtn.disabled = true;
  try {
    const res = await createRepairAppointment(serviceId, {
      item_description: bookingItemDesc.value.trim(),
      preferred_date: bookingDateInput.value,
    });
    showToast(res.message || "Tamir randevunuz oluşturuldu.", { type: "success" });
    closeBookingModal();
    await loadCustomerImpactAndAppointments();
  } catch (err) {
    showToast(err.message || "Randevu talebi gönderilemedi.", { type: "danger" });
  } finally {
    bookingSubmitBtn.disabled = false;
  }
});

(async function bootstrap() {
  currentUser = await initNavbar({ activePage: "repair" });
  await Promise.all([initFilters(), loadServices(), loadCustomerImpactAndAppointments()]);
})();
