---
trigger: always_on
---

# Pazarist — Zorunlu Proje Kuralları ve Geliştirme Disiplini

Bu kurallar **Pazarist** (küçük esnaflara özel web dijital vitrini + mobil uygulama + Python API platformu) projesinin tüm fazlarında bağlayıcıdır. Üretilen her kod, şema, API uç noktası ve arayüz bileşeni aşağıdaki sabit teknoloji sürümlerine, 4 temel ilkeye ve token/GitHub çalışma disiplinine eksiksiz uymak zorundadır.

---

## Sabitlenmiş Teknolojiler ve Sürümleri

- **Backend & API:** `Python 3.12.7` (`3.11+` uyumlu), `FastAPI 0.115.6`, `Uvicorn 0.32.1`, `Pydantic 2.10.3`, `pydantic-settings 2.6.1`, `PyJWT 2.10.1`, `argon2-cffi 23.1.0`, `Pillow 11.0.0`
- **Veritabanı & ORM & Önbellek:** `PostgreSQL 16.6` (`pg_trgm`, `unaccent`), `SQLAlchemy 2.0.36`, `asyncpg 0.30.0`, `Alembic 1.14.0`, `Redis 7.4.1`
- **Web Front-End:** `HTML5 / CSS3 / ES2023+`, `TypeScript 5.7.2`, `Node.js 22.12.0 LTS` (`npm 10.9.2`), `Next.js 15.1.3`, `React 19.0.0`, `Tailwind CSS 3.4.17`, `TanStack Query 5.62.7`, `Zod 3.24.1`, `Lucide React 0.468.0`
- **Mobil Uygulama:** `React Native 0.76.5`, `Expo SDK 52.0.0`, `Expo Router 4.0.15`, `NativeWind 4.1.23`, `Expo SecureStore 14.0.0`, `@shopify/flash-list 1.7.2`
- **Paket Yönetimi, Test & Altyapı:** `uv 0.5.11` (`pip 24.3.1`), `pytest 8.3.4`, `httpx 0.28.1`, `Playwright 1.49.1`, `Locust 2.32.4`, `Docker 27.4.0`, `Docker Compose 2.30.3`, `Nginx 1.27.3`

---

## (i) Güvenlik (Security)

- **`.env` ve Gizli Bilgi Güvenliği:** Gizli anahtarlar, parolalar, JWT secret'ları, veritabanı bağlantı dizeleri ve üçüncü parti API anahtarları yalnızca `.env` dosyasında tutulur; asla kaynak koda açık yazılmaz ve GitHub'a eklenmez. Parolalar `Argon2id` (`argon2-cffi 23.1.0`) ile özetlenir; mobilde token'lar yalnızca `Expo SecureStore 14.0.0` içinde saklanır.
- **SQL Injection, XSS ve CSRF Koruması:**
  - Tüm veritabanı sorgularında SQL Injection'a karşı parametreli sorgular (`prepared statements` / parametreli `SQLAlchemy 2.0.36` ORM) kullanılır; ham SQL string birleştirmesi kesinlikle yasaktır.
  - Web arayüzünde `dangerouslySetInnerHTML` kullanılmaz; kullanıcı girdileri güvenli biçimde escape/sanitize edilir ve `Nginx 1.27.3` üzerinden sıkı `CSP` başlığı uygulanır.
  - Çerez tabanlı Refresh Token akışlarında `HttpOnly`, `Secure`, `SameSite=Lax` (veya `Strict`) ile CSRF koruması zorunludur.
- **Sunucu Taraflı Girdi Doğrulaması (Validation):** İstemci tarafı doğrulamaya asla tek başına güvenilmez. Tüm kullanıcı girdileri (istek gövdeleri, sorgu ve yol parametreleri) `Pydantic 2.10.3` şemalarıyla (`extra="forbid"`, tip/uzunluk/aralık sınırları) sunucu tarafında doğrulanır.
- **Endpoint ve Veri Katmanında Yetkilendirme (RBAC / RLS):** Her korumalı uç noktada rol kontrolü (`esnaf`, `alici`, `admin`) ve tüm yazma/güncelleme/silme işlemlerinde sunucu tarafında sahiplik doğrulaması (`store.owner_id == current_user.id`) uygulanır (IDOR önleme).
- **Dosya Yükleme Güvenliği:** Yüklenen görsellerde dosya imzası (magic bytes), izin verilen MIME tipi (`JPEG/PNG/WebP`), boyut limiti (`<= 5 MB`), `UUIDv4` dosya adı ve EXIF konum/cihaz verisi temizliği zorunludur.

---

## (ii) Performans ve Hız (Performance & Speed)

- **Veritabanı İndeksleme ve Seçici Sütun Sorgulama (`SELECT *` Yasağı):**
  - Sık sorgulanan ve filtrelenen sütunlara (`stores.slug`, `products.store_id`, `products.category_id`, `(store_id, visibility_status)`, `pg_trgm`) veritabanı indeksi eklenir.
  - `SELECT *` yerine yalnızca ilgili ekran/uç nokta için gerekli sütunlar çekilir (`select(Model.col1, Model.col2)` veya `load_only`).
  - İlişkili verilerde N+1 sorgu problemi `selectinload` / `joinedload` ile önlenir.
- **Zorunlu Sayfalama (Pagination) ve Önbellekleme (Caching):**
  - Tüm listeleme ve arama uç noktalarında zorunlu sayfalama (`limit` varsayılan `20`, maks. `50`) uygulanır.
  - Sıcak veriler sunucuda `Redis 7.4.1` (TTL + yazma anında cache invalidation), istemcide `TanStack Query 5.62.7` ile önbelleklenir.
- **Gereksiz Re-Render Önleme:** Web (`Next.js 15.1.3` / `React 19.0.0`) ve Mobil (`React Native 0.76.5`) tarafında Server Components önceliklidir; istemci bileşenlerinde kararlı props, `useMemo`/`useCallback` ve doğru `key` kullanımıyla gereksiz re-render engellenir.
- **Görsel Optimizasyonu:** Yüklenen tüm mağaza ve ürün görselleri sunucuda `Pillow 11.0.0` ile `WebP` formatına ve çoklu boyutlara (`thumb`, `card`, `detail`) dönüştürülür; web'de `next/image` + lazy-loading, mobilde `Expo Image` ve `@shopify/flash-list 1.7.2` kullanılır.

---

## (iii) Kullanıcı Deneyimi (UX)

- **Anlaşılır Türkçe Hata Mesajları:** Hata mesajları kullanıcıya teknik hata kodu (500, stack trace, İngilizce doğrulama metni) yerine çözüm önerisi içeren net ve anlaşılır Türkçe ile gösterilir.
- **Eksiksiz Durum Geri Bildirimleri:** Her asenkron işlemde **yükleniyor** (`loading` / `skeleton`), **başarılı** (`toast` / onay bildirimi) ve **boş durum** (`empty state` yönlendirmesi) geri bildirimleri eksiksiz verilir.
- **Esnaf Odaklı Basitlik:** Mağaza açma ve ürün ekleme akışları teknik jargon içermeden en az adımda tamamlanır; *"Ana Vitrin"* ve *"Arka Raftan Sergile"* kavramları tek bakışta anlaşılır biçimde sunulur.
- **Mobil Öncelikli (Mobile-First) ve Erişilebilir (a11y) Tasarım:** Tüm ekranlar önce 360px+ mobil genişlik için tasarlanır, ardından tablet ve masaüstüne ölçeklenir. `WCAG 2.1 AA` gereği klavye navigasyonu, anlamlı `alt` metinleri, doğru `aria-*` nitelikleri, görünür odak halkaları ve mobilde en az `44x44 px` dokunma alanları zorunludur.

---

## (iv) Front-End Tasarım Kalitesi (Front-End Design Quality)

- **Responsive ve Tutarlı Tasarım Sistemi:** Arayüz mobil ve masaüstü uyumlu (`responsive`), Web (`Tailwind CSS 3.4.17`) ve Mobil (`NativeWind 4.1.23`) arasında tutarlı renk paleti, tipografi hiyerarşisi, `8px` boşluk (spacing) ritmi, köşe yuvarlatma ve gölge token'larına sahiptir.
- **Yüksek Okunabilirlik ve Butik Vitrin Estetiği:** Tüm metinlerde minimum `4.5:1` kontrast oranı sağlanır; her esnaf mağaza sayfası (`/magaza/[slug]`), sıradan bir tablo yerine özgün bir dijital mağaza kimliği sunar.
- **Mikro Etkileşimler:** Hover, focus, favorileme, görünürlük değiştirme ve kart geçişlerinde akıcı, abartısız (`150–250 ms`) animasyonlar uygulanır ve `prefers-reduced-motion` sistem tercihine saygı gösterilir.
- **Modüler Bileşen Mimarisi:** Arayüzler temiz, tekrar kullanılabilir modüler bileşenlere (`Button`, `Input`, `Badge`, `ProductCard`, `StoreHeader`, `Skeleton`, `EmptyState`, `Modal`) ayrılarak kodlanır.

---

## (v) Token Tasarrufu, Faz Yönetimi ve GitHub Çalışma Disiplini

- **Tek Aktif Faz Kuralı (Bağlam / Token Koruması):** Tek seferde tüm faz dosyalarını okuma ve bağlama yükleme. Yalnızca üzerinde çalışılan **aktif faz dosyasını** (`docs/roadmap/faz-X.md`) ve o adıma doğrudan ilgili kaynak dosyaları oku.
- **Adım Adım TODO İşaretleme:** Aktif fazdaki her görev tamamlanıp doğrulandığında ilgili kutucuğu vakit kaybetmeden `- [ ]` → `- [x]` olarak güncelle.
- **Conventional Commits ve GitHub Akışı:** Her anlamlı adım veya alt görev tamamlandığında `.env` ve build artıklarının dışlandığını kontrol et ve **Conventional Commits** standardına uygun (`feat:`, `docs:`, `fix:`, `refactor:`, `test:`, `chore:`) commit/push yap.
- **Fazlar Arası İzolasyon:** Bir fazın kabul kriterleri tamamlanıp commit/push edilmeden bir sonraki faza geçme.
