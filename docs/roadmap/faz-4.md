# Faz 4 — Güvenlik Sertleştirme, Performans Optimizasyonu, Kapsamlı Test ve Canlı Yayın

> **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.agent/rules/pazarist-rules.md`](../../.agent/rules/pazarist-rules.md) | **Önceki:** [`faz-3.md`](./faz-3.md)

**Faz Hedefi:** Pazarist'i `Redis 7.4.1` önbellekleme ve hız sınırlama, `Nginx 1.27.3` TLS 1.3 güvenlik başlıkları, otomatik E2E/yük/OWASP testleri, `Lighthouse >= 90` performans cilası ve CI/CD dağıtımıyla üretime ve akademik sunuma hazır hâle getirmek.

---

## 1. Önbellekleme, Hız Sınırlama ve Üretim Ağ Güvenliği

- [ ] `Redis 7.4.1` (`redis-py 5.2.1`) entegrasyonunu ekle: kategoriler, popüler mağazalar ve vitrin sorguları için TTL önbellekleme + yazma anında otomatik önbellek temizleme (cache invalidation).
- [ ] `Redis` tabanlı sliding-window rate limiting uygula (`/auth/login` dakikada maks. 5 deneme, genel API dakikada 120 istek, medya yükleme saatte 60 dosya) ve çıkış yapılan Refresh Token'ları kara listeye al.
- [ ] `Nginx 1.27.3` ters vekil yapılandırmasını tamamla: HTTPS (TLS 1.3), Brotli/Gzip sıkıştırma, `WebP` statik medya önbelleği (`immutable`) ve zorunlu güvenlik başlıkları (`HSTS`, `CSP`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).
- [ ] Üretimde yapısal JSON loglama (`structlog`) ve kişisel veri/token maskelemesi ekle; hata yanıtlarından stack trace sızıntısını tamamen kapat.

## 2. Kapsamlı Otomatik Testler ve Güvenlik Denetimi

- [ ] Backend test kapsamasını `pytest 8.3.4` + `httpx 0.28.1` ile `>= %85` düzeyine çıkar (Auth, RBAC/IDOR, CRUD, arama, medya, cache).
- [ ] `Playwright 1.49.1` ile uçtan uca (E2E) web senaryolarını otomatikleştir: esnaf kayıt → mağaza kurma → vitrin & arka raf ürünü ekleme → alıcı arama/filtreleme → mağaza vitrini doğrulama.
- [ ] `Locust 2.32.4` ile 200+ eşzamanlı kullanıcı yük testini çalıştır; `PostgreSQL 16.6` `EXPLAIN ANALYZE` incelemesiyle vitrin/arama API'lerinde `p95 < 250 ms` ve hata oranı `< %0.5` hedefini doğrula.
- [ ] OWASP Top 10 kontrol listesini tamamla; `Ruff 0.8.4`, `Bandit 1.8.0`, `pip-audit 2.7.x` ve `npm audit` taramalarında sıfır kritik/yüksek açık bırak.

## 3. UX, Erişilebilirlik (a11y) ve Front-End Tasarım Cilası

- [ ] `Google Lighthouse 12` denetimiyle mobil ve masaüstü skorlarını doğrula: Performans `>= 90`, Erişilebilirlik `>= 95`, En İyi Uygulamalar `>= 95`, SEO `>= 95` (`LCP < 2.5 sn`, `INP < 200 ms`, `CLS < 0.1`).
- [ ] `axe-core` ile `WCAG 2.1 AA` erişilebilirlik denetimini tamamla; özel 404/500/çevrimdışı hata ekranları ve `prefers-reduced-motion` desteğini ekle.
- [ ] Esnaf mini web sitesi (`/magaza/[slug]`) için dinamik Open Graph (`og:title`, `og:description`, `og:image`) meta etiketlerini ekle (WhatsApp/sosyal medya zengin paylaşım önizlemesi).
- [ ] Chrome, Firefox, Safari, Edge ve 360px–1440px ekranlarda çapraz tarayıcı/cihaz piksel doğrulaması ile mobil Hermes üretim derlemesinde 60 FPS akıcılığı doğrula.

## 4. Faz 4 — 4 Temel İlke Doğrulaması, CI/CD ve Akademik Sunum Kapanışı

- [ ] **(i) Güvenlik:** `.env` gizliliği, parametreli sorgular (SQLi koruması), sunucu taraflı validasyon, `Redis 7.4.1` rate limiting, `Nginx 1.27.3` TLS 1.3 + `HSTS`/`CSP` başlıkları ve OWASP/Bandit/audit taramalarında sıfır kritik açık doğrulandı.
- [ ] **(ii) Performans ve Hız:** `EXPLAIN ANALYZE` ile indeks kullanımı ve `SELECT *` yasağı doğrulandı; tüm listelerde sayfalama, `Redis` önbellekleme, `Locust` `p95 < 250 ms` ve `Lighthouse >= 90` hedefleri sağlandı.
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Tüm hata ekranları anlaşılır Türkçe; yükleniyor, başarılı ve boş durum geri bildirimleri ile `WCAG 2.1 AA` erişilebilirlik doğrulandı.
- [ ] **(iv) Front-End Tasarım Kalitesi:** Mobil ve masaüstü çapraz tarayıcı responsive uyumluluğu, tutarlı renk/tipografi hiyerarşisi, modüler bileşen temizliği ve Open Graph paylaşım önizlemeleri tamamlandı.
- [ ] `GitHub Actions` CI/CD iş akışını kur (her PR/push'ta lint, güvenlik taraması, `pytest`, `TypeScript --noEmit`, `Next.js build` ve `Playwright`).
- [ ] Üretim `Docker Compose 2.30.3` dağıtımını, günlük otomatik `pg_dump` yedekleme betiğini ve `EAS Build` mobil test paketini (Android APK / iOS) hazırla.
- [ ] Gerçekçi yerel esnaf örnek veri setini (seed), test/Lighthouse raporlarını ve canlı akademik demo senaryosunu hazırla.
- [ ] Tüm görevleri `[x]` ile işaretle ve Conventional Commits (`feat(infra): ...`, `test(e2e): ...`, `docs(release): ...`) ile final push işlemini tamamla.
