# Pazarist — Kurulum ve Demo Verisi Kılavuzu (`docs/KURULUM.md`)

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
