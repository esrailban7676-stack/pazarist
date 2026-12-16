# Faz 7 — Sepet Yönetimi, Sipariş Oluşturma ve Yerel Teslimat / Mağazadan Teslim Alma Akışı

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-6.md`](./faz-6.md) | **Sonraki:** [`faz-8.md`](./faz-8.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 8'e geçilir.

**Faz Hedefi:** Müşterilerin sepet yönetimi, stok bütünlüğünü koruyan atomik sipariş oluşturma, **Mağazadan Teslim Alma (Gel-Al)** ve **Yerel Teslimat** seçenekleri ile esnaf-müşteri sipariş yaşam döngüsü API'lerini eksiksiz geliştirmek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `Pydantic 2.10.3`, `SQLAlchemy 2.0.36` (ACID transaction + `SELECT ... FOR UPDATE`)
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`carts`, `cart_items`, `orders`, `order_items`)
- **Front-End Uyumluluk:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Sepet özeti, Gel-Al kodu ve sipariş takip verisi)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Sepet Yönetimi API'leri (`/api/v1/cart`)

- [x] `Pydantic 2.10.3` (`extra="forbid"`) ile `CartItemAddRequest` (`quantity >= 1`), `CartItemUpdateRequest` ve `CartResponse` şemalarını oluştur.
- [x] `GET /api/v1/cart` (yalnızca `musteri`): kullanıcının sepetindeki ürünleri mağaza bazında gruplu, güncel fiyat/stok kontrolü ve toplam tutar özetiyle (`SELECT *` olmadan) döndür.
- [x] `POST /api/v1/cart/items`, `PATCH /api/v1/cart/items/{item_id}` ve `DELETE /api/v1/cart/items/{item_id}` uç noktalarını yaz: yayında olmayan ürün, pasif mağaza veya mevcut stoku aşan miktar girişini net Türkçe mesajla reddet.
- [x] Kullanıcının 72 Saat Bekleme Listesi'nde süresi dolmamış bir ürünü sepete eklemek istemesi durumunda yanıta bilgilendirici `cooling_off_notice` bayrağı ekle.

## 2. Atomik Sipariş Oluşturma ve Yerel Teslimat / Gel-Al Akışı

- [x] `Pydantic 2.10.3` ile `OrderCreateRequest` şemasını tanımla: `delivery_method` (`magazadan_teslim | yerel_teslimat`), `delivery_address` (yerel teslimatta zorunlu), `pickup_time_slot` (Gel-Al seçiliyse), `customer_note`.
- [x] `POST /api/v1/orders` uç noktasını tek bir veritabanı transaction'ı içinde satır kilidi (`with_for_update()`) ile uygula:
  - Fiyatı asla istemciden alma; veritabanındaki güncel birim fiyatı (`unit_price_snapshot`) kullan.
  - Her kalem için stok yeterliliğini doğrula ve atomik olarak stoktan düş; yetersiz stokta tüm işlemi geri al (`rollback`).
  - Mağazadan teslim alma (Gel-Al) siparişleri için benzersiz kısa **Teslim Alma Kodu** (`pickup_code`, örn. `PZR-4829`) üret.
  - Sipariş başarıyla oluştuğunda sepeti temizle ve varsa ilgili bekleme listesi kaydını `satin_alindi` olarak güncelle.

## 3. Sipariş Yaşam Döngüsü ve İptal/Stok İadesi

- [x] Geçerli durum geçiş matrisini (`beklemede → onaylandi → hazirlaniyor → teslime_hazir → tamamlandi` ve uygun aşamalarda `→ iptal`) servis katmanında kurala bağla; geçersiz durum atlamalarını reddet.
- [x] Müşteri için `GET /api/v1/orders/me` (sayfalı), `GET /api/v1/orders/{order_id}` ve henüz `beklemede` aşamasındaki siparişi iptal etme (`PATCH /api/v1/orders/{order_id}/cancel`) uç noktalarını yaz.
- [x] Esnaf için `GET /api/v1/stores/me/orders` (duruma göre filtreli, sayfalı) ve `PATCH /api/v1/stores/me/orders/{order_id}/status` uç noktalarını yaz; iptal durumunda düşülen stokları atomik transaction içinde geri iade et.
- [x] `GET /api/v1/stores/me/analytics` uç noktasını gerçek sipariş özetiyle (toplam sipariş, Gel-Al / Yerel Teslimat dağılımı, tamamlanan ciro ve arka raf sipariş payı) zenginleştir.

## 4. 4 Temel İlke Doğrulaması ve Faz 7 Kapanışı

- [x] **(i) Güvenlik:** Fiyat manipülasyonu engellendi (sunucu kaynaklı fiyat); müşteri yalnızca kendi siparişini, esnaf yalnızca kendi mağazasına gelen siparişi yönetebilir (RBAC + IDOR koruması); tüm SQL işlemleri parametreli `SQLAlchemy 2.0.36`.
- [x] **(ii) Performans ve Hız:** `orders(user_id, status, created_at)` ve `orders(store_id, status, created_at)` indeksleri aktif; `SELECT *` yok; `selectinload` ile sipariş kalemleri N+1 olmadan çekiliyor; tüm sipariş listeleri sayfalı (`pagination`).
- [x] **(iii) Kullanıcı Deneyimi (UX):** Yetersiz stok, eksik teslimat adresi, geçersiz durum geçişi ve iptal edilemeyen siparişlerde açık, yönlendirici Türkçe hata mesajları dönüyor.
- [x] **(iv) Front-End Tasarım Kalitesi:** Sipariş yanıtları adım adım durum göstergesi (timeline), Gel-Al teslim kodu kartı ve esnaf sipariş yönetim tablosuna doğrudan uygun temiz JSON yapısında sunuluyor.
- [x] `pytest 8.3.4` + `httpx 0.28.1` ile sepet ekleme/güncelleme, atomik stok düşümü, yetersiz stok rollback, iptalde stok iadesi, Gel-Al kodu üretimi ve çapraz kullanıcı erişim (`403`) testlerini yazıp geçir.
- [x] Tamamlanan maddeleri `[x]` işaretle ve `feat(orders): implement cart, atomic checkout, local delivery and in-store pickup flow` mesajıyla GitHub'a commit/push yap.
