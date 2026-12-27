# Pazarist — Kurulum ve Demo Verisi Kılavuzu (`docs/KURULUM.md`)

## 0. Hızlı Başlangıç (sunum için)

MySQL ve `.env` gerekmez, `backend/.venv` kurulu olsun yeter.

- **Çift tıklayarak:** `PAZARIST-BASLAT.bat` siteyi, `TESTLERI-CALISTIR.bat` testleri çalıştırır.
- **Antigravity içinden:** Proje klasörünü aç, `Ctrl+Shift+B` ile siteyi başlat. Testler için *Terminal → Run Task → Testleri çalıştır*.

Site `http://127.0.0.1:5500/index.html` adresinde açılır. İlk açılışta örnek dükkânlar, ürünler ve siparişler eklenir.

| Rol | E-posta | Parola |
| :--- | :--- | :--- |
| Müşteri | `musteri@pazarist.com` | `Pazarist123` |
| Esnaf | `esnaf@pazarist.com` | `Pazarist123` |
| Yönetici | `yonetici@pazarist.com` | Başlatma penceresinde yazar |

- "Parolamı unuttum" kodu, e-posta ayarı (`SMTP_*`) yapılmadıysa başlatma penceresinde görünür.
- Örnek veri istemezsen: `python yerel_baslat.py --ornek-yok`
- Baştan başlamak için `%LOCALAPPDATA%\Pazarist` klasöründeki `pazarist-20faz.db` dosyasını sil.
- Örnek hesapların parolası herkesçe bilinir. Bu yüzden örnek veri canlı ortama (`APP_ENV=production`) yüklenmez.

---

## 1. Ortam Değişkenleri (`.env`)

1. Kök dizindeki `.env.example` şablonunu `.env` olarak kopyalayın.
2. `JWT_SECRET_KEY` (en az 32 karakter), veritabanı bağlantısı (`DATABASE_URL` veya `DB_*`) ve `DEMO_PASSWORD` değerlerini tanımlayın.
3. `.env` dosyası `.gitignore` koruması altındadır ve **asla** GitHub'a gönderilmez.

---

## 2. Veritabanı Göçleri ve Sunucu Başlatma

```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Ön yüz için ayrı bir terminalde:

```powershell
# Alembic ile tabloları ve indeksleri oluştur
.\.venv\Scripts\python.exe -m alembic upgrade head

# Kategori ve il/ilçe/mahalle verisi
.\.venv\Scripts\python.exe -m app.db.seed

# (Opsiyonel) Sunum için örnek dükkân, ürün, sipariş ve hesaplar
.\.venv\Scripts\python.exe -m app.db.demo
python -m http.server 5500 -d frontend --bind 127.0.0.1
```

---

## 3. Demo Verisi Tohumlama (`demo_seed`)

Sunum ve test amacıyla 8 doğrulanmış mağaza, 64 ürün (güncel/eski fiyat ve stok çeşitliliğiyle), fiyat geçmişi, örnek siparişler ve yorumları tek seferde yüklemek için:

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.db.demo_seed
```

> **Not:** `demo_seed` yalnızca `APP_ENV != "production"` ortamında çalışır ve tekrar çalıştırmaya güvenlidir (idempotent).

---

## Demo Hesapları

Tüm demo hesaplarının parolası `.env` dosyasındaki `DEMO_PASSWORD` değişkeninden okunur (varsayılan şablon değeri `.env.example` içindedir):

| Rol | E-posta | Açıklama |
| :--- | :--- | :--- |
| **Admin** | `admin@pazarist.demo` | Mağaza onay ve moderasyon yöneticisi |
| **Müşteri 1** | `musteri1@pazarist.demo` | Örnek sipariş ve yorum sahibi komşu |
| **Müşteri 2** | `musteri2@pazarist.demo` | Örnek mahalle müşterisi |
| **Esnaf (Kırtasiye)** | `esnaf.kirtasiye@pazarist.demo` | Kadıköy Kalem & Defter Evi |
| **Esnaf (Züccaciye)** | `esnaf.zuccaciye@pazarist.demo` | Ahmet Usta Bakır & Züccaciye |
| **Esnaf (Tuhafiye)** | `esnaf.tuhafiye@pazarist.demo` | Nevin Hanım Tuhafiye & Tekstil |
| **Esnaf (Hırdavat)** | `esnaf.hirdavat@pazarist.demo` | Hasan Usta Hırdavat & Tamir |
| **Esnaf (Aktar)** | `esnaf.aktar@pazarist.demo` | Ege Aktar & Doğal Mahalle |
| **Esnaf (Butik)** | `esnaf.butik@pazarist.demo` | Alsancak Deri & Butik Atölye |
| **Esnaf (Elektronik)** | `esnaf.elektronik@pazarist.demo` | Beşiktaş Kablo & Aksesuar |
| **Esnaf (Oyuncak)** | `esnaf.oyuncak@pazarist.demo` | Bostanlı Ahşap Oyuncak & Hobi |
