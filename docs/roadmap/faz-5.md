# Faz 5 — Konum (İl/İlçe/Mahalle) Bazlı Esnaf Keşfi ve Gelişmiş Çok Kriterli Ürün Arama/Filtreleme API'si

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-4.md`](./faz-4.md) | **Sonraki:** [`faz-6.md`](./faz-6.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 6'ya geçilir.

**Faz Hedefi:** Tüketicilerin kendi il, ilçe ve mahallelerindeki doğrulanmış yerel esnafları kolayca keşfetmesini; ürünlerde anahtar kelime, kategori, fiyat aralığı, görünürlük tipi (`vitrin`/`arka_raf`), stok durumu ve teslimat seçeneğine göre hızlı, indekslenmiş ve sayfalanmış çok kriterli arama yapabilmesini sağlamak.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `Pydantic 2.10.3`, `SQLAlchemy 2.0.36`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (bileşik konum ve arama indeksleri)
- **Front-End Arama Yardımcıları:** `HTML5`, `CSS3`, `JavaScript ES2023+` (`300 ms` debounce + `AbortController`)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Konum (İl / İlçe / Mahalle) Referans ve Esnaf Keşif API'leri

- [x] `GET /api/v1/locations/cities`, `GET /api/v1/locations/districts?city=...` ve `GET /api/v1/locations/neighborhoods?city=...&district=...` uç noktalarını TTL önbellekle (`caching`) oluştur.
- [x] `GET /api/v1/discover/stores` uç noktasını geliştir: `city`, `district`, `neighborhood`, `verified_only`, `delivery_type` (`gel_al | yerel_teslimat`) ve `q` (mağaza adı/slogan) parametreleriyle doğrulanmış aktif esnafları listele.
- [x] Keşif yanıtında her mağaza için yalnızca gerekli sütunları (ad, slug, konum, doğrulama rozeti, logo, aktif ürün sayısı, ortalama puan) döndür; zorunlu sayfalama (`page`, `limit`) uygula.

## 2. Çok Kriterli Ürün Arama ve Filtreleme Motoru

- [x] `Pydantic 2.10.3` ile `ProductSearchQuery` şemasını tanımla: `q` (maks. 100 karakter), `city`, `district`, `neighborhood`, `category_id`, `min_price`, `max_price`, `visibility` (`vitrin | arka_raf | all`), `in_stock_only`, `verified_store_only`, `sort` (`newest | price_asc | price_desc | rating_desc`), `page`, `limit` (varsayılan `20`, maks. `50`).
- [x] `GET /api/v1/search/products` uç noktasını parametreli `SQLAlchemy 2.0.36` sorgularıyla yaz; `min_price > max_price` gibi mantıksız parametreleri anlaşılır Türkçe hata mesajıyla reddet.
- [x] Dinamik sıralama (`sort`) parametresinde yalnızca izin verilen beyaz liste (whitelist) sütun eşlemelerini kullan; ham kullanıcı girdisini asla `ORDER BY` içine doğrudan ekleme.
- [x] Sonuç yanıtına kullanıcı dostu `applied_filters`, `total_count`, `total_pages` ve boş sonuçta öneri metni (`empty_suggestion`) ekle.

## 3. Veritabanı İndeksleme, Önbellekleme ve Ön Yüz Debounce Altyapısı

- [x] `MySQL 8.0 / MariaDB 10.4.32` üzerinde arama/filtreleme sorgularını `EXPLAIN` ile analiz et; `stores(city, district, neighborhood, is_published)` ve `products(category_id, visibility_status, price, stock_quantity)` bileşik indekslerinin kullanıldığını doğrula.
- [x] Popüler konum/kategori sorgu sonuçları için kısa süreli (örn. 60 sn) TTL önbellekleme ekle ve ürün/mağaza yazma işlemlerinde temizlenmesini sağla.
- [x] `frontend/js/utils/debounce.js` ve `frontend/js/api/search.js` modüllerinde `JavaScript ES2023+` ile en az `300 ms` `debounce` ve eşzamanlı istek iptali (`AbortController`) mekanizmasını yaz.

## 4. 4 Temel İlke Doğrulaması ve Faz 5 Kapanışı

- [x] **(i) Güvenlik:** Arama terimleri, konum parametreleri ve sıralama anahtarları tamamen parametreli `SQLAlchemy 2.0.36` ve whitelist + `Pydantic 2.10.3` doğrulamasıyla işleniyor; SQL Injection ve XSS riski yok.
- [x] **(ii) Performans ve Hız:** Bileşik konum/ürün indeksleri (`INDEX`) aktif; `SELECT *` yasağı uygulanıyor; tüm arama sonuçları sayfalı (`pagination`); konum/popüler sorgular önbellekli (`caching`); istemci arama yardımcısında `300 ms` `debounce` mevcut.
- [x] **(iii) Kullanıcı Deneyimi (UX):** Hatalı fiyat aralığında net Türkçe uyarı, sonuç bulunamadığında filtreleri gevşetmeye yönlendiren `empty state` verisi sağlanıyor.
- [x] **(iv) Front-End Tasarım Kalitesi:** Arama/filtreleme yanıt sözleşmesi mobil çekmece filtreleri, aktif filtre etiketleri (chips) ve sayfalama bileşenleriyle tam uyumlu.
- [x] `pytest 8.3.4` + `httpx 0.28.1` ile il/ilçe/mahalle keşfi, çoklu filtre kombinasyonları, sıralama beyaz listesi, SQL injection denemesi ve sayfalama sınır testlerini yazıp geçir.
- [x] Tamamlanan maddeleri `[x]` işaretle ve `feat(search): add location-based store discovery and multi-criteria product search API` mesajıyla GitHub'a commit/push yap.
