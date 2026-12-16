# Pazarist — Kurulum, Çalıştırma ve Test Rehberi

Bu rehber, **Pazarist** çekirdek platformunun (`v1.0` — Faz 1–10) sıfırdan yerel geliştirme ortamında çalıştırılması, veritabanı göçlerinin (`Alembic`) uygulanması, örnek verilerin (`seed`) yüklenmesi ve testlerin koşulması için adım adım yönergeleri içerir.

---

## 1. Ön Koşullar

- **Python:** `3.11+` (önerilen: `3.12.7`)
- **Veritabanı:** `MySQL 8.0` veya `MariaDB 10.4.32`
- **Git:** Sürüm kontrolü için

---

## 2. Ortam Değişkenleri (`.env`)

1. Proje kök dizinindeki `.env.example` dosyasını `.env` olarak kopyalayın:
   ```powershell
   Copy-Item .env.example .env
   ```
2. `.env` dosyasını açıp `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` ve en az 32 karakterli `JWT_SECRET_KEY` değerlerini kendi ortamınıza göre doldurun.
3. `.gitignore` dosyası `.env` ve `.env.*` dosyalarını otomatik olarak dışlar; gizli anahtarları asla GitHub'a göndermeyin.

---

## 3. Backend Kurulumu (`FastAPI 0.115.6`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Veritabanı Göçleri ve Örnek Veri (`Seed`)

```powershell
# Alembic ile tabloları ve indeksleri oluştur
.\.venv\Scripts\python.exe -m alembic upgrade head

# (Opsiyonel) Örnek şehir/ilçe/mahalle, kategori, mağaza ve ürün verisi yükle
.\.venv\Scripts\python.exe -m app.db.seed
```

### API Sunucusunu Başlatma

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- **Sağlık Kontrolü:** `http://127.0.0.1:8000/api/v1/health`
- **OpenAPI / Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`

---

## 4. Front-End Çalıştırma (`HTML5 / CSS3 / JS ES2023+`)

Front-end statik ES modüllerinden oluşur. Doğrudan `frontend/` dizininden basit bir HTTP sunucusuyla servis edebilirsiniz:

```powershell
cd frontend
python -m http.server 5500
```

Tarayıcıda `http://127.0.0.1:5500/index.html` adresini açın. (`frontend/js/config.js` varsayılan olarak `http://127.0.0.1:8000/api/v1` adresine bağlanır.)

---

## 5. Test Paketini Çalıştırma (`pytest 8.3.4` + `httpx 0.28.1`)

Testler izole geçici SQLite veritabanı üzerinde çalışır ve gerçek `.env` veya canlı veritabanını etkilemez:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
