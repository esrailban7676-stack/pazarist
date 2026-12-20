# Pazarist — Canlı Yayın (Deployment), Sağlık Kontrolü ve Kullanım Rehberi

Bu rehber, **Pazarist (v2.0)** platformunun üretim ortamına alınması, sağlık kontrolleri, veritabanı yedekleme otomasyonu ve son kullanıcı / esnaf kullanım akışları için hazırlanmıştır.

---

## 1. Üretim Ortamı Kurulumu ve Başlatma

1. **Ortam Değişkenlerini Hazırlayın:**
   ```bash
   cp .env.production.example .env
   ```
   - `APP_ENV=production` ve `APP_DEBUG=false` değerlerini koruyun.
   - `JWT_SECRET_KEY` için en az 48 karakterlik rastgele bir anahtar üretin (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
   - `CORS_ORIGINS` alanına yalnızca canlı HTTPS alan adınızı yazın (asla `*` kullanmayın).

2. **Veritabanı Migrasyonlarını Uygulayın (`Alembic 1.14.0`):**
   ```bash
   cd backend
   alembic upgrade head
   ```

3. **Çok İşçili `Uvicorn 0.32.1` Sunucusunu Başlatın:**
   ```bash
   cd backend
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 4 --proxy-headers --forwarded-allow-ips="127.0.0.1"
   ```

4. **Ters Vekil (Nginx veya Caddy) Yapılandırması:**
   - Nginx için [`deploy/nginx.conf.example`](../deploy/nginx.conf.example)
   - Caddy için [`deploy/Caddyfile.example`](../deploy/Caddyfile.example)
   - HTTPS, Gzip/Brotli sıkıştırma, `sw.js` için `no-cache` ve statik varlıklar için `Cache-Control` başlıkları bu dosyalarda hazırdır.

---

## 2. Canlı Sağlık ve Sistem Durumu Kontrol Listesi

- [ ] `GET /api/v1/health` uç noktası `200 OK` ve `{"success": true}` döndürüyor.
- [ ] HTTPS sertifikası geçerli ve HTTP istekleri otomatik olarak HTTPS'e yönlendiriliyor.
- [ ] Yanıt başlıklarında `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` ve `Content-Security-Policy` mevcut.
- [ ] `manifest.webmanifest` ve `sw.js` erişilebilir; tarayıcıda **Ana Ekrana Ekle** (PWA) kurulumu çalışıyor ve ağ kesildiğinde `offline.html` görüntüleniyor.
- [ ] `.env` ve `backups/` klasörleri `.gitignore` koruması altında; repoda hiçbir gizli anahtar bulunmuyor.

---

## 3. Veritabanı Yedekleme ve Geri Yükleme (`MySQL 8.0 / MariaDB 10.4.32`)

Yedekleme betikleri tüm bağlantı bilgilerini yalnızca `.env` dosyasından okur:

- **Windows (PowerShell):**
  ```powershell
  .\scripts\backup_db.ps1
  # Geri yükleme:
  .\scripts\backup_db.ps1 -RestoreFile .\backups\pazarist_prod_20261220_030000.sql
  ```
- **Linux / macOS (Bash):**
  ```bash
  ./scripts/backup_db.sh
  # Geri yükleme:
  ./scripts/backup_db.sh --restore ./backups/pazarist_prod_20261220_030000.sql
  ```

---

## 4. Son Kullanıcı (Müşteri) ve Esnaf Hızlı Kullanım Kılavuzu

### Müşteriler İçin
1. **Mahalle Keşfi (`kesif.html`):** İl, ilçe ve mahalle seçerek doğrulanmış yerel esnafları ve **"Arka Raftan Sergile"** ürünlerini süzün.
2. **Akıllı Ürün Süzgeci (`suzgec.html`):** Satın almadan önce kısa soruları yanıtlayarak `0–100` Bilinçli Satın Alma Skorunuzu görün; kararsız kaldığınız ürünleri **72 Saat Bekleme Listesi**'ne kilitleyin.
3. **Sepet ve Gel-Al (`sepet.html` / `siparislerim.html`):** Dükkandan Gel-Al koduyla kargo beklemeden teslim alın veya yerel teslimat seçin.
4. **Ana Ekrana Ekle (PWA):** Mobil tarayıcınızda çıkan **"Ana Ekrana Ekle"** bildirimine dokunarak Pazarist'i uygulama gibi kullanın.

### Esnaflar İçin
1. **Mağaza Başvurusu ve Vitrin (`esnaf-panel.html`):** Mağazanızı kaydedip admin doğrulamasından sonra ürünlerinizi **Ana Vitrin** veya **Arka Raftan Sergile** durumlarıyla yayınlayın.
2. **Sipariş ve Sorular:** Gelen Gel-Al / yerel teslimat siparişlerini güncelleyin ve müşteri sorularını doğrudan panelden yanıtlayın.
