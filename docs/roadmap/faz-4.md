# Faz 4 — Ürün Kataloğu, Kategori Yönetimi, Stok Takibi ve Görsel Yükleme Modülü

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-3.md`](./faz-3.md) | **Sonraki:** [`faz-5.md`](./faz-5.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 5'e geçilir.

**Faz Hedefi:** Esnafların ürün ekleme/güncelleme/silme (CRUD), *"Ana Vitrin"* ve *"Arka Raftan Sergile"* görünürlük yönetimi, kategori hiyerarşisi, kritik stok takibi ve güvenli görsel yükleme/optimizasyon modülünü tamamlamak.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & Medya:** `Python 3.11+`, `FastAPI 0.115.6`, `Pydantic 2.10.3`, `SQLAlchemy 2.0.36`, `Pillow 11.0.0`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32`
- **Front-End Uyumluluk:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Çok boyutlu WebP görseller ve lazy-loading uyumlu yanıt)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Kategori Yönetimi API'leri

- [ ] `GET /api/v1/categories` uç noktasını yaz: aktif kategorileri hiyerarşik ağaç veya düz liste olarak TTL önbellekle (`caching`) hızlı biçimde döndür (`SELECT *` yok).
- [ ] Admin için kategori ekleme (`POST /api/v1/admin/categories`), güncelleme (`PATCH`) ve pasife alma (`DELETE`) uç noktalarını geliştir; değişikliklerde kategori önbelleğini geçersiz kıl.

## 2. Ürün CRUD ve "Arka Raftan Vitrine" Görünürlük Yönetimi

- [ ] `Pydantic 2.10.3` (`extra="forbid"`) ile `ProductCreateRequest`, `ProductUpdateRequest`, `ProductStockUpdateRequest` ve `ProductListResponse` şemalarını tanımla (`price > 0`, `stock_quantity >= 0`, `visibility_status`: `vitrin | arka_raf | taslak | pasif`).
- [ ] `POST /api/v1/stores/me/products` (yalnızca `esnaf`): yeni ürün oluşturma, `arka_raf` ürünler için opsiyonel *"Arka Raf / Fırsat Notu"* (`shelf_note`) alanı desteği.
- [ ] `GET /api/v1/stores/me/products`, `PATCH /api/v1/stores/me/products/{product_id}` ve `DELETE /api/v1/stores/me/products/{product_id}` (soft-delete veya güvenli silme) uç noktalarını sahiplik doğrulamasıyla uygula.
- [ ] `PATCH /api/v1/stores/me/products/{product_id}/visibility` ile esnafın bir ürünü tek tıkla **Ana Vitrin ↔ Arka Raftan Sergile ↔ Taslak** arasında taşımasını sağla.
- [ ] `GET /api/v1/products/{product_id}` ve `GET /api/v1/stores/{slug}/products` (zorunlu sayfalama, görünürlük sekmesi filtresi) uç noktalarını `selectinload` ile N+1 olmadan geliştir.

## 3. Gerçek Zamanlı Stok Takibi ve Kritik Stok Uyarıları

- [ ] `PATCH /api/v1/stores/me/products/{product_id}/stock` uç noktasını yaz: stok artırma/azaltma veya doğrudan değer atama işlemlerinde negatif stoku kesin olarak engelle.
- [ ] `low_stock_threshold` (varsayılan `3`) alanı üzerinden kritik stok seviyesine düşen veya tükenen (`stock_quantity == 0`) ürünleri listeleyen `GET /api/v1/stores/me/products/low-stock` uç noktasını oluştur.
- [ ] Stok `0`'a düştüğünde ürün kartında *"Tükendi"* durum bayrağının otomatik yansımasını sağla.

## 4. Güvenli Görsel Yükleme ve Optimizasyon Modülü (`Pillow 11.0.0`)

- [ ] `POST /api/v1/stores/me/products/{product_id}/images` ve `DELETE /api/v1/stores/me/products/{product_id}/images/{image_id}` uç noktalarını geliştir (ürün başına en fazla 5 görsel, kapak görseli seçimi).
- [ ] Yüklenen dosyalarda gerçek dosya imzası (`magic bytes`), izin verilen MIME tipleri (`image/jpeg`, `image/png`, `image/webp`) ve maksimum boyut (`<= 5 MB`) doğrulaması yap; zararlı dosya uzantılarını reddet.
- [ ] `Pillow 11.0.0` ile EXIF konum/cihaz verilerini temizle, `UUIDv4` dosya adıyla `WebP` formatında optimize boyutlar (`thumb` 320px, `card` 640px, `detail` 1200px) üret.

## 5. 4 Temel İlke Doğrulaması ve Faz 4 Kapanışı

- [ ] **(i) Güvenlik:** Ürün ve görsel işlemlerinde sıkı `esnaf` rolü ve sahiplik (IDOR) doğrulaması aktif; dosya yüklemede magic bytes + 5 MB sınırı + EXIF temizliği + UUID adlandırma uygulanıyor; tüm SQL sorguları parametreli.
- [ ] **(ii) Performans ve Hız:** `products(store_id, visibility_status)` ve `products.category_id` indeksleri aktif; `SELECT *` yok; `selectinload` ile N+1 engellendi; kategoriler önbellekleniyor; tüm listeler sayfalı ve görseller optimize `WebP`.
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Desteklenmeyen dosya formatı, 5 MB aşımı, negatif fiyat/stok veya yetkisiz düzenleme hatalarında açık ve çözüm odaklı Türkçe mesajlar dönüyor.
- [ ] **(iv) Front-End Tasarım Kalitesi:** API yanıtları `thumb`/`card`/`detail` görsel URL'leri, `alt` metin alanları ve `vitrin`/`arka_raf` rozet verileriyle responsive ürün kartlarına doğrudan hazır.
- [ ] `pytest 8.3.4` + `httpx 0.28.1` ile ürün CRUD, görünürlük geçişi, negatif stok reddi, sahte dosya/boyut aşımı engeli ve başkasının ürününü düzenleme (`403`) testlerini yazıp geçir.
- [ ] Tamamlanan maddeleri `[x]` işaretle ve `feat(catalog): add product CRUD, categories, stock tracking and secure image upload` mesajıyla GitHub'a commit/push yap.
