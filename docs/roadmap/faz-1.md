# Faz 1 — Çekirdek Altyapı, İlişkisel Veritabanı ve Kimlik Doğrulama (Auth & RBAC)

> **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.agent/rules/pazarist-rules.md`](../../.agent/rules/pazarist-rules.md) | **Sonraki:** [`faz-2.md`](./faz-2.md)

**Faz Hedefi:** Pazarist platformunun sürdürülebilir klasör yapısını, `PostgreSQL 16.6` ilişkisel veritabanı şemasını, `FastAPI 0.115.6` güvenli kimlik doğrulama/RBAC servislerini ve `Next.js 15.1.3` tabanlı temel tasarım sistemini çalışır hâle getirmek.

---

## 1. Proje İskeleti ve Geliştirme Ortamı

- [ ] Kök proje yapısını oluştur (`backend/`, `web/`, `mobile/` iskeleti, `docs/`) ve `.env.example` şablon dosyalarını tanımla.
- [ ] Python `3.12.7` + `uv 0.5.11` ile `backend/pyproject.toml` bağımlılıklarını (`FastAPI 0.115.6`, `Uvicorn 0.32.1`, `SQLAlchemy 2.0.36`, `asyncpg 0.30.0`, `Alembic 1.14.0`, `Pydantic 2.10.3`, `PyJWT 2.10.1`, `argon2-cffi 23.1.0`) sabitle.
- [ ] `Docker Compose 2.30.3` ile `PostgreSQL 16.6` ve `FastAPI` yerel geliştirme servislerini tek komutla çalışır hâle getir.
- [ ] Sağlık kontrolü uç noktasını (`GET /api/v1/health`) ve `pydantic-settings` tabanlı ortam yapılandırmasını yaz.

## 2. İlişkisel SQL Veritabanı Şeması (`PostgreSQL 16.6` + `Alembic 1.14.0`)

- [ ] `users` tablosunu tanımla (`id`, `email` unique, `password_hash`, `full_name`, `role`: `esnaf | alici | admin`, `is_active`, `created_at`).
- [ ] `stores` tablosunu tanımla (`id`, `owner_id` FK, `name`, `slug` unique, `tagline`, `description`, `district`, `address`, `phone`, `logo_url`, `cover_url`, `is_published`, `created_at`).
- [ ] `categories`, `products` (`price NUMERIC(10,2)`, `stock_quantity`, `visibility_status`: `vitrin | arka_raf | depo_gizli | taslak`, `shelf_note`) ve `product_images` tablolarını tanımla.
- [ ] Sık sorgulanacak alanlara indeks ekle (`stores.slug`, `products.store_id`, `products.category_id`, `(store_id, visibility_status)`).
- [ ] İlk `Alembic 1.14.0` migration dosyasını üret ve temel kategori tohumlama (`seed`) betiğini hazırla.

## 3. Kimlik Doğrulama ve Rol Bazlı Yetkilendirme (Auth & RBAC)

- [ ] `argon2-cffi 23.1.0` ile parola özetleme/doğrulama ve `PyJWT 2.10.1` ile kısa ömürlü Access Token (15 dk) + Refresh Token (7 gün) servisini geliştir.
- [ ] `/api/v1/auth/register`, `/login`, `/refresh`, `/logout` ve `/me` uç noktalarını `Pydantic 2.10.3` (`extra="forbid"`) doğrulamasıyla uygula.
- [ ] Web istemcisi için Refresh Token'ı `HttpOnly`, `Secure`, `SameSite=Lax` çerezinde döndür ve CSRF/CORS kurallarını yapılandır.
- [ ] `require_role("esnaf")` ve sahiplik doğrulama bağımlılıklarını (`Depends`) oluştur (endpoint & veri katmanı RBAC/RLS temeli).

## 4. Web İskeleti, Tasarım Sistemi ve Giriş/Kayıt Arayüzü (`Next.js 15.1.3`)

- [ ] `Node.js 22.12.0 LTS` + `npm 10.9.2` ile `Next.js 15.1.3`, `React 19.0.0`, `TypeScript 5.7.2`, `Tailwind CSS 3.4.17`, `TanStack Query 5.62.7` ve `Zod 3.24.1` kurulumunu yap.
- [ ] `tailwind.config.ts` içinde Pazarist tasarım sistemi token'larını (yerel çarşı/butik renk paleti, tipografi ölçeği, `8px` spacing, radius/gölge) tanımla.
- [ ] Modüler çekirdek UI bileşenlerini oluştur (`Button`, `Input`, `Card`, `Badge`, `Toast`, `Skeleton`) — Mobile-First ve `WCAG 2.1 AA` odak/kontrast uyumlu.
- [ ] Esnaf ve Alıcı rol seçimi destekli `/giris` ve `/kayit` sayfalarını, anlık `Zod` doğrulaması, yükleme (loading) ve anlaşılır Türkçe hata mesajlarıyla tamamla.

## 5. Faz 1 — 4 Temel İlke Doğrulaması ve GitHub Kapanışı

- [ ] **(i) Güvenlik:** Gizli anahtarlar/parolalar yalnızca `.env` dosyasında; tüm sorgular SQL Injection'a karşı parametreli `SQLAlchemy 2.0.36` ORM (prepared statements) ve tüm girdiler sunucu tarafında `Pydantic 2.10.3` ile doğrulanmış durumda.
- [ ] **(ii) Performans ve Hız:** Sık sorgulanan sütunlarda indeksler tanımlı; `SELECT *` yerine yalnızca gerekli sütunlar çekiliyor (`load_only` / açık kolon seçimi) ve listelerde sayfalama altyapısı hazır.
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Tüm hata mesajları anlaşılır Türkçe; yükleniyor (`loading`/`skeleton`), başarılı (`toast`) ve boş durum (`empty state`) geri bildirimleri eksiksiz çalışıyor.
- [ ] **(iv) Front-End Tasarım Kalitesi:** `HTML5/CSS3/ES2023+`, `Next.js 15.1.3`, `Tailwind CSS 3.4.17` arayüzü mobil ve masaüstü uyumlu (`responsive`), tutarlı renk/tipografi hiyerarşili ve modüler bileşenlerle temiz kodlanmış durumda.
- [ ] `pytest 8.3.4` + `httpx 0.28.1` ile Auth, RBAC ve yetkisiz erişim (`401/403`) testlerini yaz ve geçir.
- [ ] `.env` ve `.env.*` dosyalarının `.gitignore` kapsamında kaldığını doğrula ve tüm faz adımlarını `[x]` ile işaretle.
- [ ] Conventional Commits (`feat(core): ...`, `feat(auth): ...`, `feat(web): ...`) ile GitHub'a commit ve push yap.
