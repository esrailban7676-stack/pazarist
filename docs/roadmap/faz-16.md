# Faz 16 — PWA (Ana Ekrana Ekleme / Çevrimdışı Önbellek), Erişilebilirlik Denetimi ve Canlı Yayın (Deployment) Hazırlığı

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-15.md`](./faz-15.md) | **Sonraki:** [`faz-17.md`](./faz-17.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. PWA ve canlı yayın altyapısı (`v2.0`) doğrulandıktan sonra yeni bir sohbette sosyal etki ve mahalle kültürü fazlarına (Faz 17 – Faz 20) geçilir.

**Faz Hedefi:** Ekstra mobil mağaza kurulum maliyeti olmadan Pazarist web uygulamasını telefon ana ekranına kurulabilir **PWA (Progressive Web App)** hâline getirmek; kapsamlı erişilebilirlik/performans denetimi, veritabanı yedekleme otomasyonu ve üretim (production) canlı yayın yapılandırmasıyla projeyi eksiksiz teslim etmek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Front-End & PWA:** `HTML5`, `CSS3`, `JavaScript ES2023+`, Web App Manifest (`manifest.webmanifest`), Service Worker API
- **Backend & Üretim Sunucusu:** `Python 3.11+`, `FastAPI 0.115.6`, `Uvicorn 0.32.1`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`
- **Veritabanı & Operasyon:** `MySQL 8.0` / `MariaDB 10.4.32` (`mysqldump` yedekleme/geri yükleme betiği)
- **Test & Kalite:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Progressive Web App (PWA) ve Çevrimdışı Dayanıklılık

- [ ] `frontend/manifest.webmanifest` dosyasını oluştur: Pazarist uygulama adı, tema rengi, `display: standalone`, Türkçe açıklama ve çok boyutlu uygulama ikonları (`192x192`, `512x512`).
- [ ] `frontend/sw.js` Service Worker dosyasını yaz: statik tasarım sistemi varlıklarını (`CSS`, `JS`, ikonlar) önbellekle, API çağrılarında **Network-First** stratejisi uygula ve internet kesildiğinde anlaşılır Türkçe **Çevrimdışı Sayfası (`offline.html`)** göster.
- [ ] Esnaf ve müşteriler için abartısız, kapatılabilir **"Ana Ekrana Ekle"** yönlendirme banner'ını ekle.

## 2. Kapsamlı Erişilebilirlik (`WCAG 2.1 AA`), Performans ve Tam Regresyon Testi

- [ ] Faz 11–16 modülleri dâhil tüm uç noktalar için tam regresyon test paketini (`pytest 8.3.4` + `httpx 0.28.1`) çalıştır ve %100 geçiş sağla.
- [ ] Tüm HTML sayfalarında semantik başlık sırası (`h1` → `h2` → `h3`), klavye ile tam gezinme (`Tab`/`Escape`), modal odak hapsi (focus trap), `alt` metinleri ve minimum `4.5:1` kontrast denetimini doğrula.
- [ ] Üretim statik dosyaları için `Cache-Control` başlıklarını, Gzip/Brotli sıkıştırmayı ve görsel `lazy-loading` performansını doğrula.

## 3. Canlı Yayın (Deployment), Yedekleme ve Final Teslim Paketi

- [ ] Üretim ortamı yapılandırma şablonlarını hazırla: `.env.production.example`, çok işçili `Uvicorn 0.32.1` başlatma komutu ve HTTPS/güvenlik başlıklarını içeren ters vekil (Nginx/Caddy) örnek yapılandırması.
- [ ] `MySQL 8.0 / MariaDB 10.4.32` için tarih damgalı veritabanı yedekleme ve geri yükleme betiğini (`scripts/backup_db.ps1` / `scripts/backup_db.sh`) hassas bilgileri yalnızca `.env`'den okuyacak şekilde oluştur.
- [ ] Canlı sağlık ve sistem durumu kontrol listesini (`docs/CANLI_YAYIN_REHBERI.md`) ve son kullanıcı / esnaf kullanım kılavuzunu tamamla.
- [ ] `TODO.md` ve `docs/roadmap/README.md` içindeki Faz 11–16 (`v2.0`) ilerleme tablosunu güncelleyip tamamlandığını işaretle.

## 4. 4 Temel İlke Final Doğrulaması ve Proje Kapanışı

- [ ] **(i) Güvenlik:** `.env` ve `.env.*` dosyaları kesinlikle repoda yok; üretim HTTPS/CSP/CORS/rate-limit/audit-log/JWT/RBAC/SQLi/XSS kontrollerinin tamamı doğrulandı.
- [ ] **(ii) Performans ve Hız:** Tüm 16 fazda veritabanı indeksleri, `SELECT *` yasağı, sayfalama, önbellekleme, `debounce` ve PWA statik varlık önbelleği doğrulandı.
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Çevrimdışı durum dâhil tüm senaryolarda sade Türkçe mesajlar, `loading`, `toast` ve `empty state` akışları eksiksiz çalışıyor.
- [ ] **(iv) Front-End Tasarım Kalitesi:** Mobil (`360px+`), tablet (`768px+`) ve masaüstü (`1440px+`) ekranlarda kusursuz responsive düzen, tutarlı tasarım sistemi, `WCAG 2.1 AA` erişilebilirlik ve PWA kurulumu doğrulandı.
- [ ] Tüm `[ ]` maddelerini `[x]` olarak işaretle ve `chore(release): add PWA support, accessibility audit, backup scripts and production deployment` mesajıyla GitHub'a commit/push yap.
