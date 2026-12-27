#!/usr/bin/env bash
# Pazarist'i boş bir Ubuntu 24.04 sunucuya kurar: veritabanı, uygulama, Nginx, HTTPS, güvenlik duvarı.
# Kullanım:  sudo bash sunucu_kur.sh alanadin.com sen@eposta.com
# Yarıda kalırsa aynı komutla yeniden çalıştırılabilir; var olan veri ve ayarlar korunur.
set -Eeuo pipefail

DOMAIN="${1:-}"
EMAIL="${2:-}"
REPO="https://github.com/esrailban7676-stack/pazarist.git"
ROOT="/srv/pazarist"
APP_USER="pazarist"
PY="$ROOT/backend/.venv/bin/python"

step() { printf '\n\033[1;35m== %s\033[0m\n' "$1"; }
stop() { printf '\n\033[1;31mDURDU: %s\033[0m\n' "$1" >&2; exit 1; }
trap 'stop "$LINENO. satırdaki adım olmadı. Üstteki mesajı kopyalayıp sor; düzelince aynı komutu yeniden çalıştır."' ERR
as_app() { (cd "$ROOT/backend" && sudo -u "$APP_USER" env PYTHONDONTWRITEBYTECODE=1 "$PY" "$@"); }

[[ $EUID -eq 0 ]] || stop "Komutun başına sudo yaz."
[[ "$DOMAIN" =~ ^[a-z0-9.-]+\.[a-z]{2,}$ ]] || stop "İlk sıraya alan adını yaz (https:// olmadan): sudo bash sunucu_kur.sh alanadin.com sen@eposta.com"
[[ "$EMAIL" == *@*.* ]] || stop "İkinci sıraya e-postanı yaz. Yönetici hesabın ve sertifika bununla açılır."
grep -qi ubuntu /etc/os-release || stop "Bu betik Ubuntu içindir."

step "1/9 Paketler"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get upgrade -yq
apt-get install -yq git curl python3-venv mariadb-server nginx certbot ufw fail2ban unattended-upgrades

# Küçük sunucuda kurulum bellek yüzünden yarıda kalmasın
if (( $(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo) < 1900 )) && [[ -z "$(swapon --show)" ]]; then
  fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

step "2/9 Güvenlik duvarı (yalnızca 22, 80 ve 443 açık)"
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw --force enable

# Sunucuya anahtarla girildiyse parola ile SSH kapanır; anahtar yoksa dokunulmaz, yoksa dışarıda kalınırdı
OWNER_HOME="$(getent passwd "${SUDO_USER:-root}" | cut -d: -f6)"
if [[ -s "$OWNER_HOME/.ssh/authorized_keys" ]]; then
  cat > /etc/ssh/sshd_config.d/10-pazarist.conf <<'SSH'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
MaxAuthTries 4
X11Forwarding no
SSH
  if sshd -t; then systemctl reload ssh || true; else rm -f /etc/ssh/sshd_config.d/10-pazarist.conf; fi
fi

step "3/9 Proje"
if [[ -d "$ROOT/.git" ]]; then git -C "$ROOT" pull --ff-only; else git clone -q "$REPO" "$ROOT"; fi
id "$APP_USER" >/dev/null 2>&1 || adduser --system --group --no-create-home --home "$ROOT" --shell /usr/sbin/nologin "$APP_USER"

step "4/9 Kütüphaneler ve testler (birkaç dakika sürer)"
cd "$ROOT/backend"
[[ -x "$PY" ]] || python3 -m venv .venv
run_tests() { PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q -p no:cacheprovider 2>&1 | tail -15; }
"$PY" -m pip install -q --upgrade pip
if "$PY" -m pip install -q -r requirements-canli.txt && run_tests; then
  echo "Güvenlik düzeltmeli yeni sürümler kuruldu, testler geçti."
else
  echo "Yeni sürümlerle testler geçmedi. Projenin denenmiş sürümlerine dönülüyor (bilinen açıkları kodda önlendi)."
  rm -rf .venv && python3 -m venv .venv
  "$PY" -m pip install -q -r requirements.txt
  run_tests || stop "Testler geçmedi, site açılmadı."
fi

step "5/9 Veritabanı ve ayarlar"
systemctl enable --now mariadb
if [[ ! -f "$ROOT/.env" ]]; then
  DB_PASS="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
  JWT_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
  mariadb <<SQL
CREATE DATABASE IF NOT EXISTS pazarist_prod CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'pazarist_app'@'127.0.0.1';
ALTER USER 'pazarist_app'@'127.0.0.1' IDENTIFIED BY '$DB_PASS';
CREATE USER IF NOT EXISTS 'pazarist_app'@'localhost';
ALTER USER 'pazarist_app'@'localhost' IDENTIFIED BY '$DB_PASS';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES ON pazarist_prod.* TO 'pazarist_app'@'127.0.0.1', 'pazarist_app'@'localhost';
DROP DATABASE IF EXISTS test;
FLUSH PRIVILEGES;
SQL
  (umask 077; cat > "$ROOT/.env.yeni" <<ENV
APP_NAME=Pazarist API
APP_ENV=production
APP_DEBUG=false
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=pazarist_prod
DB_USER=pazarist_app
DB_PASSWORD=$DB_PASS
JWT_SECRET_KEY=$JWT_KEY
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
CORS_ORIGINS=https://$DOMAIN
UPLOAD_DIR=uploads
MAX_UPLOAD_SIZE_MB=5
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
MAIL_FROM=
ENV
  )
  mv "$ROOT/.env.yeni" "$ROOT/.env"
fi
chown "root:$APP_USER" "$ROOT/.env" && chmod 640 "$ROOT/.env"
mkdir -p "$ROOT/uploads" && chown -R "$APP_USER:$APP_USER" "$ROOT/uploads"
as_app -m alembic upgrade head
as_app -m app.db.seed

step "6/9 Yönetici hesabın ($EMAIL, parola en az 12 karakter)"
if ! as_app -m app.db.create_admin "$EMAIL"; then
  echo "Hesap daha önce açıldıysa sorun yok. Açılmadıysa bu betiği yeniden çalıştır."
fi
read -rp "Yönetici girişinde telefon kodu da istensin mi? Google Authenticator gerekir. (e/h) " CEVAP || CEVAP=h
if [[ "$CEVAP" == [eE]* ]] && ! as_app -m app.db.create_admin "$EMAIL" --iki-asama; then
  echo "Kurulmadı, site etkilenmez. Sonra yeniden denersin: docs/CANLI_YAYIN_REHBERI.md"
fi

step "7/9 Örnek dükkânlar"
as_app -m app.db.demo --canli | tee /dev/tty
echo "Yukarıda örnek hesap parolası yazıyorsa şimdi not al."

step "8/9 Uygulama servisi"
cp "$ROOT/deploy/pazarist.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable pazarist
systemctl restart pazarist
for _ in $(seq 30); do curl -fs http://127.0.0.1:8000/api/v1/health >/dev/null && break; sleep 1; done
curl -fs http://127.0.0.1:8000/api/v1/health >/dev/null || { journalctl -u pazarist -n 30 --no-pager; stop "Uygulama açılmadı, kayıtlar yukarıda."; }

step "9/9 HTTPS ve Nginx"
if [[ ! -d "/etc/letsencrypt/live/$DOMAIN" ]]; then
  certbot certonly --standalone --non-interactive --agree-tos -m "$EMAIL" -d "$DOMAIN" \
    --pre-hook "systemctl stop nginx" --post-hook "systemctl start nginx" \
    || stop "Sertifika alınamadı. Alan adı bu sunucuyu gösteriyor mu? Sunucu panelinde 80 ve 443 numaralı kapılar açık mı?"
fi
mkdir -p /etc/nginx/snippets
cp "$ROOT/deploy/guvenlik-basliklari.conf" /etc/nginx/snippets/pazarist-basliklar.conf
cp "$ROOT/deploy/nginx-vekil.conf" /etc/nginx/snippets/pazarist-vekil.conf
sed "s/pazarist\.example\.com/$DOMAIN/g" "$ROOT/deploy/nginx.conf.example" > /etc/nginx/sites-available/pazarist
ln -sf /etc/nginx/sites-available/pazarist /etc/nginx/sites-enabled/pazarist
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable nginx
systemctl restart nginx
curl -fsS "https://$DOMAIN/api/v1/health" >/dev/null || stop "Site dışarıdan açılmadı. Sunucu panelinde 443 numaralı kapıyı kontrol et."

# Her gece yedek: veritabanı ve yüklenen görseller, son 7 gün saklanır
cat > /etc/cron.daily/pazarist-yedek <<'YEDEK'
#!/bin/bash
set -euo pipefail
umask 077
mkdir -p /var/backups/pazarist
gun="$(date +%F)"
mariadb-dump --single-transaction pazarist_prod | gzip > "/var/backups/pazarist/veritabani-$gun.sql.gz"
tar -czf "/var/backups/pazarist/gorseller-$gun.tar.gz" -C /srv/pazarist uploads
find /var/backups/pazarist -type f -mtime +7 -delete
YEDEK
chmod 755 /etc/cron.daily/pazarist-yedek
/etc/cron.daily/pazarist-yedek && echo "İlk yedek alındı: /var/backups/pazarist"

cat <<SON

  PAZARIST YAYINDA:  https://$DOMAIN
  Yönetici:          $EMAIL

  Güvenlik taraması: sudo apt install -y nmap docker.io lynis
                     cd $ROOT && sudo ./scripts/guvenlik_tara.sh https://$DOMAIN
                     sudo lynis audit system
SON
