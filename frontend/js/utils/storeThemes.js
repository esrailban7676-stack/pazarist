/**
 * Pazarist Dükkân Temaları — kategori → renk ve figür eşlemesi (tek kaynak).
 *
 * main: tente ve çatı, dark: gölge ve tabela, wall: duvar, soft: kart zemini, pop: kapı ve vurgu
 */
export const STORE_THEMES = Object.freeze({
  "kirtasiye-ve-kitap": {
    figure: "books", label: "Kırtasiye", main: "#2F7BFF", dark: "#1446A8", wall: "#D9E8FF", soft: "#DCEAFF", pop: "#FFC928",
  },
  "zuccaciye-ve-ev-esyasi": {
    figure: "teapot", label: "Züccaciye", main: "#00B3AE", dark: "#00615F", wall: "#D2F6F2", soft: "#CFF5F0", pop: "#FF7A59",
  },
  "tuhafiye-ve-tekstil": {
    figure: "yarn", label: "Tuhafiye", main: "#FF4F93", dark: "#A3144F", wall: "#FFE0EC", soft: "#FFDDEA", pop: "#7A4DFF",
  },
  "hirdavat-ve-nalbur": {
    figure: "toolbox", label: "Nalbur", main: "#FF7A1A", dark: "#9A3D00", wall: "#FFE6D0", soft: "#FFE3CB", pop: "#2F7BFF",
  },
  "aktar-ve-dogal-urunler": {
    figure: "honey", label: "Aktar", main: "#35B44A", dark: "#17652A", wall: "#DDF6DC", soft: "#D9F5D8", pop: "#FFB300",
  },
  "butik-ve-aksesuar": {
    figure: "bag", label: "Butik", main: "#8A54FF", dark: "#4B1FB0", wall: "#E9DEFF", soft: "#E7DCFF", pop: "#FF5D8F",
  },
  "elektronik-ve-aksesuar": {
    figure: "robot", label: "Elektronik", main: "#3D5AF1", dark: "#1E2F9B", wall: "#DCE1FF", soft: "#DADFFF", pop: "#19C7F0",
  },
  "oyuncak-ve-hobi": {
    figure: "teddy", label: "Oyuncakçı", main: "#F23D4F", dark: "#98142A", wall: "#FFEFC2", soft: "#FFEDB8", pop: "#00A9C7",
  },
});

export const DEFAULT_THEME = Object.freeze({
  figure: "gift", label: "Dükkân", main: "#FF6B4A", dark: "#9C2B12", wall: "#FFE5DD", soft: "#FFE2D9", pop: "#00A79D",
});

/** Dükkân adı ve sloganındaki kelimelerden konu tahmini (ürünü olmayan dükkânlar için). */
const KEYWORDS = Object.freeze([
  ["kirtasiye-ve-kitap", ["kırtasiye", "kitap", "sahaf", "defter", "kalem"]],
  ["zuccaciye-ve-ev-esyasi", ["züccaciye", "bakır", "porselen", "cam", "seramik", "mutfak", "çeyiz"]],
  ["tuhafiye-ve-tekstil", ["tuhafiye", "kumaş", "iplik", "yün", "örgü", "terzi", "nakış"]],
  ["hirdavat-ve-nalbur", ["nalbur", "hırdavat", "boya", "anahtar"]],
  ["aktar-ve-dogal-urunler", ["aktar", "baharat", "bal", "bitki", "doğal", "kuruyemiş", "zeytin"]],
  ["butik-ve-aksesuar", ["butik", "giyim", "çanta", "takı", "moda evi", "ayakkabı"]],
  ["elektronik-ve-aksesuar", ["elektronik", "telefon", "bilgisayar", "elektrik"]],
  ["oyuncak-ve-hobi", ["oyuncak", "hobi", "maket"]],
]);

export function themeForCategory(slug) {
  return STORE_THEMES[slug] || DEFAULT_THEME;
}

/**
 * Dükkânın kategori slug'ını bulur: önce API alanı, sonra ürünlerinin kategorisi, sonra adı.
 * @param {Record<string, any>} store
 * @param {string | undefined} productCategorySlug
 */
export function resolveStoreCategory(store, productCategorySlug) {
  const fromApi = store?.primary_category?.slug || store?.scorecard?.primary_category?.slug;
  if (fromApi && STORE_THEMES[fromApi]) return fromApi;
  if (productCategorySlug && STORE_THEMES[productCategorySlug]) return productCategorySlug;

  const words = `${store?.name || ""} ${store?.tagline || ""}`
    .toLocaleLowerCase("tr-TR")
    .split(/[^\p{L}]+/u);
  for (const [slug, keys] of KEYWORDS) {
    if (keys.some((key) => words.some((w) => (key.length <= 3 ? w === key : w.startsWith(key))))) {
      return slug;
    }
  }
  return "";
}
