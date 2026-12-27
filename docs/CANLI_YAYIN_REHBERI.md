# Pazarist — Canlı Yayın (Deployment), Sağlık Kontrolü ve Kullanım Rehberi

Bu rehber, **Pazarist (v2.0)** platformunun üretim ortamına alınması, sağlık kontrolleri, veritabanı yedekleme otomasyonu ve son kullanıcı / esnaf kullanım akışları için hazırlanmıştır.

---

## 0. Kısa yol: tek komutla kurulum

1. Ubuntu 24.04 kurulu bir sunucu aç. Öğrenciysen Azure for Students kart istemeden kredi verir.
2. Sunucu panelinde 22, 80 ve 443 numaralı kapıları (inbound port) aç ve sunucuya bir ad ver.
   Azure'da bu ad ücretsizdir: sunucunun *DNS name* ayarına `pazarist-esra` gibi bir ad yaz, adresin
   `pazarist-esra.BOLGE.cloudapp.azure.com` olur.
3. Sunucuya bağlanıp şu iki satırı çalıştır (adresi ve e-postayı değiştir):

```bash
curl -fsSLO https://raw.githubusercontent.com/esrailban7676-stack/pazarist/main/scripts/sunucu_kur.sh
sudo bash sunucu_kur.sh alanadin.com sen@eposta.com
```

Betik yönetici parolanı sorar, bitince sitenin adresini yazar. Yarıda kalırsa aynı komutla sürdürülür.
Neyi neden yaptığı 1. bölümde adım adım anlatılıyor. Sonra 1.6'daki güvenlik taramasını çalıştır.

---

## 1. Aynı kurulum, elle adım adım

Gerekenler: Ubuntu 24.04 kurulu bir sanal sunucu (en az 1 GB bellek) ve ona yönlendirilmiş bir alan adı.
Aşağıda `alanadin.com` yazan her yere kendi alan adını yaz.

### 1.1 Sunucuyu hazırla

```bash
ssh root@SUNUCU_ADRESI
apt update && apt upgrade -y
apt install -y git python3-venv mariadb-server nginx certbot python3-certbot-nginx ufw fail2ban unattended-upgrades

# Kendine yetkili bir kullanıcı aç, root ile çalışmayı bırak
adduser esra && usermod -aG sudo esra
rsync --archive --chown=esra:esra ~/.ssh /home/esra

# Güvenlik duvarı: yalnızca SSH ve web açık kalır
ufw allow OpenSSH && ufw allow 'Nginx Full' && ufw enable
```

Yeni bir pencerede `ssh esra@SUNUCU_ADRESI` ile girebildiğini **gördükten sonra** root ve parolayla girişi kapat
(anahtarla giriş yapmıyorsan bu adımı atla, yoksa dışarıda kalırsın):

```bash
printf 'PermitRootLogin no\nPasswordAuthentication no\n' | sudo tee /etc/ssh/sshd_config.d/01-pazarist.conf
sudo sshd -t && sudo systemctl restart ssh
```

### 1.2 Projeyi indir

```bash
sudo git clone https://github.com/esrailban7676-stack/pazarist.git /srv/pazarist
sudo adduser --system --group --no-create-home --home /srv/pazarist --shell /usr/sbin/nologin pazarist
cd /srv/pazarist/backend
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements-canli.txt
```

`requirements-canli.txt` güvenlik düzeltmeli yeni sürümleri kurar. Devam etmeden önce testleri çalıştır:

```bash
sudo .venv/bin/python -m pytest -q
```

Hata çıkarsa sorunu çözmeden siteyi açma.

### 1.3 Veritabanı

```bash
sudo mariadb-secure-installation
python3 -c "import secrets; print(secrets.token_urlsafe(24))"   # veritabanı parolası
sudo mariadb
```

```sql
CREATE DATABASE pazarist_prod CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'pazarist_app'@'127.0.0.1' IDENTIFIED BY 'BURAYA_URETTIGIN_PAROLA';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES ON pazarist_prod.* TO 'pazarist_app'@'127.0.0.1';
EXIT;
```

### 1.4 Ayarlar

```bash
cd /srv/pazarist
sudo cp .env.production.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # JWT_SECRET_KEY
sudo nano .env      # DB_PASSWORD, JWT_SECRET_KEY, CORS_ORIGINS=https://alanadin.com ve SMTP bilgileri
sudo mkdir -p uploads
sudo chown -R pazarist:pazarist uploads
sudo chown root:pazarist .env && sudo chmod 640 .env
```

Örnek değerleri değiştirmezsen uygulama açılmaz; bu bilerek böyle.

```bash
cd backend
sudo -u pazarist .venv/bin/alembic upgrade head
sudo -u pazarist .venv/bin/python -m app.db.seed                       # kategoriler ve 81 il
sudo -u pazarist .venv/bin/python -m app.db.create_admin sen@alanadin.com
sudo -u pazarist .venv/bin/python -m app.db.create_admin sen@alanadin.com --iki-asama   # telefon kodu (önerilir)
# Telefon kaybolursa: aynı komut, sonunda --iki-asama-kapat
sudo -u pazarist .venv/bin/python -m app.db.demo --canli               # istersen örnek dükkânlar
```

### 1.5 Servisi ve siteyi aç

```bash
cd /srv/pazarist
sudo cp deploy/pazarist.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now pazarist
curl -s http://127.0.0.1:8000/api/v1/health

# HTTPS sertifikası (alan adı bu sunucuyu gösteriyor olmalı)
sudo certbot certonly --standalone -d alanadin.com \
  --pre-hook "systemctl stop nginx" --post-hook "systemctl start nginx"
sudo cp deploy/guvenlik-basliklari.conf /etc/nginx/snippets/pazarist-basliklar.conf
sudo cp deploy/nginx-vekil.conf /etc/nginx/snippets/pazarist-vekil.conf
sudo sed 's/pazarist.example.com/alanadin.com/g' deploy/nginx.conf.example | sudo tee /etc/nginx/sites-available/pazarist >/dev/null
sudo ln -s /etc/nginx/sites-available/pazarist /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl restart nginx
```

Sertifika üç ayda bir kendiliğinden yenilenir. Yenilemenin çalıştığını bir kez dene:

```bash
sudo certbot renew --dry-run
```

### 1.6 Sunucuda güvenlik taraması

Yalnızca kendi sunucunu tara.

| Araç | Neye bakar? | Komut |
| :--- | :--- | :--- |
| Hepsi bir arada | Kod, kütüphane, kapılar, başlıklar, ZAP | `sudo apt install -y nmap docker.io` sonra `sudo ./scripts/guvenlik_tara.sh https://alanadin.com` |
| Lynis | Sunucunun ayarları (SSH, güncelleme, izinler) | `sudo apt install -y lynis && sudo lynis audit system` |
| Nmap | Dışarıya açık kapılar | Kendi bilgisayarından: `nmap -Pn alanadin.com` (yalnızca 22, 80, 443 görünmeli) |
| OWASP ZAP | Web açıkları | Betiğin 7. adımı, rapor `7-zap.html` |
| SSL Labs | HTTPS ayarı | Tarayıcıda ssllabs.com/ssltest |

Raporlar `~/pazarist-tarama` klasörüne yazılır. Kritik ve yüksek bulguları önce kapat, sonra yeniden tara.
Bulguları `docs/GUVENLIK_RAPORU.md` dosyasına ekle.

### 1.7 Güncelleme

```bash
cd /srv/pazarist && sudo git pull
cd backend && sudo .venv/bin/pip install -r requirements-canli.txt
sudo -u pazarist .venv/bin/alembic upgrade head
sudo systemctl restart pazarist
```

---

## 2. Canlı Sağlık ve Sistem Durumu Kontrol Listesi

- [ ] `GET /api/v1/health` uç noktası `200 OK` ve `{"success": true}` döndürüyor.
- [ ] HTTPS sertifikası geçerli ve HTTP istekleri otomatik olarak HTTPS'e yönlendiriliyor.
- [ ] `/docs` ve `/.env` adresleri 404 ya da 403 dönüyor.
- [ ] `scripts/guvenlik_tara.sh` çalıştırıldı, kritik ve yüksek bulgu kalmadı.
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
