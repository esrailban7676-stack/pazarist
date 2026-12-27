/**
 * Pazarist Ürün Çizimleri: fotoğrafı olmayan ürün, adından anlaşılan kendi çizimiyle görünür.
 *
 * "Bakır tepsi" tepsi, "Çizgili defter" defter olur. Ad hiçbir çizime uymazsa kategori figürü kalır.
 */
import { brush, createFigureIcon, frameFigure } from "./shopFigure.js";

const { s, rect, circle, path, line, shine, face } = brush;
const ellipse = (cx, cy, rx, ry, fill, extra = {}) => s("ellipse", { cx, cy, rx, ry, fill, ...extra });
const move = (x, y, angle, children, k = 1) =>
  s("g", { transform: `translate(${x} ${y}) rotate(${angle}) scale(${k})` }, children);

const COPPER = "#E07B45";
const COPPER_DARK = "#B4532A";
const COPPER_LIGHT = "#F6A877";
const SILVER = "#C3CDE2";
const SILVER_DARK = "#8492B4";
const WOOD = "#D9985A";
const WOOD_DARK = "#A8672F";
const GOLD = "#FFC928";
const INK = "#2A174F";

/** Aynı türden ürünler (üç ayrı defter gibi) birbirine benzemesin diye addan renk seçer. */
const COVERS = [["#2F7BFF", "#1446A8"], ["#FF5D7A", "#B8264A"], ["#1FB573", "#0C7A4A"], ["#8A54FF", "#4B1FB0"], ["#FF8B2E", "#B9550A"]];
function coverOf(name) {
  let sum = 0;
  for (const ch of name) sum += ch.codePointAt(0);
  return COVERS[sum % COVERS.length];
}

function jar(content, lid, label, badge) {
  return [
    rect(-32, -68, 64, 68, 15, content), rect(-36, -84, 72, 20, 8, lid), shine("M-28-80H-8", 4),
    rect(-25, -46, 50, 36, 9, label), badge, face(0, -26, 0.95), shine("M-26-58V-50", 4),
  ];
}
function pendant(chain, drop) {
  return [
    line("M-34-92C-34-52-14-42 0-40 14-42 34-52 34-92", chain, 4.5, { "stroke-dasharray": "1 7" }),
    line("M-34-92C-34-52-14-42 0-40 14-42 34-52 34-92", chain, 1.8), circle(0, -40, 4.5, chain), ...drop,
  ];
}

const ART = {
  cezve: () => [
    line("M28-46L62-68", WOOD_DARK, 10), line("M38-52.500L60-67", WOOD, 5),
    path("M-26-62H26L34-10Q34 0 24 0H-24Q-34 0-34-10Z", COPPER), path("M-32-24L-34-10Q-34 0-24 0H24Q34 0 34-10L32-24Q0-10-32-24Z", COPPER_DARK),
    path("M-34-70L-24-60H26Q30-66 26-70Z", COPPER_LIGHT), ellipse(0, -67, 22, 5, "#6B3A22"), ellipse(-4, -68, 12, 2.6, "#C99B73"),
    face(0, -33, 1.1), shine("M-22-54L-25-40"),
  ],
  tepsi: () => [
    circle(0, -44, 44, COPPER_DARK), circle(0, -45, 40, COPPER), circle(0, -45, 31, COPPER_LIGHT), circle(0, -45, 28.5, COPPER),
    ...[0, 45, 90, 135, 180, 225, 270, 315].map((a) => move(0, -45, a, [ellipse(0, -35.5, 4, 2.4, "#FFE0C7")])),
    face(0, -45, 1.2), shine("M-22-60Q-16-68-8-70"),
  ],
  sahan: () => [
    line("M-44-26C-62-32-60-10-42-14M44-26C62-32 60-10 42-14", COPPER_DARK, 7),
    path("M-46-32H46C46-10 32 0 0 0S-46-10-46-32Z", COPPER), path("M-41-15C-32-4-18 0 0 0S32-4 41-15C16-6-16-6-41-15Z", COPPER_DARK),
    path("M-42-36C-40-66 40-66 42-36Z", COPPER_LIGHT), rect(-50, -39, 100, 10, 5, COPPER_DARK), circle(0, -64, 7, GOLD),
    face(0, -20, 0.95), shine("M-28-46Q-22-54-14-56"),
  ],
  tencere: () => [
    line("M-42-40H-56M42-40H56", "#5B6785", 9), rect(-42, -52, 84, 52, 14, "#6E86FF"), rect(-46, -60, 92, 12, 6, "#3D5AF1"),
    path("M-36-62C-30-78 30-78 36-62Z", "#9DB0FF"), circle(0, -77, 6, GOLD), face(0, -26, 1.1), shine("M-33-42V-26"),
  ],
  degirmen: () => [
    line("M0-86H34", "#8A6A1E", 5), circle(37, -90, 7, WOOD_DARK), line("M0-86V-74", "#8A6A1E", 6),
    path("M-22-66C-20-82 20-82 22-66Z", "#F2C14A"), rect(-24, -68, 48, 40, 7, "#E0A32A"), rect(-28, -34, 56, 34, 8, "#C98A17"),
    rect(-24, -50, 48, 5, 2, "#FFE08A"), rect(-24, -59, 48, 3.5, 1.7, "#FFE08A"), face(0, -18, 1), shine("M-17-64V-54", 4),
  ],
  lokumluk: () => [
    path("M-8-14H8L18 0H-18Z", COPPER_DARK), path("M-36-42H36C34-18 18-12 0-12S-34-18-36-42Z", COPPER), rect(-41, -48, 82, 10, 5, COPPER_DARK),
    path("M-34-48C-30-76 30-76 34-48Z", COPPER_LIGHT), path("M0-88L5-76H-5Z", GOLD), circle(0, -74, 5, GOLD),
    ...[-18, 0, 18].map((x) => circle(x, -57, 3, "#FFE0C7")), face(0, -29, 0.9),
  ],
  kase: () => [
    path("M-46-44H46C44-14 26-4 0-4S-44-14-46-44Z", "#F4FBFF"), path("M-40-26C-34-10-20-4 0-4S34-10 40-26C20-16-20-16-40-26Z", "#D4E6F5"),
    ellipse(0, -44, 46, 9, "#2B7BC9"), ellipse(0, -44, 39, 6, "#BFE3FF"), rect(-16, -6, 32, 6, 3, "#2B7BC9"),
    ...[-32, 32].map((x) => s("g", {}, [circle(x, -28, 4.5, "#2B7BC9"), circle(x, -28, 1.8, GOLD)])), face(0, -26, 1.05),
  ],
  surahi: () => [
    line("M24-66C52-68 50-26 28-24", "#1E5FA0", 8), path("M-20-84L-32-90 -22-74V-60C-40-48-40-4-20 0H20C40-4 40-48 22-60V-84Z", "#3F97E0"),
    path("M-34-22C-32-8-28-2-20 0H20C28-2 32-8 34-22C14-12-14-12-34-22Z", "#1E5FA0"), rect(-23, -62, 46, 5, 2.5, GOLD),
    face(0, -34, 1.1), circle(-22, -48, 2.6, "#ffffff"), circle(22, -48, 2.6, "#ffffff"), shine("M-13-78V-68", 4),
  ],
  tabak: () => [
    circle(0, -44, 44, "#D4E6F5"), circle(0, -45.5, 42, "#ffffff"), circle(0, -45.5, 27, "#E8F4FF"),
    ...[0, 60, 120, 180, 240, 300].map((a) => move(0, -45.5, a, [ellipse(-5, -34, 4, 2.4, "#2FA84F"), ellipse(5, -34, 4, 2.4, "#2FA84F"), circle(0, -35, 4, "#2B7BC9"), circle(0, -35, 1.5, GOLD)])),
    face(0, -46, 1.1),
  ],
  fincan: () => [
    line("M28-42C48-44 46-16 26-18", "#D7487A", 7), ellipse(0, -4, 42, 6, "#FFD0E0"), path("M-32-50H32L26-14Q24-6 14-6H-14Q-24-6-26-14Z", "#FF7FA8"),
    ellipse(0, -50, 32, 6, "#FFD0E0"), ellipse(0, -50, 26, 4, "#7A4526"), line("M-8-66Q-14-74-8-80T-8-92M8-66Q2-74 8-80T8-92", "#ffffff", 4), face(0, -28, 1),
  ],

  bal: () => jar("#FFB81C", "#A35A1B", "#FFF6DC", path("M0-60C-9-54-7-47 0-47S9-54 0-60Z", "#FF9400")),
  salca: () => jar("#E5342E", "#2FA84F", "#FFF1E6", path("M-9-56C-14-66 14-66 9-56 7-50-7-50-9-56Z", "#FF7A59")),
  baharat: () => [
    path("M-40-34H40L30-4Q28 0 22 0H-22Q-28 0-30-4Z", WOOD), path("M-40-34H40L38-27H-38Z", WOOD_DARK),
    path("M-36-34C-26-66-8-62-4-34Z", "#D9531E"), path("M-10-34C0-82 14-80 20-34Z", "#F2A516"), path("M12-34C18-60 30-58 36-34Z", "#7A9B2E"),
    face(0, -16, 0.95), line("M26-52L44-82", "#8A5A2B", 6), ellipse(24, -48, 8, 6, WOOD_DARK),
  ],
  ihlamur: () => [
    line("M-40-8C-20-40 10-64 40-78", "#7A5A2E", 5),
    ...[[-26, -30, -70], [-6, -50, -80], [18, -68, -60], [-14, -26, 60], [10, -48, 50], [30, -62, 60]].map(([x, y, a]) =>
      move(x, y, a, [path("M0 0C8-14 26-14 34 0 26 14 8 14 0 0Z", "#4DB656"), line("M4 0H28", "#2B8A3B", 2)], 0.8)),
    ...[[2, -20], [16, -14], [28, -26]].map(([x, y]) => s("g", {}, [line(`M${x} ${y}L${x - 2} ${y - 24}`, "#A8B95A", 2.4), ...[0, 72, 144, 216, 288].map((a) => move(x, y, a, [ellipse(0, -5, 3.4, 5, "#FFF0A8")])), circle(x, y, 3, "#F2A516")])),
  ],
  biber: () => [
    path("M-20-66C-52-54-52-8-34 0-22 2-22-12-20-24-16-40-6-52-20-66Z", "#C71F2D"), path("M10-70C-20-56-18-6 6 0 22 2 18-16 22-30 26-48 28-62 10-70Z", "#F2383F"),
    path("M34-58C22-46 26-10 42-4 52-4 48-18 50-28 52-42 48-54 34-58Z", "#E0262F"),
    line("M-20-66Q-18-78-26-84M10-70Q12-82 6-90M34-58Q38-68 34-76", "#2FA84F", 6), face(4, -36, 0.9), shine("M-34-46Q-38-36-38-26", 4),
  ],
  fistik: () => [
    path("M-38-60H38L32-6Q31 0 24 0H-24Q-31 0-32-6Z", "#F3E2BE"), path("M-34-26L-32-6Q-31 0-24 0H24Q31 0 32-6L34-26Q0-14-34-26Z", "#DCC48F"),
    ...[[-24, -62, -20], [-6, -70, 15], [14, -66, -10], [28, -60, 30], [4, -58, 60]].map(([x, y, a]) =>
      move(x, y, a, [ellipse(0, 0, 12, 8.5, "#D8B074"), path("M-8-1C0-7 8-5 11 1 4 6-4 5-8-1Z", "#7FB539")])),
    face(0, -32, 1.05),
  ],
  patlican: () => [
    line("M-54-72Q0-58 54-72", WOOD_DARK, 3.5),
    ...[[-34, -66, "#5B2A86"], [0, -62, "#7A3BAE"], [34, -66, "#5B2A86"]].map(([x, y, fill]) =>
      s("g", {}, [path(`M${x - 7} ${y + 8}C${x - 24} ${y + 40} ${x - 15} ${y + 62} ${x} ${y + 62}S${x + 24} ${y + 40} ${x + 7} ${y + 8}Z`, fill), path(`M${x - 11} ${y + 14}Q${x} ${y - 8} ${x + 11} ${y + 14}L${x + 4} ${y + 9} ${x} ${y + 18} ${x - 4} ${y + 9}Z`, "#3FA34D")])),
    face(0, -26, 0.85), shine("M-42-40V-28", 3.5),
  ],
  cay: () => [
    path("M-22-76H22C22-56 12-54 14-42 26-30 24-2 14 0H-14C-24-2-26-30-14-42-12-54-22-56-22-76Z", "#EAF6FF"),
    path("M-18-64H18C16-54 10-52 12-40 22-28 20-6 12-4H-12C-20-6-22-28-12-40-10-52-16-54-18-64Z", "#D9531E"), ellipse(0, -2, 38, 5, "#ffffff"), face(0, -22, 0.9),
    line("M-6-84Q-12-90-6-96M8-84Q2-90 8-96", "#ffffff", 3.5),
  ],

  defter: (name) => {
    const [main, dark] = coverOf(name);
    return [
      move(0, 0, -6, [
        rect(-34, -86, 70, 86, 8, dark), rect(-30, -84, 62, 80, 5, "#ffffff"), rect(-36, -88, 66, 86, 8, main), rect(-36, -88, 13, 86, 6, dark),
        rect(-14, -76, 36, 18, 5, "#ffffff"), line("M-8-70H16M-8-64H8", "#B9C4E6", 2.4), face(4, -34, 1.05),
        ...[-76, -60, -44, -28, -12].map((y) => line(`M-41 ${y}H-29`, SILVER, 4)),
      ]),
    ];
  },
  kalem: () => [
    move(-6, -6, 32, [
      path("M-9-20H9L0 6Z", GOLD), line("M0-12V4", INK, 1.8), rect(-10, -60, 20, 42, 5, "#2B3FAE"), rect(-12, -66, 24, 8, 3, GOLD),
      rect(-11, -106, 22, 42, 8, "#3D5AF1"), rect(8, -100, 5, 28, 2.5, GOLD), shine("M-5-98V-80", 3),
    ]),
    line("M-40-6C-30-16-24 2-14-6", "#3D5AF1", 4), path("M34-26C24-14 26-2 36-2S48-14 34-26Z", "#2B3FAE"), face(36, -11, 0.45, "#ffffff"),
  ],
  suluboya: () => [
    line("M22-44L52-92", WOOD, 7), path("M14-32L20-48 28-43Z", "#FF5D7A"),
    rect(-50, -44, 100, 44, 11, "#ffffff"), rect(-50, -14, 100, 14, 8, "#D5DBEE"),
    ...["#F23D4F", "#FF8B2E", "#FFC928", "#35B44A", "#2F7BFF", "#8A54FF"].map((fill, i) => ellipse(-36 + i * 14.4, -32, 6, 6.5, fill)), face(0, -13, 0.85),
  ],
  kitap: (name) => {
    const [main, dark] = coverOf(name);
    return [
      rect(-44, -20, 88, 20, 6, main), rect(32, -16, 12, 12, 2, "#ffffff"), rect(-38, -39, 80, 19, 6, GOLD), rect(31, -35.5, 11, 12, 2, "#ffffff"),
      move(-2, -39, -7, [rect(-26, -56, 54, 56, 6, dark), rect(-22, -54, 46, 52, 4, "#ffffff"), rect(-28, -58, 50, 56, 6, main), rect(-28, -58, 9, 56, 4, dark), face(2, -30, 0.95), line("M-10-47H12", "#ffffff", 3.5)]),
    ];
  },
  kartpostal: () => [
    move(-8, -8, -12, [rect(-40, -62, 80, 56, 5, "#ffffff"), rect(-35, -57, 70, 46, 3, "#8FDCFF"), circle(18, -44, 7, GOLD), path("M-35-26Q-18-46 0-28T35-30V-11H-35Z", "#35B44A")]),
    move(10, 0, 8, [rect(-40, -56, 80, 54, 5, "#FFF6E0"), line("M4-48V-10", "#D9C7A0", 2), line("M10-28H32M10-20H28", "#B9A47C", 2.6), rect(18, -49, 15, 17, 2, "#F23D4F"), circle(25.5, -41, 4, "#ffffff"), face(-18, -28, 0.9)]),
  ],
  ayrac: () => [
    ...[[-26, -10, "#FF5D7A", "#B8264A"], [0, 0, "#2F7BFF", "#1446A8"], [26, 10, "#1FB573", "#0C7A4A"]].map(([x, a, main, dark]) =>
      move(x, 0, a, [line("M0-78V-92", dark, 3), circle(0, -93, 4, GOLD), rect(-11, -82, 22, 82, 5, main), circle(0, -73, 3, "#ffffff"), path("M-11-14H11V-5Q11 0 6 0H-6Q-11 0-11-5Z", dark), line("M-5-60H5M-5-54H5", "#ffffff", 2.4)])),
    face(0, -34, 0.62, "#ffffff"),
  ],

  sis: () => [
    move(-4, 0, -24, [rect(-3.5, -86, 7, 86, 3, "#E8C57A"), circle(0, -88, 8, "#7A4DFF"), path("M-3.5-4H3.500L0 6Z", WOOD_DARK)]),
    move(4, 0, 24, [rect(-3.5, -86, 7, 86, 3, "#D9B062"), circle(0, -88, 8, "#FF5D8F"), path("M-3.5-4H3.500L0 6Z", WOOD_DARK)]),
    path("M-26-52Q0-42 26-52L22-18Q0-8-22-18Z", "#FF6BA6"), line("M-24-42Q0-32 24-42M-23-31Q0-21 23-31", "#E23B7E", 3), face(0, -26, 0.8),
  ],
  dugme: () => [
    circle(-24, -24, 24, WOOD_DARK), circle(-24, -26, 23, WOOD), circle(-24, -26, 16, "#E9B47C"),
    ...[[-29, -31], [-19, -31], [-29, -21], [-19, -21]].map(([x, y]) => circle(x, y, 2.8, WOOD_DARK)),
    circle(20, -45, 33, "#8E5524"), circle(20, -48, 32, "#C98548"), circle(20, -48, 24, "#E0A468"),
    face(20, -47, 1.1), circle(36, -9, 9, "#7A4DFF"), circle(34, -11, 1.6, "#ffffff"), circle(38, -11, 1.6, "#ffffff"), circle(34, -7, 1.6, "#ffffff"), circle(38, -7, 1.6, "#ffffff"),
  ],
  dantel: () => [
    ...Array.from({ length: 12 }, (_, i) => move(0, -45, i * 30, [circle(0, -37, 9, "#ffffff"), circle(0, -38, 3.6, "#FF9CC2")])),
    circle(0, -45, 37, "#ffffff"), ...Array.from({ length: 8 }, (_, i) => move(0, -45, i * 45, [ellipse(0, -26, 4.5, 7, "#FFC4DA")])),
    circle(0, -45, 17, "#FFE3EE"), face(0, -46, 0.8),
  ],
  iplik: () => [
    ...[[-28, "#FF5D7A", "#B8264A", 0.8], [28, "#35B44A", "#17652A", 0.8]].map(([x, main, dark, k]) =>
      move(x, 0, 0, [rect(-20, -62, 40, 10, 4, WOOD), rect(-15, -54, 30, 46, 3, main), line("M-14-42L14-48M-14-30L14-36M-14-18L14-24", dark, 2.4), rect(-20, -10, 40, 10, 4, WOOD_DARK)], k)),
    rect(-26, -80, 52, 12, 5, WOOD), rect(-20, -70, 40, 60, 4, "#7A4DFF"), line("M-19-58L19-64M-19-16L19-22", "#4B1FB0", 2.6), face(0, -39, 1, "#ffffff"), rect(-26, -12, 52, 12, 5, WOOD_DARK),
    line("M20-60C40-66 34-84 52-84", "#7A4DFF", 2.6),
  ],
  esarp: () => [
    path("M-30-84C-8-72 8-72 30-84L38-68C22-54-22-54-38-68Z", "#7A3FF2"), path("M-12-62L-34-4Q-22 2-8-4L6-56Z", "#A678FF"), path("M4-60L22-2Q34-2 42-10L18-62Z", "#8A54FF"),
    circle(2, -60, 11, "#5B25D6"), ...[[-20, -24], [-12, -42], [28, -20], [20, -40]].map(([x, y]) => s("g", {}, [circle(x, y, 4.5, "#FFC928"), circle(x, y, 1.8, "#FF5D8F")])),
    line("M-33-3V4M-26-1V6M-18-1V6M-10-3V4M24-1V6M31-2V5M39-7V0", "#5B25D6", 2.6), face(2, -61, 0.55, "#ffffff"),
  ],
  atki: () => [
    path("M-34-78H34Q40-78 40-70V-58Q40-50 34-50H-34Q-40-50-40-58V-70Q-40-78-34-78Z", "#E0633A"),
    rect(-28, -58, 26, 54, 5, "#C24A24"), rect(4, -58, 26, 44, 5, "#E0633A"), line("M-28-20H-2M-28-28H-2M4-30H30M4-38H30", "#FFD9A8", 4),
    line("M-24-2V5M-15-2V5M-6-2V5M8-12V-5M17-12V-5M26-12V-5", "#C24A24", 4), face(0, -65, 0.95), line("M-32-72V-56M32-72V-56", "#C24A24", 3),
  ],
  kasnak: () => [
    rect(-5, -94, 10, 12, 3, GOLD), circle(0, -43, 43, WOOD_DARK), circle(0, -44, 41, WOOD), circle(0, -44, 34, "#FFF9F0"),
    line("M-14-22C-10-34 8-36 14-22", "#35B44A", 3), ...[-20, 0, 20].map((x, i) => s("g", {}, [...[0, 72, 144, 216, 288].map((a) => move(x, i === 1 ? -64 : -58, a, [ellipse(0, -5, 3.2, 4.6, ["#FF5D8F", "#7A4DFF", "#FF8B2E"][i])])), circle(x, i === 1 ? -64 : -58, 2.8, GOLD)])),
    face(0, -39, 0.95),
  ],

  tornavida: () => [
    ...[[-26, -22, "#F23D4F", "#98142A"], [26, 22, "#2F7BFF", "#1446A8"], [0, 0, "#FFB300", "#B97400"]].map(([x, a, main, dark]) =>
      move(x * 0.35, 0, a, [rect(-3.5, -50, 7, 46, 2, SILVER_DARK), path("M-5-6H5L3 2H-3Z", SILVER), rect(-11, -94, 22, 46, 9, main), line("M-4-86V-58M4-86V-58", dark, 2.6), rect(-8, -52, 16, 7, 3, dark)])),
    face(0, -68, 0.5),
  ],
  kova: () => [
    line("M-34-56C-34-98 34-98 34-56", SILVER_DARK, 4), path("M-38-58H38L32-6Q31 0 24 0H-24Q-31 0-32-6Z", "#ffffff"), path("M-34-28L-32-6Q-31 0-24 0H24Q31 0 32-6L34-28Q0-18-34-28Z", "#D5DBEE"),
    ellipse(0, -58, 38, 8, SILVER_DARK), ellipse(0, -58, 32, 5.5, "#6EC6FF"), path("M-30-57V-38Q-30-32-25-32T-20-38V-46Q-20-50-16-50T-12-46V-55Z", "#6EC6FF"), face(4, -26, 1.05),
  ],
  musluk: () => [
    rect(-46, -62, 16, 40, 5, SILVER_DARK), path("M-32-54H10C34-54 38-38 38-22H20C20-32 16-36 8-36H-32Z", SILVER), rect(-10, -72, 12, 20, 3, SILVER_DARK), rect(-30, -84, 52, 14, 7, "#2F7BFF"),
    path("M29-18C20-6 22 0 29 0S38-6 29-18Z", "#19C7F0"), face(-8, -44, 0.65), shine("M-24-79H-8", 3.5),
  ],
  kapikolu: () => [
    rect(-34, -92, 34, 92, 13, "#4B5470"), rect(-30, -88, 26, 84, 10, "#66718F"), circle(-17, -80, 2.8, "#2B3147"), circle(-17, -11, 2.8, "#2B3147"),
    path("M-22-24A5 5 0 1 1-12-24L-10-14H-24Z", "#2B3147"), path("M-20-66H30Q50-66 50-50 50-44 44-44 38-44 38-50 38-52 32-52H-20Z", "#2F3650"), circle(-17, -58, 12, "#2F3650"), face(-17, -58, 0.5, "#ffffff"), shine("M-4-61H22", 3),
  ],
  cekic: () => [
    move(-4, 0, 24, [rect(-6, -76, 12, 78, 5, WOOD), rect(-7, -28, 14, 30, 6, "#F23D4F"), rect(-20, -92, 46, 24, 6, SILVER_DARK), rect(20, -95, 13, 30, 4, SILVER), path("M-18-91C-34-92-42-84-46-74-36-80-28-76-18-71Z", SILVER_DARK), face(3, -81, 0.65, "#ffffff")]),
  ],
  metre: () => [
    rect(20, -16, 40, 11, 2, "#FFE680"), line("M28-16V-10M35-16V-12M42-16V-10M49-16V-12", INK, 1.6), rect(56, -19, 5, 19, 2, SILVER_DARK),
    rect(-44, -76, 72, 74, 18, "#FF8B2E"), rect(-44, -20, 72, 18, 9, "#C95A08"), circle(-8, -45, 25, "#FFE3CB"), face(-8, -44, 1.1), shine("M-35-60V-44", 4),
  ],

  canta: () => [
    line("M-20-54C-20-98 20-98 20-54", "#C9A46C", 6), path("M-38-58H38L42-6Q42 0 36 0H-36Q-42 0-42-6Z", "#F7E7C8"), path("M-41-18L-42-6Q-42 0-36 0H36Q42 0 42-6L41-18Z", "#E2C795"),
    face(0, -32, 1.15), path("M22-48C16-56 24-62 28-55 32-62 40-56 34-48L28-42Z", "#FF5D8F"), line("M-34-52H34", "#E2C795", 2.4, { "stroke-dasharray": "5 5" }),
  ],
  kupe: (name) => {
    const stone = name.includes("lületaşı");
    return [-24, 24].flatMap((x) => [
      line(`M${x} -76C${x - 12} -90 ${x + 12} -96 ${x + 6} -78`, SILVER_DARK, 3), circle(x, -72, 4.5, SILVER),
      stone ? path(`M${x} -68C${x - 26} -36 ${x - 18} -10 ${x} -10S${x + 26} -36 ${x} -68Z`, "#FFFDF6", { stroke: "#D8CDB4", "stroke-width": 3 })
        : path(`M${x} -68C${x - 24} -46 ${x - 18} -18 ${x} -8 ${x + 18} -18 ${x + 24} -46 ${x} -68Z`, SILVER),
      stone ? null : line(`M${x} -62V-14M${x} -48L${x - 9} -54M${x} -48L${x + 9} -54M${x} -22L${x - 8} -28M${x} -22L${x + 8} -28`, SILVER_DARK, 2),
      face(x, -36, 0.62),
    ]);
  },
  kolye: (name) => name.includes("telkâri")
    ? pendant(SILVER_DARK, [
      ...[0, 60, 120, 180, 240, 300].map((a) => move(0, -20, a, [ellipse(0, -13, 6, 8, "none", { stroke: SILVER_DARK, "stroke-width": 2.6 }), circle(0, -13, 2.4, SILVER_DARK)])), circle(0, -20, 10, "#7A3FF2"), face(0, -21, 0.42, "#ffffff"),
    ])
    : pendant(SILVER_DARK, [path("M0-38C-18-16-14 0 0 0S18-16 0-38Z", "#FFFDF6", { stroke: "#D8CDB4", "stroke-width": 3 }), face(0, -15, 0.6)]),
  bileklik: () => [
    ellipse(0, -38, 46, 32, "none", { stroke: SILVER_DARK, "stroke-width": 13 }), ellipse(0, -39, 46, 32, "none", { stroke: "#E6ECF8", "stroke-width": 8 }),
    ...Array.from({ length: 14 }, (_, i) => circle(46 * Math.cos((i * Math.PI) / 7), -39 + 32 * Math.sin((i * Math.PI) / 7), 2.6, SILVER_DARK)), circle(0, -8, 14, "#7A3FF2"), circle(0, -8, 11, "#A678FF"), face(0, -9, 0.6),
  ],
  yuzuk: () => [
    circle(0, -31, 27, "none", { stroke: SILVER_DARK, "stroke-width": 11 }), circle(0, -32, 27, "none", { stroke: "#E6ECF8", "stroke-width": 6 }),
    path("M-22-72L-12-86H12L22-72 0-52Z", "#19C9C2"), path("M-22-72H22L0-52Z", "#00A39D"), path("M-8-72L0-86 8-72 0-52Z", "#8FEDE6"), face(0, -73, 0.55),
  ],
  tespih: () => [
    ...Array.from({ length: 18 }, (_, i) => circle(38 * Math.cos((i * Math.PI) / 9 + 1.75), -52 + 34 * Math.sin((i * Math.PI) / 9 + 1.75), 6.6, i % 6 === 0 ? GOLD : "#FFFDF6", { stroke: "#CDBF9F", "stroke-width": 2 })),
    rect(-5, -20, 10, 13, 4, GOLD), line("M-5-6L-8 4M0-6V5M5-6L8 4", "#8A54FF", 3.4), face(0, -52, 1.1),
  ],

  adaptor: () => [
    rect(-20, -88, 7, 22, 3, SILVER_DARK), rect(13, -88, 7, 22, 3, SILVER_DARK), rect(-34, -70, 68, 62, 16, "#ffffff"), path("M-34-28V-24Q-34-8-18-8H18Q34-8 34-24V-28Q0-16-34-28Z", "#D5DBEE"),
    face(0, -44, 1.15), rect(-9, -8, 18, 8, 3, "#3D5AF1"), path("M24-66L17-55H23L19-46 30-58H24L28-66Z", GOLD),
  ],
  lamba: () => [
    ellipse(0, -5, 28, 6, "#1E2F9B"), line("M0-8L-16-42 6-70", "#3D5AF1", 7), circle(-16, -42, 6, GOLD),
    move(12, -72, -28, [path("M-8-8H8L28 28H-28Z", "#FF5D7A"), ellipse(0, 28, 28, 6, "#FFE680"), face(0, 13, 0.75)]), path("M18-46L56-34 40-2 6-6Z", "#FFE680", { "fill-opacity": 0.35 }),
  ],
  kablo: () => [
    line("M-20-14C-56-24-46-76-4-74S46-28 12-24-26-54 2-54 20-40 8-38", "#1E2F9B", 9), line("M-20-14C-56-24-46-76-4-74S46-28 12-24-26-54 2-54 20-40 8-38", "#5D77FF", 4.5, { "stroke-dasharray": "6 6" }),
    rect(-24, -24, 30, 20, 6, "#3D5AF1"), rect(5, -19, 12, 10, 2, SILVER), face(-10, -14, 0.5, "#ffffff"), move(30, -78, 30, [rect(-10, -9, 26, 18, 6, "#3D5AF1"), rect(15, -5, 10, 10, 2, SILVER)]),
  ],
  kulaklik: () => [
    line("M-36-34C-44-104 44-104 36-34", "#1E2F9B", 9), line("M-30-68C-20-90 20-90 30-68", "#5D77FF", 4),
    rect(-48, -44, 24, 38, 11, "#FF5D7A"), rect(24, -44, 24, 38, 11, "#FF5D7A"), rect(-30, -42, 9, 34, 4, INK), rect(21, -42, 9, 34, 4, INK),
    line("M-36-8C-36 4-10 4-4-2", "#1E2F9B", 3), circle(0, -4, 4.5, INK), face(0, -34, 1.15),
  ],
  pil: () => [
    ...[[-30, -4], [30, 4]].map(([x, a]) => move(x, 0, a, [rect(-5, -78, 10, 8, 2, SILVER), rect(-13, -72, 26, 70, 6, "#17843A"), rect(-13, -72, 26, 20, 6, GOLD), line("M-5-62H5M0-67V-57", INK, 2.6)])),
    rect(-7, -92, 14, 10, 3, SILVER), rect(-18, -84, 36, 84, 8, "#35B44A"), rect(-18, -84, 36, 24, 8, GOLD), line("M-6-72H6M0-78V-66", INK, 3), face(0, -34, 0.95), shine("M-12-54V-44", 3),
  ],
  radyo: () => [
    line("M26-60L44-94", SILVER_DARK, 3.5), circle(44, -94, 4, "#FF5D7A"), rect(-50, -64, 100, 64, 14, "#C9692F"), rect(-44, -58, 88, 52, 9, "#F6D9AE"),
    circle(-20, -32, 19, "#8E4A1C"), face(-20, -31, 0.85, "#ffffff"), rect(8, -52, 32, 14, 3, "#ffffff"), line("M12-45H36", "#D5B98B", 2), line("M26-51V-39", "#F23D4F", 2.4), circle(15, -22, 6, "#8E4A1C"), circle(33, -22, 6, "#8E4A1C"),
  ],

  tren: () => [
    rect(-54, -34, 34, 24, 5, "#2F7BFF"), rect(-50, -48, 11, 15, 2, GOLD), rect(-36, -46, 11, 13, 2, "#35B44A"), line("M-21-16H-10", INK, 4),
    rect(-12, -40, 58, 30, 8, "#F23D4F"), rect(-12, -70, 28, 36, 5, "#C71F2D"), rect(-16, -76, 36, 9, 4, GOLD), rect(-6, -62, 16, 15, 3, "#BFE8FF"), rect(30, -58, 11, 20, 3, "#2A174F"), rect(27, -62, 17, 7, 3, GOLD),
    circle(36, -74, 6, "#ffffff"), circle(46, -85, 8, "#ffffff"), face(30, -26, 0.75, "#ffffff"), ...[-45, -28, -3, 16, 35].map((x) => s("g", {}, [circle(x, -9, 9, WOOD_DARK), circle(x, -9, 4, WOOD)])),
  ],
  yapboz: () => {
    const piece = (fill) => [path("M-20-20H-7C-14-34 14-34 7-20H20V-7C34-14 34 14 20 7V20H-20V7C-8 13-8-13-20-7Z", fill)];
    return [move(-22, -62, 0, piece("#2F7BFF")), move(-22, -22, 0, piece("#FFC928")), move(26, -20, 0, piece("#35B44A")), move(28, -70, 16, piece("#F23D4F")), face(24, -18, 0.85), face(-24, -60, 0.6, "#ffffff")];
  },
  topac: () => [
    move(0, 0, 9, [rect(-4, -92, 8, 24, 3, WOOD_DARK), path("M-40-54C-40-76 40-76 40-54 40-34 12-18 0 0-12-18-40-34-40-54Z", "#C2502E"), path("M-40-56C-28-46 28-46 40-56 40-50 38-46 35-41 18-34-18-34-35-41-38-46-40-50-40-56Z", GOLD), face(0, -58, 0.85), line("M-24-27Q0-20 24-27", "#8E3419", 4)]),
    line("M-48-8Q-56-14-50-20M50-10Q58-18 52-26", "#D0A24A", 3.5),
  ],
  mangala: () => [
    rect(-54, -58, 108, 56, 18, WOOD_DARK), rect(-54, -62, 108, 54, 18, WOOD),
    ...[-30, -10, 10, 30].flatMap((x) => [ellipse(x, -48, 8, 7, WOOD_DARK), ellipse(x, -22, 8, 7, WOOD_DARK)]), ellipse(-46, -35, 5, 14, WOOD_DARK), ellipse(46, -35, 5, 14, WOOD_DARK),
    ...[[-32, -49, "#F23D4F"], [-28, -46, "#2F7BFF"], [-9, -48, GOLD], [11, -49, "#35B44A"], [30, -47, "#ffffff"], [-30, -21, "#35B44A"], [-10, -23, "#ffffff"], [9, -21, "#F23D4F"], [32, -23, GOLD]].map(([x, y, f]) => circle(x, y, 3.4, f)), face(0, -36, 0.55),
  ],
  ucurtma: () => [
    line("M-6-22C-24-10 4-6-14 2-24 6-40-4-48 0", "#7A4DFF", 3), path("M-20-10l-9-5v10zM-20-10l9-5v10z", "#FF5D8F"), path("M-34 0l-7-4v8zM-34 0l7-4v8z", GOLD),
    move(8, -56, 18, [path("M0-40L30-8 0 38-30-8Z", "#F23D4F"), path("M0-40L30-8H0Z", GOLD), path("M-30-8H0V38Z", "#19C7F0"), line("M0-40V38M-30-8H30", "#ffffff", 2.4), face(0, -2, 0.9)]),
  ],
  boyama: () => [
    move(-22, 0, 0, [rect(-15, -44, 30, 44, 12, "#FFC928"), circle(0, -54, 17, "#FFE3C4"), path("M-17-56C-16-78 16-78 17-56Z", "#F23D4F"), face(0, -51, 0.6)]),
    move(20, 0, 0, [path("M-18 0V-26C-18-44 18-44 18-26V0Z", "#ffffff", { stroke: "#CFC4B0", "stroke-width": 2.5 }), circle(0, -48, 15, "#ffffff", { stroke: "#CFC4B0", "stroke-width": 2.5 }), face(0, -46, 0.55)]),
    move(48, -14, 26, [rect(-4, -56, 8, 44, 3, WOOD), rect(-5, -16, 10, 8, 2, SILVER_DARK), path("M-5-9H5L0 6Z", "#2F7BFF")]),
  ],
};

/** [çizim, adında geçen kelime başları]; ilk uyan kazanır, bu yüzden özel olan genelden önce gelir. */
const WORDS = [
  ["boyama", ["boyama"]], ["ayrac", ["ayraç", "ayrac"]], ["kasnak", ["kasna"]], ["kulaklik", ["kulaklı"]], ["kapikolu", ["kolu"]],
  ["cezve", ["cezve"]], ["tepsi", ["tepsi"]], ["sahan", ["sahan", "tava"]], ["degirmen", ["değirmen"]], ["lokumluk", ["lokumluk", "şekerlik"]],
  ["kase", ["kâse", "kase"]], ["surahi", ["sürahi", "vazo", "güğüm", "ibrik"]], ["tabak", ["tabak", "tabağ"]], ["tencere", ["tencere", "güveç"]], ["fincan", ["fincan", "kupa", "bardak", "bardağ"]],
  ["salca", ["salça", "reçel", "turşu"]], ["biber", ["biber"]], ["baharat", ["baharat", "kekik", "kimyon", "tarçın", "sumak"]], ["ihlamur", ["ıhlamur", "adaçayı", "nane", "papatya"]],
  ["fistik", ["fıstı", "fındı", "ceviz", "badem", "kuruyemiş"]], ["patlican", ["patlıcan"]], ["bal", ["=bal", "balı"]], ["cay", ["=çay", "çayı"]],
  ["defter", ["defter", "ajanda"]], ["kalem", ["kalem"]], ["suluboya", ["suluboya", "pastel"]], ["kartpostal", ["kartpostal", "poster"]], ["kitap", ["kitap", "kitab", "roman", "masal", "polisiye", "dergi"]],
  ["sis", ["=şiş", "şişi"]], ["dugme", ["düğme"]], ["dantel", ["dantel", "örtü"]], ["iplik", ["iplik", "ipliğ", "makara"]], ["esarp", ["eşarp", "eşarb", "fular"]], ["atki", ["atkı", "=şal"]],
  ["tornavida", ["tornavida"]], ["cekic", ["çekiç", "çekic"]], ["metre", ["=metre", "şerit"]], ["musluk", ["musluk", "musluğ", "batarya"]], ["kova", ["boya", "vernik"]],
  ["kupe", ["küpe"]], ["kolye", ["kolye"]], ["bileklik", ["bileklik", "bilekliğ", "bilezik"]], ["yuzuk", ["yüzük", "yüzüğ"]], ["tespih", ["tespih", "tesbih"]], ["canta", ["çanta", "cüzdan"]],
  ["adaptor", ["adaptör"]], ["lamba", ["lamba", "abajur"]], ["kablo", ["kablo"]], ["pil", ["=pil", "pili"]], ["radyo", ["radyo"]],
  ["tren", ["tren"]], ["yapboz", ["yapboz", "puzzle"]], ["topac", ["topaç", "topac"]], ["mangala", ["mangala", "satranç", "tavla"]], ["ucurtma", ["uçurtma"]],
];

function findArt(name) {
  const text = String(name || "").toLocaleLowerCase("tr-TR");
  const words = text.split(/[^\p{L}]+/u).filter(Boolean);
  const hit = WORDS.find(([, starts]) =>
    starts.some((start) => words.some((word) => (start[0] === "=" ? word === start.slice(1) : word.startsWith(start))))
  );
  return hit ? ART[hit[0]](text) : null;
}

/**
 * Ürün ya da istek adına uygun çizim; bilinmeyen adda kategori figürü.
 * @param {string} name
 * @param {string} [slug] Kategori kısa adı
 */
export function createProductFigure(name, slug = "") {
  const shapes = findArt(name);
  if (shapes) return frameFigure(shapes.filter(Boolean), slug);
  // Sepet ve sipariş satırında kategori gelmez; yumağın çizimi zaten tuhafiyenin figürüdür
  const isYarn = /yumak|yumağ/u.test(String(name || "").toLocaleLowerCase("tr-TR"));
  return createFigureIcon(slug || (isYarn ? "tuhafiye-ve-tekstil" : ""));
}
