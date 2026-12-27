/** Pazarist Kumbara Figürü: doldukça içindeki madeni paralar yükselir (inline SVG). */
const NS = "http://www.w3.org/2000/svg";
const INK = "#2A174F";
let count = 0;

function s(tag, attrs, children = []) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  el.append(...children);
  return el;
}

/** Paraların kavanozdaki yerleri (alttan üste). */
const COINS = Array.from({ length: 30 }, (_, i) => {
  const row = Math.floor(i / 5);
  const col = i % 5;
  return [66 + col * 27 + (row % 2) * 12, 246 - row * 25, (i * 37) % 30 - 15];
});

/**
 * @param {number} ratio 0-1 doluluk
 * @param {boolean} hasCoins en az bir birikim varsa bir para mutlaka görünür
 */
export function createJarFigure(ratio, hasCoins) {
  count += 1;
  const id = `jar-${count}`;
  const visible = Math.max(hasCoins ? 1 : 0, Math.round(ratio * COINS.length));
  const coin = ([x, y, turn]) =>
    s("g", { transform: `translate(${x} ${y}) rotate(${turn})` }, [
      s("circle", { r: 16, fill: "#E89B00" }),
      s("circle", { cy: -2, r: 16, fill: "#FFC928" }),
      s("circle", { cy: -2, r: 10.5, fill: "none", stroke: "#E89B00", "stroke-width": 2.5 }),
    ]);
  const happy = ratio >= 1;
  return s(
    "svg",
    { viewBox: "0 0 240 300", role: "img", "aria-label": `Kumbara yüzde ${Math.round(ratio * 100)} dolu` },
    [
      s("defs", {}, [s("clipPath", { id }, [s("path", { d: "M44 104Q28 116 28 140V246Q28 272 54 272H186Q212 272 212 246V140Q212 116 196 104Z" })])]),
      s("ellipse", { cx: 120, cy: 278, rx: 94, ry: 10, fill: INK, "fill-opacity": 0.18 }),
      s("path", { d: "M44 104Q28 116 28 140V246Q28 272 54 272H186Q212 272 212 246V140Q212 116 196 104Z", fill: "#EAFBFF" }),
      s("g", { "clip-path": `url(#${id})` }, COINS.slice(0, visible).map(coin)),
      s("path", { d: "M44 104Q28 116 28 140V246Q28 272 54 272H186Q212 272 212 246V140Q212 116 196 104Z", fill: "none", stroke: "#ffffff", "stroke-width": 8 }),
      s("path", { d: "M46 142V218", stroke: "#ffffff", "stroke-width": 9, "stroke-linecap": "round", "stroke-opacity": 0.85 }),
      s("rect", { x: 38, y: 72, width: 164, height: 36, rx: 13, fill: "#4B25C9" }),
      s("rect", { x: 92, y: 80, width: 56, height: 8, rx: 4, fill: INK }),
      s("rect", { x: 72, y: 150, width: 96, height: 62, rx: 20, fill: "#FFF6DC" }),
      ...[-16, 16].map((dx) => s("circle", { cx: 120 + dx, cy: 174, r: 5, fill: INK })),
      s("path", { d: happy ? "M108 184Q120 204 132 184Z" : "M111 186Q120 195 129 186", fill: happy ? INK : "none", stroke: INK, "stroke-width": 4, "stroke-linecap": "round", "stroke-linejoin": "round" }),
      ...[-29, 29].map((dx) => s("ellipse", { cx: 120 + dx, cy: 186, rx: 6.5, ry: 4.2, fill: "#FF6B8B", "fill-opacity": 0.6 })),
      s("g", { class: "jar-coin" }, [coin([120, 44, 12])]),
    ]
  );
}
