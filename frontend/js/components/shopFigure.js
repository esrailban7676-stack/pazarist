/**
 * Pazarist Dükkân Figürü — her esnaf için çizilen sevimli dükkân (inline SVG, XSS-güvenli).
 *
 * Kullanıcı metni (dükkân adı) yalnızca textContent ile yazılır.
 */
import { themeForCategory } from "../utils/storeThemes.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const INK = "#2A174F";
let figureCounter = 0;
/** Kapalı dükkânın çatı figürü uyur: çizim sırasında gözler kapalı çizilir. */
let asleep = false;

function s(tag, attrs = {}, children = []) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [key, val] of Object.entries(attrs)) el.setAttribute(key, String(val));
  for (const child of children) if (child) el.appendChild(child);
  return el;
}
const rect = (x, y, width, height, rx, fill, extra = {}) =>
  s("rect", { x, y, width, height, rx, fill, ...extra });
const circle = (cx, cy, r, fill, extra = {}) => s("circle", { cx, cy, r, fill, ...extra });
const path = (d, fill, extra = {}) => s("path", { d, fill, ...extra });
const line = (d, stroke, width, extra = {}) =>
  path(d, "none", { stroke, "stroke-width": width, "stroke-linecap": "round", "stroke-linejoin": "round", ...extra });
const shine = (d, width = 5) => line(d, "#ffffff", width, { "stroke-opacity": 0.55 });

/** Bir çift göz; figür uyuyorsa kapalı göz kapakları. */
function eyes(dx, y, radius, color = INK) {
  if (asleep) {
    const lid = (x) => line(`M${x - 4} ${y}Q${x} ${y + 4} ${x + 4} ${y}`, color, 2.4);
    return [lid(-dx), lid(dx)];
  }
  return [-dx, dx].flatMap((x) => [
    circle(x, y, radius, color),
    circle(x + 1, y - radius * 0.38, radius * 0.32, "#ffffff"),
  ]);
}

/** Gülümseyen yüz: iki göz, gülücük ve pembe yanaklar. */
function face(x, y, k = 1, color = INK) {
  return s("g", { transform: `translate(${x} ${y}) scale(${k})` }, [
    ...eyes(10, 0, 3.2, color),
    line("M-5 5Q0 10.5 5 5", color, 2.4),
    s("ellipse", { cx: -17, cy: 6, rx: 4, ry: 2.6, fill: "#FF6B8B", "fill-opacity": 0.6 }),
    s("ellipse", { cx: 17, cy: 6, rx: 4, ry: 2.6, fill: "#FF6B8B", "fill-opacity": 0.6 }),
  ]);
}

/** Ürün çizimleri (productFigure.js) aynı fırçaları kullanır. */
export const brush = Object.freeze({ s, rect, circle, path, line, shine, face });

/* Çatı figürleri: (0,0) taban ortası, yukarı doğru çizilir (yaklaşık 90 birim genişlik). */
const FIGURES = {
  books: () => [
    rect(-46, -26, 92, 26, 7, "#2F7BFF"), rect(34, -22, 12, 18, 3, "#ffffff"),
    rect(-38, -48, 80, 22, 6, "#FFC928"), rect(32, -45, 10, 16, 3, "#ffffff"),
    s("g", { transform: "translate(0 7)" }, [
    path("M0-54C-12-64-28-66-42-62V-84C-28-88-12-86 0-76 12-86 28-88 42-84V-62C28-66 12-64 0-54Z", "#FF5D7A"),
    path("M0-58C-11-67-25-69-37-66V-86C-25-89-10-87 0-78 10-87 25-89 37-86V-66C25-69 11-67 0-58Z", "#ffffff"),
    line("M0-77V-59", "#D5DBEE", 2), line("M-29-78Q-18-79-9-73M-29-71Q-18-72-9-66M29-78Q18-79 9-73M29-71Q18-72 9-66", "#B9C4E6", 2.4),
    ]),
    face(-6, -15, 0.95, "#ffffff"), shine("M-30-41H-12", 4),
  ],
  teapot: () => [
    line("M34-44C58-54 60-14 32-16", "#00857F", 9),
    path("M-30-24C-50-26-46-54-62-58L-52-64C-36-58-40-42-26-42Z", "#00A39D"),
    s("ellipse", { cx: 0, cy: -32, rx: 39, ry: 32, fill: "#19C9C2" }),
    path("M-37-22C-32-8-18 0 0 0S32-8 37-22C20-12-20-12-37-22Z", "#00A39D"),
    path("M-24-57C-18-72 18-72 24-57Z", "#FF7A59"), circle(0, -73, 6.5, "#FFC928"),
    shine("M-27-42Q-24-50-16-54"), face(0, -34, 1.1),
  ],
  yarn: () => [
    line("M-32-4L30-86M32-4L-30-86", "#E8B36B", 6), circle(31, -87, 6, "#7A4DFF"), circle(-31, -87, 6, "#FFC928"),
    circle(0, -36, 37, "#FF6BA6"),
    line("M-34-46C-16-66 14-70 28-58M-37-33C-20-54 22-58 35-46M-20-6C-2-2 24-12 35-30M-31-16C-22-10-14-6-4-4", "#E23B7E", 3.4),
    line("M30-12C48-2 50 0 64-2", "#FF6BA6", 5), face(0, -32, 1.15), shine("M-24-54Q-18-62-10-65"),
  ],
  toolbox: () => [
    line("M-24-46V-60Q-24-68-16-68H16Q24-68 24-60V-46", "#5B6785", 8),
    s("g", { transform: "translate(-22 -46) rotate(-14)" }, [rect(-4, -34, 8, 38, 3, "#E8B36B"), rect(-15, -44, 30, 14, 5, "#8794B5")]),
    s("g", { transform: "translate(24 -44) rotate(12)" }, [rect(-3, -28, 6, 30, 2, "#C9D2E8"), rect(-6, -46, 12, 22, 5, "#FF4F6B")]),
    rect(-48, -50, 96, 50, 10, "#FF8B2E"), rect(-48, -50, 96, 14, 8, "#E8650A"),
    rect(-9, -43, 18, 13, 4, "#FFD45C"), face(0, -20, 1.05), shine("M-39-28V-18", 4),
  ],
  honey: () => [
    path("M26-66C28-88 48-92 60-86 56-70 42-62 28-64Z", "#35B44A"), line("M29-67Q42-74 52-81", "#17843A", 2.4),
    rect(-35, -62, 70, 62, 18, "#FFB81C"), rect(-39, -78, 78, 19, 8, "#A35A1B"), rect(-39, -78, 78, 8, 4, "#BE7431"),
    path("M-35-56H35V-46C35-38 25-38 25-46 25-36 13-34 13-44 13-28 0-28 0-42 0-36-12-36-12-44-12-34-24-36-24-46-24-40-35-40-35-46Z", "#FF9400"),
    rect(-26, -34, 52, 27, 10, "#FFF6DC"), face(0, -23, 0.95), shine("M-28-38V-20", 4),
  ],
  bag: () => [
    line("M-20-50C-20-92 20-92 20-50", "#5B25D6", 8),
    path("M-34-56H34Q40-56 41-50L47-8Q48 0 40 0H-40Q-48 0-47-8L-41-50Q-40-56-34-56Z", "#9C6BFF"),
    path("M-40-52Q-39-56-34-56H34Q39-56 40-52L41-44Q0-28-41-44Z", "#7A3FF2"),
    circle(0, -39, 6, "#FFC928"), face(0, -20, 1.1), shine("M-37-32L-39-18", 4),
    path("M31-58C22-66 22-74 29-72 32-80 39-74 36-69 44-68 41-59 31-58Z", "#FF5D8F"),
  ],
  robot: () => [
    line("M0-62V-78", "#1E2F9B", 5), circle(0, -82, 7, "#FF5D7A"),
    rect(-52, -42, 12, 24, 5, "#19C7F0"), rect(40, -42, 12, 24, 5, "#19C7F0"),
    rect(-43, -62, 86, 62, 18, "#5D77FF"), rect(-33, -52, 66, 40, 12, "#E9F7FF"),
    face(0, -35, 1.2), circle(-14, -6, 2.6, "#FFC928"), circle(0, -6, 2.6, "#FF5D7A"), circle(14, -6, 2.6, "#5BE3A0"),
    shine("M-36-54H-24", 3.5),
  ],
  teddy: () => [
    circle(-28, -60, 14, "#B8743A"), circle(28, -60, 14, "#B8743A"), circle(-28, -60, 7.5, "#FFC7A0"), circle(28, -60, 7.5, "#FFC7A0"),
    s("ellipse", { cx: 0, cy: -36, rx: 40, ry: 35, fill: "#D08B4C" }),
    s("ellipse", { cx: 0, cy: -25, rx: 20, ry: 15, fill: "#FFE3C4" }),
    ...eyes(15, -42, 4),
    s("ellipse", { cx: 0, cy: -31, rx: 6, ry: 4.4, fill: INK }), line("M-6-22Q0-16 6-22", INK, 2.5),
    s("ellipse", { cx: -27, cy: -30, rx: 5, ry: 3.4, fill: "#FF6B6B", "fill-opacity": 0.6 }),
    s("ellipse", { cx: 27, cy: -30, rx: 5, ry: 3.4, fill: "#FF6B6B", "fill-opacity": 0.6 }),
    path("M0-3L-18-12V7Z", "#F23D4F"), path("M0-3L18-12V7Z", "#F23D4F"), circle(0, -3, 5, "#FFC928"),
  ],
  gift: () => [
    rect(-38, -48, 76, 48, 9, "#FF8A6B"), rect(-44, -60, 88, 18, 7, "#FF6B4A"), rect(-8, -60, 16, 60, 0, "#FFD45C"),
    path("M0-60C-30-62-30-88-12-84-4-82 0-70 0-60 0-70 4-82 12-84 30-88 30-62 0-60Z", "#FFC928"),
    face(0, -23, 1.15), shine("M-30-34V-20", 4),
  ],
};

/** Zeminde gölgesiyle tek bir çizim; ölçüsü kategori düğmesi ve ürün kartıyla aynıdır. */
export function frameFigure(shapes, slug) {
  return s("svg", { viewBox: "0 0 140 116", "aria-hidden": "true", focusable: "false" }, [
    s("ellipse", { cx: 70, cy: 105, rx: 46, ry: 6, fill: themeForCategory(slug).dark, "fill-opacity": 0.18 }),
    s("g", { transform: "translate(70 104)" }, shapes),
  ]);
}

/** Yalnızca kategori figürü (kategori düğmeleri ve çizimi olmayan ürünler için). */
export function createFigureIcon(slug) {
  return frameFigure(FIGURES[themeForCategory(slug).figure](), slug);
}

/** Tabela metnini en çok iki satıra böler, sığmayanı "…" ile kısaltır. */
function signLines(name) {
  const text = String(name || "Dükkân").trim().replace(/\s+/g, " ");
  if (text.length <= 15) return [text];
  const cut = (t) => (t.length > 18 ? `${t.slice(0, 17).trimEnd()}…` : t);
  const words = text.split(" ");
  let first = words.shift();
  while (words.length && first.length + words[0].length + 1 <= Math.max(12, text.length / 2 + 1)) {
    first += ` ${words.shift()}`;
  }
  return words.length ? [cut(first), cut(words.join(" "))] : [cut(first)];
}

function awning(theme, id) {
  const count = 7;
  const left = 30;
  const width = 180 / count;
  const stripes = [];
  for (let i = 0; i < count; i += 1) {
    const x0 = 42 + (156 / count) * i;
    const x1 = 42 + (156 / count) * (i + 1);
    const b0 = left + width * i;
    const b1 = b0 + width;
    const r = width / 2;
    stripes.push(
      path(`M${x0} 146H${x1}L${b1} 178A${r} ${r} 0 0 1 ${b0} 178Z`, i % 2 ? "#ffffff" : theme.main)
    );
  }
  return s("g", {}, [
    path("M48 180H194V200Q120 208 48 200Z", theme.dark, { "fill-opacity": 0.16 }),
    ...stripes,
    path("M42 146H198L210 178H30Z", `url(#${id}-fold)`),
    rect(38, 140, 164, 10, 5, theme.dark),
  ]);
}

function flowerPot(x) {
  return s("g", { transform: `translate(${x} 262)` }, [
    circle(-8, -27, 10, "#2FA84F"), circle(7, -30, 12, "#3CC463"), circle(0, -20, 10, "#2FA84F"),
    circle(-9, -31, 4, "#FF5D8F"), circle(8, -36, 4, "#FFC928"), circle(4, -24, 3.6, "#ffffff"),
    path("M-13-16H13L9 0H-9Z", "#F0784A"), rect(-15, -19, 30, 7, 3, "#D95F31"),
  ]);
}

/**
 * Sevimli dükkân figürü üretir.
 * @param {{ name?: string, categorySlug?: string, decorative?: boolean, empty?: boolean, open?: boolean }} opts
 *   open: false ise kepenk iner, ışık söner, çatıdaki figür uyur
 *   empty: henüz açılmamış dükkân (kesik çizgili taslak)
 */
export function createShopFigure({ name, categorySlug = "", decorative = false, empty = false, open = true } = {}) {
  figureCounter += 1;
  const id = `shop-${figureCounter}`;
  const theme = themeForCategory(categorySlug);
  const a11y = decorative
    ? { "aria-hidden": "true" }
    : { role: "img", "aria-label": `${name || "Dükkân"} dükkânının çizimi` };
  const root = { class: "shop-figure", viewBox: "0 -16 240 296", focusable: "false", ...a11y };

  const lines = signLines(name);
  const longest = Math.max(...lines.map((l) => l.length));
  const size = lines.length > 1 ? Math.min(13.5, 190 / longest) : Math.min(19, 205 / longest);
  const sign = (fill) =>
    s("text", { "text-anchor": "middle", fill, "font-size": size.toFixed(1), "font-weight": 800 },
      lines.map((text, i) => {
        const t = s("tspan", { x: 120, y: lines.length > 1 ? 119 + i * 14.5 : 126.5 + (size - 15) * 0.3 });
        t.textContent = text;
        return t;
      }));

  if (empty) {
    const dash = { stroke: "#ffffff", "stroke-width": 4, "stroke-dasharray": "10 9", "stroke-linecap": "round", "stroke-linejoin": "round" };
    return s("svg", root, [
      s("ellipse", { cx: 122, cy: 264, rx: 104, ry: 11, fill: "#000000", "fill-opacity": 0.22 }),
      rect(44, 92, 152, 170, 16, "#ffffff", { "fill-opacity": 0.1, ...dash }),
      path("M42 146H198L210 178A12.8 12.8 0 0 1 184.300 178 12.8 12.8 0 0 1 158.600 178 12.8 12.8 0 0 1 132.900 178 12.8 12.8 0 0 1 107.100 178 12.8 12.8 0 0 1 81.400 178 12.8 12.8 0 0 1 55.700 178 12.8 12.8 0 0 1 30 178Z", "#ffffff", { "fill-opacity": 0.16, ...dash }),
      rect(58, 206, 70, 38, 8, "none", dash), path("M144 262V220A18 18 0 0 1 180 220V262", "none", dash),
      s("g", { class: "shop-topper" }, [circle(120, 52, 30, "#FFD23F"), line("M120 38V66M106 52H134", INK, 7)]),
      rect(54, 102, 132, 38, 10, "#FFD23F"), sign(INK),
    ]);
  }

  const windowGoods = [
    circle(74, 232, 9, theme.pop), rect(87, 220, 13, 21, 4, theme.main), circle(93.5, 218, 5, theme.dark),
    rect(105, 226, 16, 15, 4, "#FFC928"), rect(108, 219, 10, 8, 3, "#ffffff"),
  ];

  asleep = !open;
  const topper = FIGURES[theme.figure]();
  asleep = false;
  const shutter = open
    ? []
    : [
        rect(59, 195, 70, 48, 7, "#8C86A3"),
        ...[203, 211, 219, 227, 235].map((y) => line(`M62 ${y}H126`, "#6E6887", 2.4)),
        rect(86, 236, 16, 5, 2.5, "#4B4562"),
      ];

  return s("svg", root, [
    s("defs", {}, [
      s("linearGradient", { id: `${id}-wall`, x1: 0, y1: 0, x2: 1, y2: 1 }, [
        s("stop", { offset: "0", "stop-color": "#ffffff" }), s("stop", { offset: "0.65", "stop-color": theme.wall }),
      ]),
      s("linearGradient", { id: `${id}-fold`, x1: 0, y1: 0, x2: 0, y2: 1 }, [
        s("stop", { offset: "0", "stop-color": theme.dark, "stop-opacity": 0.28 }),
        s("stop", { offset: "0.55", "stop-color": theme.dark, "stop-opacity": 0 }),
      ]),
      s("linearGradient", { id: `${id}-glass`, x1: 0, y1: 0, x2: 0, y2: 1 }, [
        s("stop", { offset: "0", "stop-color": "#8FDCFF" }), s("stop", { offset: "1", "stop-color": "#E8F9FF" }),
      ]),
    ]),
    s("ellipse", { cx: 126, cy: 264, rx: 108, ry: 11, fill: INK, "fill-opacity": 0.16 }),
    // Yan yüz ve gövde
    rect(60, 92, 146, 170, 16, theme.dark),
    rect(44, 92, 152, 170, 16, `url(#${id}-wall)`),
    // Çatı figürü ve çatı
    s("g", { class: "shop-topper" }, [s("g", { transform: "translate(120 86)" }, topper)]),
    rect(46, 84, 162, 19, 9.5, theme.dark), rect(34, 82, 166, 19, 9.5, theme.main), shine("M46 88H92", 4),
    // Tabela
    rect(54, 104, 132, 36, 10, theme.dark), sign("#ffffff"),
    // Vitrin
    rect(56, 192, 76, 54, 10, "#ffffff"), rect(61, 197, 66, 44, 6, `url(#${id}-glass)`), ...windowGoods,
    path("M66 197H80L64 224H61V205Z", "#ffffff", { "fill-opacity": 0.55 }), ...shutter, rect(52, 241, 84, 11, 5, theme.main),
    // Kapı
    path("M142 262V214A20 20 0 0 1 182 214V262Z", "#ffffff"), path("M146 262V215A16 16 0 0 1 178 215V262Z", theme.pop),
    path("M151 232V216A11 11 0 0 1 173 216V232Z", open ? `url(#${id}-glass)` : "#4B4562"), circle(172, 243, 2.8, "#ffffff"),
    rect(136, 258, 52, 8, 4, "#ffffff"),
    awning(theme, id),
    s("g", { class: "shop-open" }, [line("M155 208L162 201 169 208", INK, 1.6), rect(open ? 149 : 145, 207, open ? 26 : 34, 12, 3.5, open ? "#ffffff" : "#FFD9DE"),
      (() => { const t = s("text", { x: 162, y: 216, "text-anchor": "middle", "font-size": open ? 8 : 7.4, "font-weight": 800, fill: INK }); t.textContent = open ? "AÇIK" : "KAPALI"; return t; })()]),
    flowerPot(32),
  ]);
}
