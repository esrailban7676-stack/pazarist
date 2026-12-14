# Faz 11 — QR Kodlu Fiziksel-Dijital Mağaza Köprüsü, Favori Mağazalar ve Arka Raf Fırsat Takibi

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-10.md`](./faz-10.md) | **Sonraki:** [`faz-12.md`](./faz-12.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 12'ye geçilir.

**Faz Hedefi:** Fiziksel dükkân ile dijital vitrin arasında doğrudan köprü kuran **QR Kodlu Mağaza/Arka Raf Afişi** üretimini, müşteri **Favori Mağaza & Ürün Takibi** sistemini ve **Fiyat Düşüşü / Tekrar Stokta** uyarı mekanizmasını hayata geçirmek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & Görsel:** `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`, `Pillow 11.0.0` (QR görsel/afiş üretimi)
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`favorite_stores`, `favorite_products`, `stock_alerts`, `qr_scan_events`)
- **Front-End:** `HTML5`, `CSS3`, `JavaScript ES2023+` (QR indirme kartı, favori kalp etkileşimi, takip listesi)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. QR Kodlu Fiziksel-Dijital Mağaza Köprüsü

- [ ] `GET /api/v1/stores/me/qr-poster` (`esnaf`): mağazanın `/magaza/{slug}` ve doğrudan `/magaza/{slug}?tab=arka_raf` ("Arka Raftaki Ürünlerimizi Keşfet") bağlantılarına yönlendiren yüksek çözünürlüklü PNG/SVG QR kod ve yazdırılabilir vitrin afişi üret.
- [ ] QR bağlantılarından gelen ziyaretleri (`?src=qr_vitrin` / `?src=qr_arka_raf`) gizlilik dostu biçimde sayan `qr_scan_events` kaydını ve esnaf analitik özetine yansımasını ekle.
- [ ] Esnaf paneline "Vitrin QR Afişini İndir / Yazdır" modüler bileşenini ekle.

## 2. Favori Mağazalar ve Ürün Takip Sistemi

- [ ] `favorite_stores(user_id, store_id)` ve `favorite_products(user_id, product_id)` tablolarını benzersiz bileşik `INDEX` (`UNIQUE(user_id, target_id)`) ile oluştur ve migration'ını uygula.
- [ ] `POST /api/v1/favorites/stores/{store_id}`, `DELETE /api/v1/favorites/stores/{store_id}` ve `GET /api/v1/favorites/stores` (zorunlu sayfalama) uç noktalarını yaz.
- [ ] `POST /api/v1/favorites/products/{product_id}`, `DELETE /api/v1/favorites/products/{product_id}` ve `GET /api/v1/favorites/products` (zorunlu sayfalama) uç noktalarını yaz.

## 3. Fiyat Düşüşü ve "Tekrar Stokta" Bildirim Tetikleyicileri

- [ ] Tükenen (`stock_quantity == 0`) ürünler için müşterilerin `POST /api/v1/products/{product_id}/stock-alert` ile tekrar stok bildirimi talep etmesini sağla.
- [ ] Esnaf ürün stokunu `0`'dan pozitif değere çıkardığında veya fiyatını en az `%5` düşürdüğünde, ilgili takipçi/favori müşterilere Faz 8 bildirim servisi üzerinden otomatik Türkçe bildirim oluştur.
- [ ] Ön yüzde mağaza ve ürün kartlarına erişilebilir favori butonu (`aria-pressed`, `150–250 ms` mikro etkileşim) ve `favorilerim.html` sayfasını ekle.

## 4. 4 Temel İlke Doğrulaması ve Faz 11 Kapanışı

- [ ] **(i) Güvenlik:** Favori ve stok uyarı kayıtları yalnızca ilgili kullanıcıya ait (`user_id == current_user.id`); QR parametreleri `Pydantic 2.10.3` ile doğrulanıyor; tüm SQL sorguları parametreli `SQLAlchemy 2.0.36`.
- [ ] **(ii) Performans ve Hız:** `favorite_stores`, `favorite_products` ve `stock_alerts` tablolarında bileşik indeksler aktif; `SELECT *` yok; tüm favori listeleri sayfalı (`pagination`).
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Favori ekleme/çıkarma anında `toast` geri bildirimi, boş favori listesinde keşfe yönlendiren `empty state` ve sade Türkçe uyarılar çalışıyor.
- [ ] **(iv) Front-End Tasarım Kalitesi:** Favori kartları ve QR indirme alanı mobil, tablet ve masaüstü uyumlu (`responsive`), `>= 4.5:1` kontrastlı ve `44x44 px` dokunma alanlı.
- [ ] `pytest 8.3.4` + `httpx 0.28.1` ile QR üretimi, favori ekleme/silme, stok yenileme/fiyat düşüşü bildirim tetikleme ve IDOR testlerini yazıp geçir.
- [ ] Tamamlanan maddeleri `[x]` işaretle ve `feat(engagement): add QR storefront bridge, favorites and restock/price-drop alerts` mesajıyla GitHub'a commit/push yap.
