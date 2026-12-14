# Pazarist — Ana Yol Haritası ve Teknoloji Standartları

> **Proje Özeti Belgesi:** [`../../PROJE_MAKALESI.md`](../../PROJE_MAKALESI.md) | **Zorunlu Kurallar:** [`../../.agent/rules/pazarist-rules.md`](../../.agent/rules/pazarist-rules.md)

**Pazarist**, küçük esnaflara kendine ait dijital mağaza/mini web sitesi ve mobil uygulama alanı sunarak dükkânda arka raflarda/depoda kalan veya fiziksel vitrine çıkmayan ürünleri dâhil tüm envanterini görünür kılan çok platformlu bir pazar yeri ve vitrin platformudur.

---

## 1. Sabitlenmiş Teknoloji Yığını ve Net Sürüm Numaraları

Bağlam tutarlılığı, tekrarlanabilir kurulum ve sürdürülebilirlik için projede kullanılacak tüm teknolojiler aşağıdaki **kesin sürümlerle** sabitlenmiştir:

| Kategori | Teknoloji | Sabit Sürüm | Kullanım Amacı |
| :--- | :--- | :--- | :--- |
| **Dil (Backend)** | Python | `3.12.7` | Sunucu tarafı API, iş mantığı ve görsel işleme servisleri |
| **Dil (Frontend & Mobil)** | TypeScript | `5.7.2` | Web ve mobil istemcilerde ortak tip güvenliği |
| **Dil (İşaretleme & Sorgu)** | HTML5 / CSS3 / SQL | Standart / `PostgreSQL 16` | Semantik web arayüzü ve ilişkisel veri sorgulama |
| **Framework (Backend)** | FastAPI + Uvicorn | `0.115.6` / `0.32.1` | Asenkron REST API, otomatik OpenAPI (`/docs`) ve ASGI sunucu |
| **Framework (Web Frontend)** | Next.js (App Router) + React | `15.1.3` / `19.0.0` | SEO dostu SSR esnaf mini web siteleri (`/magaza/[slug]`) ve yönetim paneli |
| **Framework (Mobil Uygulama)** | React Native + Expo SDK + Expo Router | `0.76.5` / `52.0.0` / `4.0.15` | Android & iOS ortak kod tabanlı esnaf ve alıcı mobil uygulaması |
| **Veritabanı (İlişkisel SQL)** | PostgreSQL (`pg_trgm`, `unaccent`) | `16.6` | Ana ilişkisel veritabanı ve Türkçe toleranslı tam metin arama |
| **ORM & Migration** | SQLAlchemy + asyncpg + Alembic | `2.0.36` / `0.30.0` / `1.14.0` | Asenkron SQL erişimi, N+1 kontrolü ve şema sürümleme |
| **Önbellek & Hız Sınırı** | Redis + `redis-py` | `7.4.1` / `5.2.1` | Sıcak vitrin verisi önbellekleme, rate limiting ve token iptal listesi |
| **Auth & Güvenlik** | PyJWT + `argon2-cffi` + Pydantic + Expo SecureStore | `2.10.1` / `23.1.0` / `2.10.3` / `14.0.0` | Access/Refresh JWT, Argon2id parola özetleme, girdi doğrulama ve mobil güvenli depolama |
| **UI / Styling (Web & Mobil)** | Tailwind CSS + NativeWind + Lucide React | `3.4.17` / `4.1.23` / `0.468.0` | Web ve mobilde ortak tasarım sistemi token'ları, responsive düzen ve ikon seti |
| **Veri & Medya Yardımcıları** | TanStack Query + Zod + Pillow + `@shopify/flash-list` | `5.62.7` / `3.24.1` / `11.0.0` / `1.7.2` | İstemci önbelleği, form doğrulama, WebP/EXIF görsel işleme ve 60 FPS mobil liste |
| **Paket Yöneticisi (Python)** | `uv` (yedek: `pip`) | `0.5.11` (`pip 24.3.1`) | Hızlı, kilit dosyalı (`uv.lock`) Python bağımlılık yönetimi |
| **Paket Yöneticisi (Web & Mobil)** | `npm` (`Node.js LTS`) | `10.9.2` (`Node.js 22.12.0`) | Kilit dosyalı (`package-lock.json`) JavaScript/TypeScript bağımlılık yönetimi |
| **Test & Kalite Araçları** | pytest + httpx + Playwright + Locust + Ruff + Bandit | `8.3.4` / `0.28.1` / `1.49.1` / `2.32.4` / `0.8.4` / `1.8.0` | Birim, entegrasyon, E2E, yük testi ve statik güvenlik/kod analizi |
| **Altyapı & Dağıtım** | Docker + Docker Compose + Nginx + GitHub Actions | `27.4.0` / `2.30.3` / `1.27.3` / Güncel | Konteynerizasyon, TLS 1.3 ters vekil, Brotli/Gzip ve otomatik CI/CD |

---

## 2. Token Dostu Faz Haritası

Bağlam penceresinin gereksiz yere şişmesini önlemek amacıyla geliştirme süreci **4 bağımsız ve izole faza** bölünmüştür. Çalışma sırasında yalnızca aktif faz dosyası okunur ve her tamamlanan adım `- [x]` ile işaretlenir:

| Faz | Faz Başlığı | Odak Alanı | Dosya Bağlantısı | Durum |
| :--- | :--- | :--- | :--- | :--- |
| **Faz 1** | Çekirdek Altyapı, Veritabanı ve Kimlik Doğrulama | Repo/Docker iskeleti, PostgreSQL şeması, Auth/RBAC, tasarım sistemi temeli | [`docs/roadmap/faz-1.md`](./faz-1.md) | ⬜ Planlandı |
| **Faz 2** | Esnaf Dijital Vitrinleri, Ürün Listeleme ve Arka Raftan Vitrine | Mağaza/Ürün CRUD, `/magaza/[slug]` mini web sitesi, görünürlük yönetimi, esnaf paneli | [`docs/roadmap/faz-2.md`](./faz-2.md) | ⬜ Planlandı |
| **Faz 3** | Gelişmiş Arama/Filtreleme, Görsel Optimizasyon ve Mobil Uygulama | Türkçe tam metin arama, WebP/EXIF görsel hattı, favori/takip, Android & iOS mobil uygulama | [`docs/roadmap/faz-3.md`](./faz-3.md) | ⬜ Planlandı |
| **Faz 4** | Güvenlik Sertleştirme, Performans Optimizasyonu, Test ve Canlı Yayın | Redis cache & rate limit, Nginx TLS 1.3, E2E/yük/OWASP testleri, Lighthouse >= 90, CI/CD | [`docs/roadmap/faz-4.md`](./faz-4.md) | ⬜ Planlandı |

---

## 3. Tüm Fazlarda Geçerli Çalışma Disiplini

- **4 Temel İlke:** Her fazda **(i) Güvenlik**, **(ii) Performans ve Hız**, **(iii) Kullanıcı Deneyimi (UX)** ve **(iv) Front-End Tasarım Kalitesi** kuralları [`.agent/rules/pazarist-rules.md`](../../.agent/rules/pazarist-rules.md) doğrultusunda uygulanır.
- **Token Tasarrufu:** Yalnızca aktif faz dosyası bağlama alınır; diğer faz dosyaları ihtiyaç olmadıkça okunmaz.
- **GitHub & Conventional Commits:** Her anlamlı adım sonrasında `.env` gizliliği doğrulanır ve `feat:`, `docs:`, `fix:`, `refactor:`, `test:` önekleriyle GitHub'a düzenli commit/push yapılır.
