/** Bulunamayan sayfa: kepengi inik bir dükkân. */
import { initNavbar } from "../components/navbar.js";
import { createShopFigure } from "../components/shopFigure.js";

document
  .getElementById("lost-figure")
  .append(createShopFigure({ name: "404", categorySlug: "oyuncak-ve-hobi", decorative: true, open: false }));
initNavbar();
