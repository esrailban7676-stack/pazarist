# Pazarist Kurulum Rehberi

## 1. Hızlı Başlangıç (önerilen)

MySQL ve `.env` gerekmez. Yalnızca **Python 3.11, 3.12 ya da 3.13** kurulu olmalı ([python.org](https://www.python.org/downloads/)).

1. `PAZARIST-BASLAT.bat` dosyasına çift tıkla. İlk açılışta gereken paketler kurulur, bu birkaç dakika sürebilir ve internet ister.
2. Site `http://127.0.0.1:5500/index.html` adresinde kendiliğinden açılır. Örnek dükkânlar, ürünler ve siparişler ilk açılışta eklenir.

| Rol | E-posta | Parola |
| :--- | :--- | :--- |
| Müşteri | `musteri@pazarist.com` | `Pazarist123` |
| İkinci müşteri | `musteri2@pazarist.com` | `Pazarist123` |
| Esnaf | `esnaf@pazarist.com` | `Pazarist123` |
| Yönetici | `yonetici@pazarist.com` | Başlatma penceresinde yazar |

- **Testler:** `TESTLERI-CALISTIR.bat` dosyasına çift tıkla.
- **Antigravity ya da VS Code:** Proje klasörünü aç, terminale `.\PAZARIST-BASLAT.bat` yaz.
- "Parolamı unuttum" kodu, e-posta ayarı (`SMTP_*`) yapılmadıysa başlatma penceresinde görünür.
- Örnek veri istemezsen `backend` klasöründe: `.\.venv\Scripts\python.exe yerel_baslat.py --ornek-yok`
- Baştan başlamak için `%LOCALAPPDATA%\Pazarist` klasöründeki `pazarist-20faz.db` dosyasını sil.
- Örnek hesapların parolasını herkes bilir. Bu yüzden canlı ortamda (`APP_ENV=production`) örnek veri yalnızca `python -m app.db.demo --canli` ile, rastgele parolayla yüklenir.

Hızlı başlangıç verileri bir SQLite dosyasında tutar. Canlı yayında MySQL ya da MariaDB kullanılır.

---

## 2. MySQL / MariaDB ile Kurulum

Gerekenler: Python 3.11+, `MySQL 8.0` ya da `MariaDB 10.4.32`.

1. Kök dizindeki `.env.example` dosyasını `.env` adıyla kopyala. Veritabanı bilgilerini (`DATABASE_URL` ya da `DB_*`) ve en az 32 karakterlik `JWT_SECRET_KEY` değerini yaz. `.env` GitHub'a gönderilmez.
2. Paketleri kur, tabloları oluştur, sunucuyu başlat:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

3. İkinci bir terminalde, proje klasöründe siteyi aç:

```powershell
python -m http.server 5500 -d frontend --bind 127.0.0.1
```

Örnek dükkân ve hesaplar istersen `backend` klasöründe `.\.venv\Scripts\python.exe -m app.db.demo` komutunu çalıştır. Hesaplar 1. bölümdekilerle aynıdır.

- **API belgeleri:** `http://127.0.0.1:8000/docs`
- **Sağlık kontrolü:** `http://127.0.0.1:8000/api/v1/health`

Yayına alma adımları [`CANLI_YAYIN_REHBERI.md`](./CANLI_YAYIN_REHBERI.md) dosyasındadır.
