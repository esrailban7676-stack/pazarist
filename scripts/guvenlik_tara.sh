#!/usr/bin/env bash
# Pazarist güvenlik taraması: kod, kütüphane, açık kapı ve canlı site.
# Kullanım (sunucuda ya da Linux/WSL):
#   ./scripts/guvenlik_tara.sh                         yalnızca kod ve kütüphaneler
#   ./scripts/guvenlik_tara.sh https://alanadin.com    canlı site de taranır
# DİKKAT: Yalnızca kendi siteni tara. İzinsiz tarama suçtur.
set -uo pipefail

SITE="${1:-}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${TARAMA_KLASORU:-$HOME/pazarist-tarama}/$(date +%Y%m%d_%H%M%S)"
BIN="$ROOT/backend/.venv/bin"
mkdir -p "$OUT"
chmod 777 "$OUT"  # ZAP kabı raporu başka bir kullanıcıyla yazar

step() { printf '\n== %s\n' "$1"; }
missing() { echo "   atlandı: $1 kurulu değil ($2)"; }
tool() { if [[ -x "$BIN/$1" ]]; then echo "$BIN/$1"; else command -v "$1"; fi; }

step "1. Kod taraması (bandit)"
if BANDIT="$(tool bandit)"; then
  "$BANDIT" -q -r "$ROOT/backend/app" -ll -o "$OUT/1-kod.txt" -f txt; echo "   orta ve yüksek bulgu dosyası: 1-kod.txt"
else missing bandit "pip install bandit"; fi

step "2. Kütüphane açıkları (pip-audit)"
if AUDIT="$(tool pip-audit)"; then
  "$AUDIT" 2>&1 | tee "$OUT/2-kutuphane.txt"
else missing pip-audit "pip install pip-audit"; fi

step "3. Depoda unutulmuş sır var mı?"
if git -C "$ROOT" ls-files | grep -E '(^|/)\.env$|\.pem$|\.key$|\.sql$|\.db$'; then
  echo "   DİKKAT: yukarıdaki dosyalar GitHub'a gidiyor."
else echo "   temiz"; fi

if [[ -n "$SITE" ]]; then
  HOST="$(echo "$SITE" | sed -E 's#^https?://##; s#[/:].*$##')"

  step "4. Dışarıya açık kapılar (nmap)"
  if command -v nmap >/dev/null; then
    nmap -Pn -sV --top-ports 1000 "$HOST" | tee "$OUT/4-kapilar.txt"
    echo "   Beklenen: yalnızca 22, 80 ve 443. 3306 ya da 8000 açıksa güvenlik duvarını kontrol et."
  else missing nmap "sudo apt install nmap"; fi

  step "5. Güvenlik başlıkları"
  curl -sSI "$SITE/index.html" -o "$OUT/5-basliklar.txt"
  for header in strict-transport-security content-security-policy x-content-type-options x-frame-options referrer-policy; do
    if grep -qi "^$header:" "$OUT/5-basliklar.txt"; then echo "   var    $header"; else echo "   EKSİK  $header"; fi
  done

  step "6. Dışarı sızmaması gereken adresler"
  for path in .env .git/config docs openapi.json backend/app/main.py uploads/; do
    code="$(curl -s -o /dev/null -w '%{http_code}' "$SITE/$path")"
    case "$code" in 403|404) echo "   kapalı $code /$path" ;; *) echo "   BAK    $code /$path" ;; esac
  done

  step "7. Web taraması (OWASP ZAP, zararsız mod)"
  if command -v docker >/dev/null; then
    docker run --rm -v "$OUT":/zap/wrk/:rw -t ghcr.io/zaproxy/zaproxy:stable \
      zap-baseline.py -t "$SITE" -r 7-zap.html -I
  else missing docker "sudo apt install docker.io"; fi
fi

step "Bitti. Raporlar: $OUT"
