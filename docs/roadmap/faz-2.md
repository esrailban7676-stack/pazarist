# Faz 2 — Kimlik Doğrulama (Kayıt/Giriş), JWT Oturum Yönetimi ve Rol Bazlı Yetkilendirme

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-1.md`](./faz-1.md) | **Sonraki:** [`faz-3.md`](./faz-3.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 3'e geçilir.

**Faz Hedefi:** `FastAPI 0.115.6` üzerinde güvenli kullanıcı kayıt/giriş akışını, `Argon2id` parola özetlemeyi, `PyJWT 2.10.1` ile Access/Refresh JWT oturum yönetimini ve **Esnaf / Müşteri / Admin** rol bazlı yetkilendirme (RBAC) katmanını tamamlamak.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & Güvenlik:** `Python 3.11+`, `FastAPI 0.115.6`, `Pydantic 2.10.3`, `PyJWT 2.10.1`, `argon2-cffi 23.1.0`
- **Veritabanı & ORM:** `MySQL 8.0` / `MariaDB 10.4.32`, `SQLAlchemy 2.0.36`
- **Front-End Uyumluluk:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Auth API istemci sözleşmesi)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Parola Güvenliği ve JWT Servis Katmanı

- [x] `backend/app/core/security.py` içinde `argon2-cffi 23.1.0` ile `hash_password` ve `verify_password` yardımcılarını yaz; parola karmaşıklık kuralını (en az 8 karakter, harf + rakam) uygula.
- [x] `PyJWT 2.10.1` ile kısa ömürlü `Access Token` (15–30 dk) ve uzun ömürlü `Refresh Token` (7 gün, `jti` benzersiz kimlikli) üretim/doğrulama fonksiyonlarını yaz; gizli anahtarları yalnızca `.env` üzerinden oku.
- [x] Token iptali (logout / şifre değişikliği) için `revoked_tokens` tablosu (veya TTL önbellekli iptal kontrolü) ile süresi dolmuş/iptal edilmiş token'ları reddeden mekanizmayı ekle.
- [x] Hatalı giriş denemelerine karşı temel hız sınırlama (brute-force koruması) ve hesap pasiflik (`is_active`) kontrolü uygula.

## 2. Kimlik Doğrulama Uç Noktaları (`/api/v1/auth`)

- [x] `Pydantic 2.10.3` (`extra="forbid"`) ile `RegisterRequest`, `LoginRequest`, `TokenResponse`, `UserPublicResponse` ve `ChangePasswordRequest` şemalarını tanımla.
- [x] `POST /api/v1/auth/register` uç noktasını yaz: e-posta normalizasyonu, benzersizlik kontrolü, `Müşteri` veya `Esnaf` rol seçimi (`Admin` rolü dış kayıtla alınamaz!) ve güvenli parola kaydı.
- [x] `POST /api/v1/auth/login` uç noktasını yaz: sabit zamanlı parola doğrulama, e-posta/şifre hatasında hesap sızdırmayan genel Türkçe hata mesajı (*"E-posta adresi veya parola hatalı."*), Access Token döndürme ve Refresh Token'ı `HttpOnly` + `SameSite=Lax` çerezinde (veya güvenli payload'da) sunma.
- [x] `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` ve `PATCH /api/v1/auth/password` uç noktalarını tamamla.

## 3. Rol Bazlı Yetkilendirme (RBAC: Esnaf / Müşteri / Admin)

- [x] `backend/app/core/dependencies.py` içinde `get_current_user` bağımlılığını yaz (`SELECT *` yerine yalnızca gerekli kullanıcı sütunlarını `load_only` / açık kolon seçimiyle çek).
- [x] `require_roles("esnaf")`, `require_roles("musteri")`, `require_roles("admin")` ve çoklu rol kabul eden `require_roles("esnaf", "admin")` FastAPI `Depends` yardımcılarını geliştir.
- [x] Kaynak sahipliği doğrulama (`verify_ownership`) yardımcı desenini oluştur; bir esnafın başka esnafın verisine erişmesini (IDOR) engelleyen standart `403 Forbidden` Türkçe hata yanıtını tanımla.
- [x] Admin tarafından kullanıcı listeleme (`GET /api/v1/admin/users`, zorunlu sayfalama) ve hesap aktif/pasif yapma (`PATCH /api/v1/admin/users/{id}/status`) uç noktalarını ekle.

## 4. 4 Temel İlke Doğrulaması ve Faz 2 Kapanışı

- [x] **(i) Güvenlik:** Parolalar `Argon2id` ile hash'leniyor; JWT gizli anahtarı `.env`'den okunuyor; dışarıdan `admin` kaydı kapalı; tüm sorgular parametreli `SQLAlchemy 2.0.36`; tüm istekler `Pydantic 2.10.3` ile doğrulanıyor.
- [x] **(ii) Performans ve Hız:** `users.email` unique `INDEX` üzerinden hızlı sorgulama yapılıyor; `SELECT *` yerine yalnızca gerekli kolonlar çekiliyor; admin kullanıcı listesinde zorunlu `pagination` uygulanıyor.
- [x] **(iii) Kullanıcı Deneyimi (UX):** Eksik parola, geçersiz e-posta, süresi dolmuş oturum ve yetkisiz erişim durumlarında yönlendirici Türkçe hata mesajları dönüyor.
- [x] **(iv) Front-End Tasarım Kalitesi:** Front-end oturum yönetimi için temiz JSON sözleşmesi ve `frontend/js/api/auth.js` istemci yardımcısının iskeleti hazırlandı (XSS riskli `localStorage` ham HTML basımı yok).
- [x] `pytest 8.3.4` + `httpx 0.28.1` ile kayıt, giriş, token yenileme, çıkış sonrası token reddi, rol ihlali (`403`) ve geçersiz token (`401`) testlerini yazıp geçir.
- [x] Tamamlanan maddeleri `[x]` işaretle ve `feat(auth): implement jwt authentication and rbac for esnaf, musteri, admin` mesajıyla GitHub'a commit/push yap.
