/** Son seçilen mahalleyi bu tarayıcıda hatırlar (yalnızca kolaylık; depolama kapalıysa yok sayılır). */
const KEY = "pazarist-mahalle";

export function getSavedPlace() {
  try {
    const place = JSON.parse(localStorage.getItem(KEY));
    return place && place.city && place.district && place.neighborhood ? place : null;
  } catch {
    return null;
  }
}

export function savePlace({ city, district, neighborhood }) {
  try {
    localStorage.setItem(KEY, JSON.stringify({ city, district, neighborhood }));
  } catch {
    // Özel gezinme modunda sessizce geç
  }
}
