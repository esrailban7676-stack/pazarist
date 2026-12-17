# Faz 12 — Esnaf Kampanya, Arka Raf Stok Çevirme Paketleri ve Şeffaf Fiyat Geçmişi

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-11.md`](./faz-11.md) | **Sonraki:** [`faz-13.md`](./faz-13.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 13'e geçilir.

**Faz Hedefi:** Esnafın arka rafta bekleyen ürünlerini hızlıca gelire dönüştürmesi için **Arka Raf Fırsat Paketleri** ve **Mahalle Sadakat Kuponları** oluşturmasını sağlarken, tüketicileri yapay/sahte indirimlerden koruyan **Son 30 Gün Şeffaf Fiyat Geçmişi** denetimini eklemek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`price_history`, `coupons`, `coupon_usages`, `bundles`)
- **Front-End:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Fiyat geçmişi grafiği, kupon giriş alanı, fırsat paketi kartı)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Şeffaf Fiyat Geçmişi ve Sahte İndirim Koruması

- [x] Ürün fiyatı her değiştiğinde eski/yeni fiyatı zaman damgasıyla `price_history(product_id, price, changed_at)` tablosuna otomatik kaydeden servis kancasını yaz (`INDEX(product_id, changed_at)`).
- [x] `GET /api/v1/products/{product_id}/price-history` uç noktasını oluştur: son 30 günün en düşük fiyatını (`lowest_30d_price`) ve fiyat değişim zaman çizelgesini döndür.
- [x] İndirim etiketi kurallarını sunucu tarafında zorunlu kıl: bir ürünün "İndirimde" rozeti alabilmesi için güncel fiyatının son 30 günün en düşük fiyatından gerçekten düşük olmasını doğrula.

## 2. Esnaf Sadakat Kuponları ve Arka Raf Fırsat Paketleri

- [x] `Pydantic 2.10.3` (`extra="forbid"`) ile `CouponCreateRequest` (kod, indirim tipi: `yuzde | sabit_tutar`, min. sepet tutarı, kullanım limiti, başlangıç/bitiş tarihi) şemasını tanımla.
- [x] `POST /api/v1/stores/me/coupons`, `GET /api/v1/stores/me/coupons` (sayfalı) ve `PATCH /api/v1/stores/me/coupons/{id}/deactivate` uç noktalarını `esnaf` sahiplik kontrolüyle yaz.
- [x] `POST /api/v1/cart/apply-coupon` uç noktasını geliştir: kupon geçerliliğini, mağaza eşleşmesini, tarih aralığını, kullanıcı başına kullanım sınırını ve minimum tutarı sunucu tarafında doğrulayıp indirimi atomik sipariş akışına (Faz 7) bağla.
- [x] Esnafın en fazla 2–4 ürünü birleştirerek tek avantajlı fiyatla sunabileceği **Arka Raf Fırsat Paketi** (`POST /api/v1/stores/me/bundles`, `GET /api/v1/stores/{slug}/bundles`) uç noktalarını oluştur.

## 3. Ön Yüz Kampanya ve Fiyat Şeffaflığı Bileşenleri

- [x] Ürün detay sayfasına **"Son 30 Gün Fiyat Geçmişi"** mini şeffaflık kartını ve sahte indirime karşı bilgi rozetini ekle.
- [x] Sepet sayfasına kupon kodu uygulama/kaldırma alanını (anlık Türkçe doğrulama ve `toast` geri bildirimiyle), esnaf paneline ise kupon ve fırsat paketi yönetim sekmesini ekle.

## 4. 4 Temel İlke Doğrulaması ve Faz 12 Kapanışı

- [x] **(i) Güvenlik:** Kupon indirimi yalnızca sunucu tarafında hesaplanır (istemci indirim tutarına güvenilmez); süresi dolmuş/limiti bitmiş/başka mağazaya ait kuponlar reddedilir; tüm sorgular parametreli `SQLAlchemy 2.0.36`.
- [x] **(ii) Performans ve Hız:** `price_history(product_id, changed_at)` ve `coupons(store_id, code)` indeksleri aktif; `SELECT *` yok; kampanya listeleri sayfalı (`pagination`) ve önbellekleme uyumlu.
- [x] **(iii) Kullanıcı Deneyimi (UX):** Geçersiz kupon, minimum tutar eksikliği veya süresi geçmiş kampanya durumlarında çözüm önerili Türkçe mesajlar ve yükleniyor/toast geri bildirimleri sağlanıyor.
- [x] **(iv) Front-End Tasarım Kalitesi:** Fiyat şeffaflığı kartı ve kupon bileşeni responsive, yüksek kontrastlı (`>= 4.5:1`) ve tasarım token'larıyla uyumlu.
- [x] `pytest 8.3.4` + `httpx 0.28.1` ile son 30 gün fiyat geçmişi, sahte indirim engeli, kupon kullanım limiti yarış durumu ve fırsat paketi stok kontrolü testlerini yazıp geçir.
- [x] Tamamlanan maddeleri `[x]` işaretle ve `feat(promotions): add transparent price history, loyalty coupons and back-shelf bundles` mesajıyla GitHub'a commit/push yap.
