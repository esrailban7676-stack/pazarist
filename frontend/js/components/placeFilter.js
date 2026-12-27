/** Pazarist il / ilçe / mahalle seçimi: süzgeçler ve formlar aynı listeyi kullanır. */
import { createEl } from "../api/client.js";
import { listCities, listDistricts, listNeighborhoods } from "../api/search.js";
import { field, input, select } from "../utils/ui.js";

const nameOf = (item, key) => (typeof item === "string" ? item : item[key] || item.name || "");

/** Dükkân sayısı varsa yanına yazar: "İstanbul (6)". */
export const placeLabel = (item, key) =>
  item.active_store_count > 0 ? `${nameOf(item, key)} (${item.active_store_count})` : nameOf(item, key);

/** @param {Array<[string, string]>} options [değer, görünen metin] */
function fill(el, placeholder, options) {
  el.replaceChildren(
    ...[["", placeholder], ...options.filter(([value]) => value)].map(([value, text]) =>
      createEl("option", { text, attrs: { value } })
    )
  );
  el.disabled = options.length === 0;
}
const labeled = (items, key) => items.map((item) => [nameOf(item, key), placeLabel(item, key)]);
const plain = (items, key) => items.map((item) => [nameOf(item, key), nameOf(item, key)]);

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
    if (city.value === wanted) fill(district, "Bütün ilçeler", labeled(items, "district"));
  });
  district.addEventListener("change", async () => {
    fill(neighborhood, "Bütün mahalleler", []);
    onChange(place());
    if (!district.value) return;
    const wanted = district.value;
    const items = await listNeighborhoods(city.value, wanted).catch(() => []);
    if (district.value === wanted) fill(neighborhood, "Bütün mahalleler", labeled(items, "neighborhood"));
  });
  neighborhood.addEventListener("change", () => onChange(place()));
  listCities()
    .then((items) => fill(city, "Bütün iller", labeled(items, "city")))
    .catch(() => {});

  return {
    place,
    nodes: [field(`${prefix}-city`, "İl", city), field(`${prefix}-district`, "İlçe", district), field(`${prefix}-neighborhood`, "Mahalle", neighborhood)],
  };
}

/**
 * Formlar için konum seçimi: il ve ilçe listeden seçilir, mahalle yazılır (bilinenler önerilir).
 * Alan kimlikleri `${prefix}-city`, `${prefix}-district`, `${prefix}-neighborhood` olur.
 * @param {string} prefix
 * @param {{ value?: { city?: string, district?: string, neighborhood?: string }, onChange?: (place: { city: string, district: string, neighborhood: string }) => void }} [opts]
 */
export function createPlacePicker(prefix, { value = {}, onChange = () => {} } = {}) {
  const current = { city: value.city || "", district: value.district || "", neighborhood: value.neighborhood || "" };
  const city = select([["", "İl seç"]]);
  const district = select([["", "İlçe seç"]]);
  const neighborhood = input({ maxlength: 60, autocomplete: "off", list: `${prefix}-neighborhoods` });
  const known = createEl("datalist", { attrs: { id: `${prefix}-neighborhoods` } });

  /** Listeyi doldurur; kayıtlı değer listede yoksa kaybolmasın diye başa eklenir. */
  const show = (el, placeholder, options, chosen) => {
    const missing = chosen && !options.some(([name]) => name === chosen);
    fill(el, placeholder, missing ? [[chosen, chosen], ...options] : options);
    el.value = chosen;
  };
  async function loadDistricts() {
    const wanted = current.city;
    show(district, "İlçe seç", [], current.district);
    if (!wanted) return;
    const items = await listDistricts(wanted).catch(() => []);
    if (current.city === wanted) show(district, "İlçe seç", plain(items, "district"), current.district);
  }
  async function loadNeighborhoods() {
    const { city: inCity, district: wanted } = current;
    known.replaceChildren();
    if (!inCity || !wanted) return;
    const items = await listNeighborhoods(inCity, wanted).catch(() => []);
    if (current.city !== inCity || current.district !== wanted) return;
    known.replaceChildren(...items.map((i) => createEl("option", { attrs: { value: nameOf(i, "neighborhood") } })));
  }

  city.addEventListener("change", () => {
    Object.assign(current, { city: city.value, district: "", neighborhood: "" });
    neighborhood.value = "";
    onChange({ ...current });
    loadDistricts();
    loadNeighborhoods();
  });
  district.addEventListener("change", () => {
    Object.assign(current, { district: district.value, neighborhood: "" });
    neighborhood.value = "";
    onChange({ ...current });
    loadNeighborhoods();
  });
  neighborhood.addEventListener("input", () => {
    current.neighborhood = neighborhood.value;
    onChange({ ...current });
  });

  async function setPlace(next) {
    Object.assign(current, next);
    neighborhood.value = current.neighborhood;
    const cities = await listCities().catch(() => []);
    show(city, "İl seç", plain(cities, "city"), current.city);
    await Promise.all([loadDistricts(), loadNeighborhoods()]);
  }
  setPlace(current);

  return {
    place: () => ({ ...current, neighborhood: current.neighborhood.trim() }),
    setPlace,
    nodes: [
      field(`${prefix}-city`, "İl", city),
      field(`${prefix}-district`, "İlçe", district),
      createEl("div", { children: [field(`${prefix}-neighborhood`, "Mahalle", neighborhood), known] }),
    ],
  };
}
