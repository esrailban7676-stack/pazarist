# Pazarist — Sunum ve Uçtan Uca Demo Senaryosu (`docs/DEMO_SENARYOSU.md`)

Bu kılavuz, Pazarist platformunun **Ana Vitrin**, **Arka Raftan Sergile**, **Akıllı Ürün Süzgeci & 72 Saat Bekleme Listesi**, **Ustanın Hikâyesi Zanaat Kartları** ve **Bilinçli Komşu Profili** akışlarını canlı sunumda adım adım göstermek için hazırlanmıştır.

---

## 1. Hazırlık ve Sunucu Başlatma

1. `backend/.env` dosyasını `.env.example` şablonundan oluşturun.
2. Veritabanı göçlerini uygulayın:
   ```powershell
   cd backend
   alembic upgrade head
   ```
3. FastAPI sunucusunu başlatın:
   ```powershell
   uvicorn app.main:app --reload --port 8000
   ```
4. Ön yüzü (`frontend/`) yerel bir HTTP sunucusuyla sunun (`python -m http.server 5500 -d frontend`) ve tarayıcıdan `http://localhost:5500/index.html` adresini açın.

---

## 2. Adım Adım Demo Akışı

### Adım 1 — Mahalle Keşfi ve Dijital Vitrin (`kesif.html` & `magaza.html`)
- İl / İlçe / Mahalle seçerek yerel esnafları filtreleyin.
- Bir esnaf mağazasına girip **Ana Vitrin** ve **Arka Raftan Sergile** sekmelerini gezin.
- **Dükkânın & Ürünün Hikâyesi** sekmesinde esnafın emeğini, zanaat deneyimini ve bakım önerisini gösteren Zanaat Kartlarını inceleyin.

### Adım 2 — Esnaf Panelinden Zanaat Hikâyesi Paylaşımı (`esnaf-panel.html`)
- Esnaf hesabıyla giriş yapın.
- **Zanaat Hikâyeleri** sekmesinden yeni bir hikâye başlığı, emeğin öyküsü, bakım önerisi ve zanaat yılı girip görsel yükleyin (`Pillow 11.0.0` ile EXIF temizlenmiş WebP).
- Mağaza sayfasında yeni hikâyenin anında göründüğünü (TTL önbellek geçersiz kılma) doğrulayın.

### Adım 3 — Akıllı Ürün Süzgeci ve 72 Saat Bekleme Listesi (`suzgec.html`)
- Müşteri hesabıyla bir ürün için ihtiyaç düzeyi, bütçe uyumu ve kullanım sıklığı yanıtlarını doldurun.
- **72 Saat Bekleme Listesi**'ne ekleyin; dürtüsel alımdan vazgeçildiğinde bütçenin nasıl korunduğunu gösterin.

### Adım 4 — Gel-Al Sipariş ve Bilinçli Komşu Profili (`sepet.html` & `komsu-profilim.html`)
- Sepete ürün ekleyip **Mağazadan Teslim (Gel-Al)** seçeneğiyle sipariş oluşturun.
- Üst menüden **Komşu Profilim** (`komsu-profilim.html`) sayfasını açın:
  - *Bilinçli Karar Verici* (72 saat bekleme listesinden vazgeçme ve tahmini tasarruf),
  - *Mahalle Dostu* (Gel-Al yerel sipariş),
  - *Onarım Savunucusu* ve *Dayanışma Komşusu* rozetlerinin manipülasyonsuz ilerleyişini sergileyin.
