# Faz 1 — Proje İskeleti, Veritabanı Şeması, İndeksleme ve Güvenlik Altyapısı

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Sonraki:** [`faz-2.md`](./faz-2.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 2'ye geçilir.

**Faz Hedefi:** Pazarist platformunun modüler klasör iskeletini, `.env`/`.gitignore` güvenlik temelini, `MySQL 8.0 / MariaDB 10.4.32` bağlantı ve `SQLAlchemy 2.0.36` çekirdek veritabanı şemasını (indeksler dâhil) ile `FastAPI 0.115.6` temel uygulama çatısını çalışır hâle getirmek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & Sunucu:** `Python 3.11+` (önerilen `3.12.7`), `FastAPI 0.115.6`, `Uvicorn 0.32.1`, `Pydantic 2.10.3`, `pydantic-settings 2.6.1`
- **Veritabanı & ORM:** `MySQL 8.0` / `MariaDB 10.4.32`, `SQLAlchemy 2.0.36`, `Alembic 1.14.0`, `PyMySQL 1.1.1` (`cryptography 44.0.0`)
- **Front-End İskeleti:** `HTML5`, `CSS3`, `JavaScript ES2023+`
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Proje İskeleti ve Ortam Güvenliği (`.env` & `.gitignore`)

- [ ] Kök klasör yapısını oluştur (`backend/app/{core,db,models,schemas,routers,services,utils}`, `backend/tests/`, `frontend/{assets,css,js,pages}/`, `uploads/`).
- [ ] `.gitignore` dosyasının en üstünde `.env` ve `.env.*` satırlarının yer aldığını doğrula; şablon olarak `.env.example` dosyasını (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `JWT_SECRET_KEY`, `CORS_ORIGINS`) oluştur.
- [ ] `backend/requirements.txt` (veya `pyproject.toml`) dosyasında sabit teknoloji sürümlerini (`FastAPI 0.115.6`, `Uvicorn 0.32.1`, `SQLAlchemy 2.0.36`, `Alembic 1.14.0`, `Pydantic 2.10.3`, `pydantic-settings 2.6.1`, `PyMySQL 1.1.1`, `pytest 8.3.4`, `httpx 0.28.1`) tanımla.
- [ ] `backend/app/core/config.py` içinde `pydantic-settings 2.6.1` ile `.env` değerlerini doğrulayan `Settings` sınıfını yaz; eksik gizli anahtarlarda uygulamanın güvenli şekilde hata vermesini sağla.

## 2. Veritabanı Bağlantısı ve Çekirdek Şema (`SQLAlchemy 2.0.36` + `MySQL 8.0 / MariaDB 10.4.32`)

- [ ] `backend/app/db/session.py` ve `base.py` dosyalarında bağlantı havuzu (`pool_pre_ping=True`, `pool_recycle=1800`) ve parametreli ORM session bağımlılığını (`get_db`) oluştur.
- [ ] Çekirdek veritabanı tablolarının `SQLAlchemy 2.0.36` modellerini tanımla: `users`, `stores`, `categories`, `products`, `product_images`, `smart_filter_scores`, `waitlist_items`, `carts`, `cart_items`, `orders`, `order_items`, `questions`, `reviews`, `notifications`.
- [ ] Tüm kritik sorgu sütunlarına tekil ve bileşik `INDEX` tanımları ekle (`users.email` unique, `stores.slug` unique, `stores(city, district, neighborhood)`, `products(store_id, visibility_status)`, `products.category_id`, `products.price`, `orders(user_id, status)`, `waitlist_items(user_id, unlock_at)`).
- [ ] `Alembic 1.14.0` yapılandırmasını tamamla, ilk migration dosyasını üret ve yerel `MySQL 8.0 / MariaDB 10.4.32` veritabanına uygula.
- [ ] Temel kategori ve örnek il/ilçe verilerini ekleyen tekrar çalıştırılabilir (idempotent) `seed.py` betiğini hazırla.

## 3. FastAPI Çekirdek Çatısı, Güvenlik Başlıkları ve Türkçe Hata Yönetimi

- [ ] `backend/app/main.py` içinde `FastAPI 0.115.6` uygulamasını, sıkı CORS ayarlarını ve güvenlik başlıklarını (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy`) middleware olarak ekle.
- [ ] Merkezi Türkçe hata yakalayıcılarını (`RequestValidationError`, `HTTPException`, genel istisnalar) yaz; son kullanıcıya teknik stack trace veya İngilizce hata metni yerine standart JSON Türkçe hata formatı döndür.
- [ ] `GET /api/v1/health` sağlık kontrolü uç noktasını (DB bağlantısını `SELECT 1` ile parametreli test eden) oluştur.
- [ ] Ortak sayfalama (`PaginationParams`: `page`, `limit` varsayılan `20`, maks. `50`) ve standart yanıt zarfı şemalarını (`Pydantic 2.10.3`) `backend/app/schemas/common.py` içinde tanımla.

## 4. 4 Temel İlke Doğrulaması ve Faz 1 Kapanışı

- [ ] **(i) Güvenlik:** Tüm sırlar yalnızca `.env` dosyasında; `.gitignore` doğrulandı; DB erişimi tamamen parametreli `SQLAlchemy 2.0.36` ORM üzerinden; `Pydantic 2.10.3` ile `extra="forbid"` doğrulama aktif; güvenlik HTTP başlıkları eklendi.
- [ ] **(ii) Performans ve Hız:** Tüm çekirdek tablolarda `INDEX` tanımları tamamlandı; `SELECT *` kullanılmıyor; ortak sayfalama (`pagination`) ve DB bağlantı havuzu yapılandırıldı.
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Merkezi hata yakalayıcı tüm doğrulama ve sunucu hatalarını sade, yönlendirici Türkçe mesajlara dönüştürüyor.
- [ ] **(iv) Front-End Tasarım Kalitesi:** `frontend/` altında `HTML5`, `CSS3`, `JavaScript ES2023+` modüler klasör yapısı ve başlangıç `index.html` iskeleti hazırlandı.
- [ ] `pytest 8.3.4` + `httpx 0.28.1` ile sağlık kontrolü, Türkçe hata formatı ve DB bağlantı testlerini yazıp çalıştır.
- [ ] Tamamlanan maddeleri `[x]` ile işaretle, `.env` dosyasının `git status` içinde görünmediğini doğrula ve `feat(core): setup project skeleton, db schema, indexes and security base` mesajıyla GitHub'a commit/push yap.
