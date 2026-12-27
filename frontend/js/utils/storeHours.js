/**
 * Pazarist Çalışma Saatleri: dükkân şu anda (ya da seçilen saatte) açık mı?
 * Saatler Türkiye saatidir; ziyaretçinin bulunduğu yer sonucu değiştirmez.
 */
const DAY_SHORT = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"];
const DAY_INDEX = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 };

/** Türkiye'de haftanın günü (0 = Pazartesi) ve gece yarısından beri geçen dakika. */
export function turkeyNow(date = new Date()) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-GB", {
      timeZone: "Europe/Istanbul",
      weekday: "short",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(date)
      .map((p) => [p.type, p.value])
  );
  return { day: DAY_INDEX[parts.weekday], minutes: Number(parts.hour) * 60 + Number(parts.minute) };
}

const toMinutes = (hhmm) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3, 5));

/**
 * @param {{ opens_at?: string | null, closes_at?: string | null, open_days?: string | null }} store
 * @param {{ day: number, minutes: number }} [at]
 * @returns {{ known: boolean, open: boolean, label: string }}
 */
export function storeOpenState(store, at = turkeyNow()) {
  if (!store?.opens_at || !store?.closes_at) return { known: false, open: true, label: "" };
  const days = store.open_days || "1111111";
  const opens = toMinutes(store.opens_at);
  const closes = toMinutes(store.closes_at);
  const worksOn = (day) => days[(day + 7) % 7] === "1";

  const open =
    closes > opens
      ? worksOn(at.day) && at.minutes >= opens && at.minutes < closes
      : (worksOn(at.day) && at.minutes >= opens) || (worksOn(at.day - 1) && at.minutes < closes);
  if (open) return { known: true, open, label: `Açık, ${store.closes_at} kapanır` };

  for (let ahead = 0; ahead <= 7; ahead += 1) {
    if (!worksOn(at.day + ahead) || (ahead === 0 && at.minutes >= opens)) continue;
    const when = ahead === 0 ? "" : ahead === 1 ? "yarın " : `${DAY_SHORT[(at.day + ahead) % 7]} `;
    return { known: true, open, label: `Kapalı, ${when}${store.opens_at} açılır` };
  }
  return { known: true, open, label: "Kapalı" };
}

/** "Pzt-Cmt 09:00-19:00" biçiminde özet; saat girilmemişse serbest metni döndürür. */
export function formatHours(store) {
  if (!store?.opens_at || !store?.closes_at) return store?.working_hours || "";
  const days = store.open_days || "1111111";
  const groups = [];
  for (let d = 0; d < 7; d += 1) {
    if (days[d] !== "1") continue;
    const last = groups.at(-1);
    if (last && last[1] === d - 1) last[1] = d;
    else groups.push([d, d]);
  }
  const text =
    days === "1111111"
      ? "Her gün"
      : groups.map(([a, b]) => (a === b ? DAY_SHORT[a] : `${DAY_SHORT[a]}-${DAY_SHORT[b]}`)).join(", ");
  return `${text} ${store.opens_at}-${store.closes_at}`;
}
