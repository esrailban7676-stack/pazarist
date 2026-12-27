/** Pazarist il / ilçe / mahalle süzgeci (dükkân bulunan yerler listelenir). */
import { createEl } from "../api/client.js";
import { listCities, listDistricts, listNeighborhoods } from "../api/search.js";
import { field, select } from "../utils/ui.js";

const nameOf = (item, key) => (typeof item === "string" ? item : item[key] || item.name || "");

function fill(el, placeholder, names) {
  el.replaceChildren(
    ...[["", placeholder], ...names.filter(Boolean).map((n) => [n, n])].map(([value, text]) =>
      createEl("option", { text, attrs: { value } })
    )
  );
  el.disabled = names.length === 0;
}

/**
 * @param {string} prefix Alan kimliklerinin ön eki
 * @param {(place: { city: string, district: string, neighborhood: string }) => void} onChange
 */
export function createPlaceFilter(prefix, onChange) {
  const city = select([["", "Bütün iller"]]);
  const district = select([["", "Bütün ilçeler"]]);
  const neighborhood = select([["", "Bütün mahalleler"]]);
  district.disabled = true;
  neighborhood.disabled = true;
  const place = () => ({ city: city.value, district: district.value, neighborhood: neighborhood.value });

  city.addEventListener("change", async () => {
    fill(district, "Bütün ilçeler", []);
    fill(neighborhood, "Bütün mahalleler", []);
    onChange(place());
    if (!city.value) return;
    const wanted = city.value;
    const items = await listDistricts(wanted).catch(() => []);
    if (city.value === wanted) fill(district, "Bütün ilçeler", items.map((i) => nameOf(i, "district")));
  });
  district.addEventListener("change", async () => {
    fill(neighborhood, "Bütün mahalleler", []);
    onChange(place());
    if (!district.value) return;
    const wanted = district.value;
    const items = await listNeighborhoods(city.value, wanted).catch(() => []);
    if (district.value === wanted) fill(neighborhood, "Bütün mahalleler", items.map((i) => nameOf(i, "neighborhood")));
  });
  neighborhood.addEventListener("change", () => onChange(place()));
  listCities()
    .then((items) => fill(city, "Bütün iller", items.map((i) => nameOf(i, "city"))))
    .catch(() => {});

  return {
    place,
    nodes: [field(`${prefix}-city`, "İl", city), field(`${prefix}-district`, "İlçe", district), field(`${prefix}-neighborhood`, "Mahalle", neighborhood)],
  };
}
