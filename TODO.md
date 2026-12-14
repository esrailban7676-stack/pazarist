# Pazarist — Proje Görev ve Yol Haritası Özeti (`TODO.md`)

> **Proje Makalesi:** [`PROJE_MAKALESI.md`](./PROJE_MAKALESI.md) | **Ana Yol Haritası & Sürümler:** [`docs/roadmap/README.md`](./docs/roadmap/README.md) | **Zorunlu Kurallar:** [`.agent/rules/pazarist-rules.md`](./.agent/rules/pazarist-rules.md)

Bu dosya, Pazarist projesinin yol haritası yapısının hızlı özetini sunar. Bağlam (token) verimliliği için tüm görev detayları `docs/roadmap/` altındaki **4 ayrı faz dosyasına** bölünmüştür; geliştirme sırasında yalnızca aktif faz dosyası açılır.

---

## Faz Özeti ve Dosya Bağlantıları

| Faz | Kapsam | Aktif Dosya | Durum |
| :--- | :--- | :--- | :--- |
| **Faz 1** | Çekirdek Altyapı, `PostgreSQL 16.6` Veritabanı, `FastAPI 0.115.6` Auth/RBAC ve `Next.js 15.1.3` Tasarım Sistemi | [`docs/roadmap/faz-1.md`](./docs/roadmap/faz-1.md) | ⬜ Planlandı |
| **Faz 2** | Esnaf Dijital Vitrinleri (`/magaza/[slug]`), Ürün CRUD, Görünürlük Yönetimi ve "Arka Raftan Vitrine" Kurgusu | [`docs/roadmap/faz-2.md`](./docs/roadmap/faz-2.md) | ⬜ Planlandı |
| **Faz 3** | Türkçe Tam Metin Arama/Filtreleme (`pg_trgm`), `Pillow 11.0.0` WebP/EXIF Hattı ve `Expo SDK 52` Mobil Uygulama | [`docs/roadmap/faz-3.md`](./docs/roadmap/faz-3.md) | ⬜ Planlandı |
| **Faz 4** | `Redis 7.4.1` Cache & Rate Limit, `Nginx 1.27.3` TLS 1.3, OWASP/E2E/Yük Testleri, `Lighthouse >= 90` ve CI/CD Yayın | [`docs/roadmap/faz-4.md`](./docs/roadmap/faz-4.md) | ⬜ Planlandı |

---

## Zorunlu 4 Temel İlke ve Çalışma Kuralları

Tüm fazlarda bağlayıcı ayrıntılı kurallar [`.agent/rules/pazarist-rules.md`](./.agent/rules/pazarist-rules.md) dosyasında tanımlıdır:

- **(i) Güvenlik:** Gizli anahtarlar/parolalar yalnızca `.env` içinde; tüm sorgularda SQL Injection'a karşı parametreli sorgular (`prepared statements` / `SQLAlchemy 2.0.36`), sunucu taraflı `Pydantic 2.10.3` validasyonu, XSS/CSRF koruması ve RBAC/RLS yetkilendirmesi.
- **(ii) Performans ve Hız:** Sık sorgulanan sütunlarda veritabanı indeksi, `SELECT *` yerine sadece gerekli sütunları çekme, N+1 ve re-render önleme, `WebP`/lazy-load görsel optimizasyonu, `Redis` + `TanStack Query` önbellekleme ve zorunlu sayfalama (pagination).
- **(iii) Kullanıcı Deneyimi (UX):** Teknik kod yerine anlaşılır Türkçe hata mesajları; yükleniyor (`loading`/`skeleton`), başarılı (`toast`) ve boş durum (`empty state`) geri bildirimleri; Mobile-First ve `WCAG 2.1 AA` erişilebilir tasarım.
- **(iv) Front-End Tasarım Kalitesi:** Mobil ve masaüstü uyumlu (`responsive`) düzen, Web (`Tailwind CSS 3.4.17`) ve Mobil (`NativeWind 4.1.23`) ortak renk/tipografi/spacing token'ları, zarif mikro etkileşimler ve modüler bileşen mimarisi.
