# Pazarist — Antigravity Zorunlu Proje Kuralları

Bu belge **Pazarist (Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu)** projesinin tüm geliştirme süreçlerinde Antigravity ve diğer yapay zekâ asistanları için bağlayıcı kuralları tanımlar.

---

## 1. Kullanılacak Teknolojiler ve Sabit Sürümler

| Katman | Teknoloji | Sabit Sürüm | Kullanım Amacı |
| :--- | :--- | :--- | :--- |
| **Backend Dili** | Python | `3.11+` (önerilen: `3.12.7`) | Sunucu tarafı iş mantığı ve API servisleri |
| **API Framework** | FastAPI + Uvicorn | `FastAPI 0.115.6` / `Uvicorn 0.32.1` | Yüksek performanslı REST API ve OpenAPI (`/docs`) |
| **ORM & Migration** | SQLAlchemy + Alembic | `SQLAlchemy 2.0.36` / `Alembic 1.14.0` | Parametreli ORM sorguları ve şema sürümleme |
| **Veri Doğrulama** | Pydantic + pydantic-settings | `Pydantic 2.10.3` / `2.6.1` | Sunucu tarafı girdi/çıktı şema doğrulama ve `.env` yönetimi |
| **Veritabanı** | MySQL / MariaDB | `MySQL 8.0` / `MariaDB 10.4.32` | İlişkisel veritabanı, indeksleme ve transaction bütünlüğü |
| **DB Sürücüsü** | PyMySQL (veya aiomysql) | `PyMySQL 1.1.1` (`cryptography 44.0.0`) | MySQL/MariaDB güvenli bağlantı sürücüsü |
| **Kimlik & Güvenlik** | PyJWT + argon2-cffi | `PyJWT 2.10.1` / `argon2-cffi 23.1.0` | JWT Access/Refresh oturum yönetimi ve Argon2id parola hash |
| **Görsel İşleme** | Pillow | `Pillow 11.0.0` | Görsel doğrulama, EXIF temizleme ve WebP/boyut optimizasyonu |
| **Front-End** | HTML5, CSS3, JavaScript | `HTML5` / `CSS3` / `JavaScript ES2023+` | Responsive vitrin, akıllı ürün süzgeci ve esnaf yönetim paneli |
| **Test & Kalite** | pytest + httpx | `pytest 8.3.4` / `httpx 0.28.1` | Birim, entegrasyon, güvenlik ve uç durum (edge-case) testleri |

---

## 2. Token Dostu Faz Yönetimi ve Sohbet İzolasyon Kuralı

- **20 Ayrı Faz Dosyası:** Yol haritası bağlam (token) verimliliğini en üst düzeye çıkarmak için `docs/roadmap/` klasöründe **20 ayrı dosyaya** (`faz-1.md` – `faz-20.md`) bölünmüştür. Kök dizindeki `TODO.md` bu 20 fazın genel dizinidir.
- **Tek Proje, Tek Dal Kuralı:** Bütün değişiklikler yalnızca bu proje klasöründe ve `main` dalında yapılır. Yeni klasör, kopya, `git worktree` ya da dal açılmaz. Geçmiş değiştirilmez, `git push --force` kullanılmaz.
- **Fazlar Tamamlandı:** 20 fazın hepsi `main` dalında birleşmiştir; fazlar baştan yapılmaz. Yeni iş, mevcut kodun üzerine küçük ve açıklaması net commit'lerle eklenir.
- **Tek Aktif Faz Okuma Kuralı:** Tek seferde tüm faz dosyaları okunmaz; yalnızca aktif faz dosyası (`docs/roadmap/faz-X.md`) ve o adıma doğrudan ilgili kaynak dosyalar bağlama alınır.
- **Adım Adım TODO İşaretleme ve GitHub Disiplini:** Aktif fazdaki her görev tamamlanıp doğrulandığında `- [ ]` → `- [x]` olarak güncellenir. Faz kapanışında `.env` gizliliği kontrol edilir ve Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`) ile GitHub'a commit/push yapılır.

---

## 3. Zorunlu 4 Temel İlke

### (i) Güvenlik (Security)
- **`.env` Gizliliği ve `.gitignore` Koruması:** Tüm gizli anahtarlar, veritabanı parolaları ve JWT secret'ları yalnızca `.env` dosyasında saklanır; asla koda yazılmaz. `.gitignore` dosyasının en üstünde `.env` ve `.env.*` satırları bulunur; yalnızca `.env.example` repoda tutulur.
- **JWT ve Oturum Güvenliği:** Parolalar `Argon2id` (`argon2-cffi 23.1.0`) ile hash'lenir; `PyJWT 2.10.1` ile kısa ömürlü Access Token ve Refresh Token tabanlı güvenli oturum yönetimi uygulanır.
- **Rol Bazlı Yetkilendirme (RBAC) ve Sahiplik Kontrolü:** Her korumalı uç noktada `Esnaf`, `Müşteri` ve `Admin` rollerine göre yetkilendirme yapılır; yazma/güncelleme/silme işlemlerinde sunucu tarafında sahiplik kontrolü uygulanır (IDOR önleme).
- **SQL Injection'a Karşı Parametreli Sorgular:** Tüm veritabanı işlemleri `SQLAlchemy 2.0.36` ORM veya parametreli `prepared statements` ile yapılır; ham SQL string birleştirme kesinlikle yasaktır.
- **Pydantic Sunucu Tarafı Girdi Doğrulama:** Tüm istek gövdeleri, sorgu ve yol parametreleri `Pydantic 2.10.3` şemalarıyla (`extra="forbid"`, tip/uzunluk/aralık sınırları) sunucu tarafında doğrulanır.
- **XSS Koruması ve Dosya Güvenliği:** Kullanıcı verileri `innerHTML` ile doğrudan DOM'a yazılmaz (`textContent` / güvenli kaçışlama kullanılır); güvenli HTTP/CSP başlıkları uygulanır; dosya yüklemelerinde MIME/magic bytes ve boyut (`<= 5 MB`) denetimi yapılır.

### (ii) Performans ve Hız (Performance & Speed)
- **Veritabanı İndeksleri (`INDEX`):** Sık sorgulanan ve filtrelenen sütunlarda (`email`, `slug`, `il/ilce/mahalle`, `store_id`, `category_id`, `(store_id, visibility_status)`, `price`, sipariş durumu, bekleme listesi bitiş tarihi) uygun tekil ve bileşik `INDEX` tanımları yapılır.
- **`SELECT *` Yasağı:** `SELECT *` yerine yalnızca ilgili uç noktanın ihtiyaç duyduğu sütunlar çekilir (`select(Model.col1, ...)` veya `load_only`); N+1 sorgu problemi `selectinload` / `joinedload` ile önlenir.
- **Sayfalama (`Pagination`):** Tüm listeleme ve arama uç noktalarında zorunlu sayfalama (`page`, `limit` varsayılan `20`, maks. `50`) uygulanır.
- **Önbellekleme (`Caching`):** Sık okunan vitrin, kategori ve konum listeleri TTL tabanlı önbellekle hızlandırılır; yazma işlemlerinde ilgili önbellek kayıtları temizlenir.
- **Arama İsteklerinde `Debounce`:** Ön yüzde arama ve filtreleme girişlerinde en az `300 ms` `debounce` uygulanır ve çakışan eski istekler `AbortController` ile iptal edilir.

### (iii) Kullanıcı Deneyimi (UX)
- **Sade ve Yönlendirici Türkçe Hata Mesajları:** Kullanıcıya teknik hata kodları veya İngilizce doğrulama metinleri yerine ne olduğunu ve çözüm yolunu anlatan net Türkçe mesajlar gösterilir.
- **Yükleniyor (`Loading`), Başarılı (`Toast`) ve Boş Durum (`Empty State`) Geri Bildirimleri:** Her asenkron süreçte yüklenme durumu (`loading`/`skeleton`), başarı/hata bildirimi (`toast`) ve sonuç bulunamadığında yönlendirici boş durum (`empty state`) arayüzü eksiksiz sunulur.
- **Esnaf ve Bilinçli Tüketici Odaklı Sadelik:** *"Ana Vitrin"*, *"Arka Raftan Sergile"*, *"Akıllı Ürün Süzgeci"* ve *"72 Saat Bekleme Listesi"* akışları teknik jargon olmadan tek bakışta anlaşılır biçimde kurgulanır.
- **Erişilebilirlik (a11y):** Klavye ile tam gezinme, anlamlı `label`/`alt`/`aria-*` nitelikleri ve mobilde en az `44x44 px` dokunma hedefleri sağlanır.

### (iv) Front-End Tasarım Kalitesi (Front-End Design Quality)
- **Mobil, Tablet ve Masaüstü Tam Uyumlu (`Responsive`) Tasarım:** `HTML5`, `CSS3` ve `JavaScript ES2023+` ile `360px+` mobile-first yaklaşımla tüm ekran boyutlarında tutarlı ve kırılmasız arayüz üretilir.
- **Tutarlı Renk ve Tipografi Sistemi:** `:root` CSS değişkenleriyle ortak renk paleti, tipografi ölçeği, `8px` boşluk ritmi, köşe yuvarlatma ve gölge token'ları kullanılır.
- **Erişilebilir Kontrast:** Tüm metinlerde minimum `4.5:1` (`WCAG 2.1 AA`) kontrast oranı ve görünür odak göstergeleri (`:focus-visible`) sağlanır.
- **Modüler Bileşen Yapısı:** Arayüzler temiz, tekrar kullanılabilir ES Module / CSS bileşenlerine ayrılır; zarif mikro etkileşimler (`150–250 ms`) ve `prefers-reduced-motion` desteği uygulanır.
