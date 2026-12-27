/** Sepete ekleme davranışı (bütün sayfalarda aynı): giriş ve rol kontrolü, bildirim. */
import { addCartItem } from "../api/engagement.js";
import { showToast } from "../components/toast.js";

export function createAddToCart(getUser) {
  return async (product) => {
    const user = getUser();
    if (!user) {
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.href = `./giris.html?next=${next}`;
      return;
    }
    if (user.role !== "musteri") {
      showToast("Sepete eklemek için müşteri hesabıyla giriş yapmalısın.", { type: "warning" });
      return;
    }
    try {
      const res = await addCartItem(product.id, 1);
      showToast(res.message || "Ürün sepetine eklendi.", { type: "success" });
    } catch (err) {
      showToast(err.message || "Ürün sepete eklenemedi.", { type: "danger" });
    }
  };
}
