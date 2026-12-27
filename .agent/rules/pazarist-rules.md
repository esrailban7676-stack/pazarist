---
trigger: always_on
---

# Pazarist — Zorunlu Proje Kuralları ve Geliştirme Disiplini

Bu kurallar **Pazarist (Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu)** projesinin tüm 20 fazında (`docs/roadmap/faz-1.md` – `docs/roadmap/faz-20.md`) bağlayıcıdır. Bu dosya `.cursor/rules/proje_kurallari.mdc` ve `.antigravity/rules.md` ile birebir senkronizedir.

---

## 1. Kullanılacak Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+` (önerilen: `3.12.7`), `FastAPI 0.115.6`, `Uvicorn 0.32.1`, `Pydantic 2.10.3`, `pydantic-settings 2.6.1`, `PyJWT 2.10.1`, `argon2-cffi 23.1.0`, `Pillow 11.0.0`
- **Veritabanı & ORM:** `MySQL 8.0` / `MariaDB 10.4.32`, `SQLAlchemy 2.0.36`, `Alembic 1.14.0`, `PyMySQL 1.1.1` (`cryptography 44.0.0`)
- **Web Front-End:** `HTML5`, `CSS3`, `JavaScript ES2023+` (modüler ES Modules, CSS tasarım token'ları, mobile-first responsive mimari)
- **Test & Kalite:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 2. Token Dostu Faz Yönetimi ve Sohbet İzolasyon Kuralı

- **20 Ayrı Faz Dosyası:** Yol haritası `docs/roadmap/faz-1.md` – `docs/roadmap/faz-20.md` olarak 20 ayrı dosyaya bölünmüştür; genel dizin `TODO.md` dosyasıdır.
- **Tek Proje, Tek Dal Kuralı:** Bütün değişiklikler yalnızca bu proje klasöründe ve `main` dalında yapılır. Yeni klasör, kopya, `git worktree` ya da dal açılmaz. Geçmiş değiştirilmez, `git push --force` kullanılmaz.
- **Fazlar Tamamlandı:** 20 fazın hepsi `main` dalında birleşmiştir; fazlar baştan yapılmaz. Yeni iş, mevcut kodun üzerine küçük ve açıklaması net commit'lerle eklenir.
- **Tek Aktif Faz Okuma Kuralı:** Tek seferde tüm faz dosyalarını okuma; yalnızca üzerinde çalışılan aktif `docs/roadmap/faz-X.md` dosyasını ve doğrudan ilgili kaynak dosyaları oku.
- **Adım Adım TODO İşaretleme ve GitHub Disiplini:** Tamamlanıp doğrulanan her madde vakit kaybetmeden `- [ ]` → `- [x]` işaretlenir; `.env` dışlaması doğrulanarak Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`) ile GitHub'a commit/push yapılır.

---

## 3. Zorunlu 4 Temel İlke

### (i) Güvenlik (Security)
- **`.env` Gizliliği ve `.gitignore` Koruması:** Tüm gizli anahtarlar, parolalar ve DB bağlantı bilgileri yalnızca `.env` dosyasında tutulur; asla kaynak koda yazılmaz ve GitHub'a gönderilmez. `.gitignore` en üstünde `.env` ve `.env.*` bulunur.
- **JWT ve Oturum Güvenliği:** Parolalar `Argon2id` (`argon2-cffi 23.1.0`) ile hash'lenir; `PyJWT 2.10.1` ile kısa ömürlü Access Token + Refresh Token oturum yönetimi uygulanır.
- **Rol Bazlı Yetkilendirme (RBAC) ve Sahiplik Kontrolü:** Her korumalı uç noktada `Esnaf`, `Müşteri` ve `Admin` rol kontrolü ve yazma/güncelleme/silme işlemlerinde sunucu tarafı sahiplik doğrulaması (IDOR önleme) uygulanır.
- **SQL Injection'a Karşı Parametreli Sorgular:** Tüm veritabanı sorgularında `SQLAlchemy 2.0.36` ORM veya parametreli `prepared statements` kullanılır; ham SQL string birleştirmesi kesinlikle yasaktır.
- **Pydantic Sunucu Tarafı Girdi Doğrulama:** Tüm istek gövdeleri, sorgu ve yol parametreleri `Pydantic 2.10.3` şemalarıyla (`extra="forbid"`, tip/uzunluk/aralık sınırları) sunucu tarafında doğrulanır.
- **XSS Koruması ve Dosya Güvenliği:** Kullanıcı verileri `innerHTML` ile doğrudan DOM'a yazılmaz (`textContent` / güvenli kaçışlama), güvenli HTTP/CSP başlıkları uygulanır; dosya yüklemelerinde MIME/magic bytes, boyut limiti (`<= 5 MB`) ve UUID dosya adı zorunludur.

### (ii) Performans ve Hız (Performance & Speed)
- **Veritabanı İndeksleri (`INDEX`):** Sık sorgulanan/filtrelenen sütunlara tekil ve bileşik `INDEX` eklenir (`email`, `slug`, `il/ilce/mahalle`, `store_id`, `category_id`, `(store_id, visibility_status)`, fiyat, sipariş durumu, bekleme listesi bitiş tarihi).
- **`SELECT *` Yasağı:** `SELECT *` yerine yalnızca gerekli sütunlar çekilir (`select(Model.col1, ...)` veya `load_only`); ilişkili verilerde N+1 problemi `selectinload` / `joinedload` ile önlenir.
- **Zorunlu Sayfalama (`Pagination`):** Tüm listeleme ve arama uç noktalarında sayfalama (`page`, `limit` varsayılan `20`, maks. `50`) uygulanır.
- **Önbellekleme (`Caching`):** Sık okunan kategori, konum ve vitrin verileri TTL tabanlı önbellek ile sunulur; yazma anında cache invalidation yapılır.
- **Arama İsteklerinde `Debounce`:** Ön yüz arama ve filtreleme girdilerinde en az `300 ms` `debounce` uygulanır ve bekleyen eski istekler `AbortController` ile iptal edilir.

### (iii) Kullanıcı Deneyimi (UX)
- **Sade ve Yönlendirici Türkçe Hata Mesajları:** Teknik hata kodları veya İngilizce doğrulama metinleri yerine çözüm önerisi içeren net Türkçe mesajlar gösterilir.
- **Yükleniyor (`Loading`), Başarılı (`Toast`) ve Boş Durum (`Empty State`) Geri Bildirimleri:** Her asenkron işlemde `loading`/`skeleton`, `toast` onay/uyarı bildirimi ve yönlendirici `empty state` geri bildirimi eksiksiz sağlanır.
- **Anlaşılır Alan Dili ve Erişilebilirlik:** *"Ana Vitrin"*, *"Arka Raftan Sergile"*, *"Akıllı Ürün Süzgeci"* ve *"72 Saat Bekleme Listesi"* kavramları sade Türkçe ile sunulur; klavye erişimi, anlamlı `alt`/`aria-*` nitelikleri ve `44x44 px` dokunma alanları zorunludur.

### (iv) Front-End Tasarım Kalitesi (Front-End Design Quality)
- **Mobil, Tablet ve Masaüstü Tam Uyumlu (`Responsive`) Tasarım:** `HTML5`, `CSS3`, `JavaScript ES2023+` ile `360px+` mobile-first, tüm cihazlarda taşmasız ve tutarlı yerleşim sağlanır.
- **Tutarlı Renk ve Tipografi Sistemi:** `:root` CSS değişkenleriyle ortak renk paleti, tipografi hiyerarşisi, `8px` spacing ritmi ve gölge/köşe token'ları kullanılır.
- **Erişilebilir Kontrast:** Minimum `4.5:1` (`WCAG 2.1 AA`) metin kontrastı ve görünür `:focus-visible` odak halkaları zorunludur.
- **Modüler Bileşen Yapısı:** Arayüzler temiz, tekrar kullanılabilir modüler bileşenlere ayrılır; akıcı (`150–250 ms`) mikro etkileşimler ve `prefers-reduced-motion` desteği uygulanır.
