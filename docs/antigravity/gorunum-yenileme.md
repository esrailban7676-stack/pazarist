# Pazarist — Görünüm ve Vitrin Yenileme (Antigravity Görev Paketi)

> **Nasıl kullanılır?**
> Bu paket **3 oturuma** bölündü. Projenin kuralı gereği her oturum **ayrı bir Antigravity sohbetinde** çalıştırılır.
> Her seferinde **"ORTAK BAĞLAM"** bölümünü ve sıradaki **OTURUM** bölümünü birlikte yapıştır.
> Sıra önemli: **Oturum 1 → Oturum 2 → Oturum 3.** Önceki oturumun testleri geçmeden sonrakine geçme.

---

## ORTAK BAĞLAM (her oturumun başına yapıştır)

Sen **Pazarist** projesinde çalışıyorsun. Pazarist, mahalle esnafının dijital vitrin açtığı bir platform.

- **Ana amaç:** Esnaf uygulamaya girer, **"Dükkânını Aç"** bölümünden dükkânını tanıtır (dükkânın konusu, neler sattığı, adresi vb.) ve ürünlerini sergiler. Müşteri de dükkânın ne kadar tercih edildiğini, ne zamandır Pazarist'te olduğunu, ürünlerin **stok durumunu** ve **fiyatların ne kadar güncel olduğunu** tek bakışta görür.
- **Tasarım hedefi:** Proje bir sunumda hocaya gösterilecek. İlk bakışta *"bu nasıl bir tasarım!"* dedirtmeli: renkli, canlı, akıcı mikro-etkileşimlerle, ama sade ve okunaklı. Hazır şablon gibi değil, **özgün ve premium** görünmeli.

**Bağlayıcı kurallar:** `.antigravity/rules.md` dosyasını oku ve hepsine uy (güvenlik, performans, UX, WCAG AA kontrast, responsive, modüler yapı).

**Değişmeyen teknoloji yığını:**
- Backend: `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`, `Alembic 1.14.0`
- Ön yüz: saf `HTML5 + CSS3 + JavaScript ES2023+`. **Framework, CDN, Google Fonts, npm paketi ve indirilmiş resim yok.** Görseller **inline SVG veya saf CSS** ile çizilir.

**Değişmez kurallar:**
- Mevcut API alan adları **kırılmaz**; yalnızca yeni alanlar eklenir.
- Kullanıcı verisi DOM'a **yalnızca `textContent`** ile yazılır, asla `innerHTML` ile string birleştirilmez.
- Her animasyon `prefers-reduced-motion: reduce` altında durur.
- Mevcut **61 backend testi** her oturumun sonunda hâlâ geçmelidir.
- Testler: `cd backend && .\.venv\Scripts\python.exe -m pytest -q`

**Mevcut önemli dosyalar** (yalnızca oturumun ihtiyaç duyduklarını oku):
- Backend: `backend/app/models/{store,catalog,commerce,engagement}.py`, `backend/app/schemas/{store,catalog}.py`, `backend/app/services/{store_service,product_service,search_service}.py`
- Göçler: `backend/alembic/versions/`. Son göç `0004_add_search_composite_indexes.py`.
- Ön yüz: `frontend/css/tokens.css`, `frontend/css/home.css`, `frontend/index.html`, `frontend/esnaf-panel.html`, `frontend/magaza.html`, `frontend/js/components/{productCard,storeCard}.js`, `frontend/js/pages/{home,esnafPanel,magaza}.js`

---

## OTURUM 1 — Backend Veri Altyapısı (konu, karne, stok, fiyat güncelliği)

### 1.1 Dükkânın konusu ve "neler satıyor"
`Store` modeline şunları ekle:
- `primary_category_id`: `ForeignKey("categories.id", ondelete="SET NULL")`, `nullable=True`, `index=True`
- `sale_highlights`: `JSON`, nullable, en fazla 8 kısa etiket

Şemalar:
- `StoreCreateRequest` ve `StoreUpdateRequest`'e iki alanı da ekle.
- Yeni mağaza açarken `primary_category_id` **zorunlu** olsun. Eski testleri bozmamak için bu kuralı nasıl uyguladığını açıkla; gerekiyorsa testin fikstürünü güncelle, ama testin amacını değiştirme.
- Etiket doğrulama kuralları:
  - her etiket 2–30 karakter, en fazla 8 etiket
  - baştaki ve sondaki boşluklar kırpılır
  - büyük/küçük harf farkı gözetmeden tekrarlar elenir
  - HTML ve kontrol karakterleri yasak
  - mevcut `_clean_optional_text` yardımcılarını kullan
- Kategori gerçekten var olmalı ve **aktif** olmalı; değilse `422` ve Türkçe hata mesajı döner.

### 1.2 Fiyat güncelliği ve fiyat geçmişi
- `Product` modeline `price_updated_at` ekle: `DateTime(timezone=True)`, `nullable=False`. Göçte mevcut satırlar için `updated_at` değerini kopyala.
- Yeni tablo `product_price_history`:
  - sütunlar: `id`, `product_id` (FK, CASCADE), `old_price`, `new_price`, `changed_at`
  - bileşik indeks: `(product_id, changed_at)`
- Fiyat **gerçekten değiştiğinde** (ürün güncelleme servisinde) bir geçmiş satırı yaz ve `price_updated_at` değerini güncelle. Fiyat aynıysa hiçbir şey yazma.
- Ürün yanıtlarına (vitrin, arama, ürün detayı) şu hesaplanan alanları ekle:
  - `price_updated_at`
  - `price_freshness`: `"guncel"` (≤ 14 gün), `"kontrol_edilmeli"` (15–45 gün), `"eski"` (> 45 gün). Eşikleri `config.py` içinde ayarlanabilir sabit yap.
  - `price_trend`: son 30 gün içindeki ilk fiyata göre `{direction: "down"|"up"|"flat", percent: float}`
  - **Sahte indirim koruması:** `percent` değeri yalnızca son 30 gün içinde en az 7 gün geçerli kalmış bir önceki fiyata göre hesaplanır.
- Yeni uç nokta: `GET /api/v1/products/{id}/price-history?days=30` (herkese açık, en fazla 90 gün)
- Esnaf için yeni uç nokta: `GET /api/v1/stores/me/products/stale-prices`. Fiyatı `kontrol_edilmeli` veya `eski` olan ürünleri sayfalı olarak listeler.
- Bu yapı `docs/roadmap/faz-12.md` içindeki "son 30 gün fiyat geçmişi" ile uyumlu olmalı. O dosyadaki ilgili maddeleri `[x]` olarak işaretle ve bunu raporunda belirt.

### 1.3 Stok durumu (tek kaynak)
Ürün yanıtlarına `stock_status` ekle:
- `"tukendi"`: stok 0
- `"az_kaldi"`: stok `low_stock_threshold` değerine eşit veya altında
- `"stokta"`: diğer durumlar

Bu hesap backend'de **tek bir yardımcı fonksiyonda** yapılsın; ön yüz kendi kendine hesaplamasın.

### 1.4 Dükkân Karnesi (tercih edilme + ne zamandır üye)
Herkese açık mağaza yanıtına (`GET /api/v1/stores/{slug}`) ve keşif kartlarına bir `scorecard` nesnesi ekle:

```json
"scorecard": {
  "member_since": "2025-03-14T…",
  "member_for_label": "1 yıl 9 aydır Pazarist'te",
  "completed_order_count": 128,
  "average_rating": 4.7,
  "review_count": 54,
  "view_count": 2310,
  "repeat_customer_ratio": 0.36,
  "preference_score": 87,
  "preference_label": "Mahallenin Gözdesi",
  "in_stock_product_count": 18,
  "total_product_count": 20,
  "fresh_price_ratio": 0.9,
  "primary_category": {"id": 3, "name": "…", "slug": "…"},
  "sale_highlights": ["…"]
}
```

Hesaplama kuralları:
- **`member_for_label`**: `created_at` değerinden Türkçe olarak üretilir ("3 haftadır", "5 aydır", "1 yıl 9 aydır").
- **`preference_score`** (0–100), şeffaf ağırlıklarla hesaplanır. Formülü kod içinde yorumla belgele.

  | Bileşen | Ağırlık |
  | :--- | :--- |
  | Ortalama puan (Bayes düzeltmeli) | %35 |
  | Tamamlanan sipariş (log ölçek) | %25 |
  | Tekrar eden müşteri oranı | %15 |
  | Görüntülenme (log ölçek) | %10 |
  | Güncel fiyat oranı | %10 |
  | Stok doluluğu | %5 |

- **`preference_label`**:
  - 85 ve üstü: "Mahallenin Gözdesi"
  - 70–84: "Çok Tercih Edilen"
  - 50–69: "Güvenilir Esnaf"
  - 50'nin altı: "Yeni Yükselen"
  - 30 günden yeni dükkânlar puanı ne olursa olsun: "Yeni Esnaf"
- **Performans:**
  - Karne değerleri **N+1 olmadan**, toplu `GROUP BY` sorgularla hesaplanır.
  - Sonuçlar mevcut `storefront_cache` ile TTL'li önbelleğe alınır.
  - Sipariş, yorum, stok veya fiyat değişince ilgili önbellek temizlenir.
- `GET /api/v1/discover/stores` için yeni filtre ve sıralamalar ekle: `category_id` filtresi, `sort=preferred` (preference_score'a göre) ve `sort=newest`.

### 1.5 Göç
Tek bir göç dosyası yaz: `0005_store_theme_scorecard_price_freshness.py`. `upgrade` ve `downgrade` ikisi de olacak. `alembic upgrade head` → `downgrade -1` → `upgrade head` hatasız çalışmalı.

### 1.6 Sunum için demo verisi
Yeni dosya: `backend/app/db/demo_seed.py`. Çalıştırma komutu: `python -m app.db.demo_seed`. Tekrar çalıştırmaya güvenli olmalı ve yalnızca `APP_ENV != production` iken çalışmalı.

Oluşturulacak veri:
- Farklı kategorilerde **8 doğrulanmış dükkân**. Üyelik süreleri 2 haftadan 2 yıla kadar dağılsın ki karneler birbirinden farklı görünsün.
- Toplam **60+ ürün**. İçlerinde tükenmiş, az kalmış ve stokta olanlar karışık olsun.
- **Fiyat güncelliği karışık:** çoğu güncel, birkaçı "kontrol edilmeli", 1–2 tanesi "eski".
- Bazı ürünlerde gerçek fiyat düşüşü/artışı geçmişi olsun.
- Örnek siparişler ve yorumlar
- **Fiyatlar 2026 sonu Türkiye piyasasına uygun, gerçekçi TL değerleri olmalı.** Eski ve gerçek dışı ucuz fiyatlar (ör. "defter 5 TL") kullanma. Her ürün için makul bir fiyat seç.
- Demo esnaf, müşteri ve admin hesaplarının bilgilerini yalnızca `docs/KURULUM.md`'ye "Demo Hesapları" başlığıyla yaz. Parolalar koda gömülmesin, `.env` içindeki `DEMO_PASSWORD` değişkeninden okunsun; `.env.example`'a da ekle.

### 1.7 Oturum 1 testleri
Yeni test dosyası: `backend/tests/test_store_scorecard_pricing.py`.

Test edilecekler:
- kategori ve etiketlerle mağaza oluşturma; geçersiz veya pasif kategori → `422`
- etiketler: 9 etiket → `422`, 1 karakterlik etiket → `422`, `<script>` içeren etiket → `422`, tekrarlar tekilleştiriliyor
- fiyat değişince geçmiş satırı yazılıyor; aynı fiyat girilince yazılmıyor; `price_freshness` eşikleri doğru
- sahte indirim koruması: 2 gün önce artırılıp bugün düşürülen fiyat "indirim" olarak gösterilmiyor
- `stock_status` için üç durumun hepsi doğru
- `scorecard` alanları ve `member_for_label` örnekleri; `preference_score` 0–100 aralığında
- `sort=preferred` doğru sıralıyor
- göç yukarı/aşağı çalışıyor

**Commit:** `feat(stores): add store theme, scorecard, stock status and price freshness (migration 0005)`

---

## OTURUM 2 — "Dükkânını Aç" Sihirbazı + Sevimli Dükkân Çizimi + Vitrin Sayfası

### 2.1 Sevimli dükkân çizimi (en önemli görsel öğe)
Yeni bileşen: `frontend/js/components/shopIllustration.js`. Dışa aktarılacak fonksiyonlar:
- `createShopIllustration({ size })` → SVG öğesini oluşturur
- `updateShopIllustration(svg, { name, categorySlug, pickup, delivery })` → çizimi günceller

**Çizimde olması gerekenler (inline SVG, flat illustration, sevimli ve yuvarlak hatlı):**
- Fistolu (dalgalı) alt kenarlı, **çizgili renkli tente**
- Tentenin üstünde **tabela**. Dükkân adı **canlı** yazılır; ad uzunsa yazı küçülür veya `…` ile kısalır.
- **Vitrin camı**: içinde konuya göre 3 ürün ikonu ve camda hafif parlama çizgisi
- **Kapı**: kolu ve üzerinde sallanan **"AÇIK"** tabelası olan kapı
- Kapı önünde **saksı çiçek**, yerde yumuşak gölge, arkada güneş ve 1–2 bulut
- **Mikro animasyonlar:** tente hafifçe dalgalanır, "AÇIK" tabelası sallanır, bulutlar yavaşça kayar
- Erişilebilirlik: `role="img"` ve dinamik `aria-label` (ör. *"Mehmet Usta Bakırcılık dükkânının çizimi"*)

**Konu → renk/ikon eşlemesi** (`frontend/js/utils/storeThemes.js`):

| Kategori slug | Tente renkleri | Vitrin ikonları |
| :--- | :--- | :--- |
| `kirtasiye-ve-kitap` | mavi + beyaz | 📚 ✏️ 📓 |
| `zuccaciye-ve-ev-esyasi` | turkuaz + beyaz | 🍽️ 🫖 🥄 |
| `tuhafiye-ve-tekstil` | pembe + beyaz | 🧵 🧶 👗 |
| `hirdavat-ve-nalbur` | turuncu + gri | 🔧 🔩 🪛 |
| `aktar-ve-dogal-urunler` | yeşil + krem | 🌿 🍯 🫙 |
| `butik-ve-aksesuar` | mor + beyaz | 👜 💍 🧣 |
| `elektronik-ve-aksesuar` | lacivert + açık mavi | 🔌 🎧 🔋 |
| `oyuncak-ve-hobi` | sarı + kırmızı | 🧸 🎨 🪁 |
| *(varsayılan)* | kiremit + beyaz | 🛍️ ⭐ 📦 |

Bu eşleme **tek kaynak** olacak: çizim, mağaza kartları, vitrin başlığı ve kategori rozetleri hep buradan beslenir.

### 2.2 4 adımlı "Dükkânını Aç" sihirbazı
`esnaf-panel.html` içindeki `#merchant-create-store-section` bölümünü baştan tasarla:
- **Yerleşim:** Solda form, sağda (mobilde üstte) büyük dükkân çizimi. Üstte animasyonlu ilerleme çubuğu: `1 Dükkânın → 2 Ne Satıyorsun → 3 Konum → 4 Önizle & Aç`.
- **Karşılama:** Sihirbazdan önce kısa bir karşılama kartı göster: *"Hoş geldin {ad}! Dükkânını 2 dakikada açalım."* ve "Başlayalım" butonu.

Adımlar:
1. **Dükkânın** — Dükkân adı (zorunlu), kısa slogan, iletişim telefonu (opsiyonel)
2. **Ne Satıyorsun?**
   - **Konu seçimi:** kategoriler büyük, ikonlu, renkli kartlar olarak gösterilir. Tek seçimdir; klavyeyle `radio` grubu gibi gezilir.
   - **"Neler satıyorsun?"**: etiket girişi. Enter veya virgül etiket ekler; × ile silinir. En fazla 8 etiket. Seçilen kategoriye göre 4–5 öneri etiketi tıklanabilir chip olarak sunulur.
   - **"Dükkânını anlat"**: açıklama alanı, en fazla 2000 karakter, canlı sayaçlı
3. **Konum & Saatler** — il, ilçe, mahalle, açık adres, çalışma saatleri ve iki büyük **anahtar (toggle)**: Gel-Al / Yerel teslimat
4. **Önizle & Aç** — Büyük çizim ile müşterinin göreceği **mağaza kartının birebir önizlemesi**. Altında *"Başvurun yönetici onayından sonra yayına alınır"* notu ve **"Dükkânımı Aç 🎉"** butonu.

Davranış kuralları:
- Çizim **her tuş vuruşunda** güncellenir: ad → tabela, kategori → tente rengi ve ikonlar, toggle'lar → kapı yanındaki "Gel-Al" / "Teslimat" rozetleri.
- "İleri" butonu, o adımın zorunlu alanları geçerli değilse ilerlemez ve alanın altında Türkçe hata gösterir.
- "Geri" ile dönülünce girilen veriler kaybolmaz.
- Taslak `sessionStorage`'da tutulur; sayfa yenilense de kaybolmaz.
- Başarıdan sonra saf JS/CSS **konfeti** (1.5 sn) çıkar, ardından *"Dükkânın açıldı! Şimdi ilk ürününü ekle."* mesajı gösterilir. Panel ürün ekleme formuna odaklanarak açılır.

### 2.3 Esnaf paneli: karne, stok ve fiyat uyarıları
- Panelin üstünde **"Dükkân Karnem"** kartı olsun: dairesel `preference_score` göstergesi (SVG, açılışta dolma animasyonu), etiket ("Çok Tercih Edilen" vb.), "X aydır Pazarist'te", sipariş, puan ve görüntülenme mini istatistikleri.
- **"Fiyatını kontrol et"** uyarı kutusu: `stale-prices` listesini gösterir. Her satırda hızlı fiyat güncelleme alanı ve "Fiyat hâlâ doğru" butonu olur. Bu buton fiyatı değiştirmeden `price_updated_at` değerini yeniler; bunun için Oturum 1'e küçük bir uç nokta eklemek gerekirse ekle ve test yaz.
- Ürün listesinde her satırda stok rozeti (Stokta / Az kaldı / Tükendi), renkli bir stok çubuğu ve fiyat güncellik rozeti olsun.
- "Dükkân Bilgilerini Düzenle" bölümü aynı sihirbaz bileşenini düzenleme modunda yeniden kullansın (`PATCH /api/v1/stores/me`).

### 2.4 Müşterinin gördüğü vitrin (`magaza.html`)
- **Başlık:** dükkânın konusuna göre renklenen **tente şeritli kapak** ve solda küçük dükkân çizimi. Sağda dükkân adı, konu rozeti, slogan ve "Neler satıyoruz?" etiketleri.
- **Dükkân Karnesi şeridi:** her biri sayaç animasyonlu (0'dan değere sayan) kutular:
  - ⭐ Puan (yorum sayısıyla)
  - 🛍️ Tamamlanan sipariş
  - 🔁 Tekrar gelen müşteri %
  - 📅 "X yıldır Pazarist'te"
  - 📦 Stoktaki ürün (ör. "18/20")
  - 🏷️ Güncel fiyat %
  - Ayrıca büyük bir **tercih rozeti** ("Mahallenin Gözdesi").
- **Ürün kartları:**
  - stok rozeti; "Az kaldı" ise kalan adet de yazsın ("Son 2 adet")
  - tükenmiş ürün soluk görünsün ve "Stok gelince haber ver" butonu pasif olarak dursun (Faz 11'e hazırlık)
  - fiyatın yanında güncellik rozeti: "✓ Güncel · 3 gün önce" veya "Fiyat 40 gün önce güncellendi"
  - fiyat düştüyse yeşil "↓ %8"
- **Ürün detayı / modal:** son 30 günün fiyat geçmişi küçük bir **SVG çizgi grafiği** olarak gösterilsin (harici kütüphane yok). Grafiğin altında "En düşük / En yüksek / Şu an" değerleri olsun.

### 2.5 Ortak bileşenler
- `productCard.js` ve `storeCard.js` yeni alanları göstersin: stok rozeti, fiyat güncelliği, mini tente şeridi, kategori rozeti, ilk 3 etiket ve tercih etiketi.
- Fiyatlar `Intl.NumberFormat("tr-TR", { style: "currency", currency: "TRY" })` ile gösterilsin. Göreli tarihler ("3 gün önce") `Intl.RelativeTimeFormat("tr")` ile üretilsin.
- Bu yardımcılar `frontend/js/utils/format.js` dosyasında toplansın.

**Commit:** `feat(frontend): illustrated store-opening wizard, scorecard and price/stock badges`

---

## OTURUM 3 — Göz Alıcı Ana Sayfa + Tüm Sitede Tasarım Cilası

### 3.1 Renkli ve havalı giriş (hero)
- **Arka plan:** canlı, çok renkli gradyan (kiremit `--color-primary`, zümrüt `--color-secondary`, safran sarısı, mercan/şeftali).
  - üzerinde yavaşça hareket eden **3–4 bulanık renk lekesi** (`filter: blur`, 15–25 sn döngü)
  - çok hafif bir **gren dokusu** (SVG `feTurbulence`, düşük opaklık)
- **Başlık:** *"Mahallendeki esnafın tüm rafları, tek ekranda."* İçindeki "tüm rafları" **gradyan metin** olsun. Renkli zeminde kontrastı korumak için metin bloğu yarı saydam bir **cam panel** (`backdrop-filter: blur`) üzerinde durabilir. **Bütün metinler ≥ 4.5:1 kontrastta kalmalı.**
- **Arama:** büyük, yuvarlak, gölgeli arama kutusu. Yer tutucu metin birkaç saniyede bir değişsin (*"cezve… defter… zeytinyağı…"*). Bu, yalnızca hareket tercihi açıkken olsun.
- **İki büyük kart-buton:**
  - 🛍️ **Alışverişe Başla** → `kesif.html`
  - 🏪 **Dükkânını Aç** → misafir için `kayit.html?rol=esnaf`, esnaf için `esnaf-panel.html`. Bu buton **en parlak öğe** olsun: hover'da yükselsin ve parlasın.
- **Sağ taraf:** Oturum 2'deki **sevimli dükkân çizimi** büyük boyutta dursun; her 4 saniyede bir farklı konunun renklerine yumuşak geçişle dönsün. Etrafında süzülen mini kartlar olsun: "⭐ 4.8 Mahallenin Gözdesi", "📦 Son 2 adet", "✓ Fiyat güncel".
- **Açılış animasyonu:** öğeler sırayla belirir (`fade-up`, 60–80 ms aralık).
- **Canlı sayaçlar:** hero altında "X esnaf · Y ürün · Z mahalle" sayaçları, açılışta 0'dan sayarak. Veriyi mevcut uç noktalardan veya küçük bir `GET /api/v1/stats/public` ile al; yeni uç nokta eklersen test yaz.

### 3.2 Ana sayfanın geri kalanı
Mevcut sıra korunur; her bölüm güçlendirilir:
1. **Kategori kısayolları:** her kategori kendi tema rengiyle renkli chip olsun.
2. **"Mahallenin Gözdeleri":** yeni bölüm. `sort=preferred` ile ilk 6 dükkân; her kartta karne özeti.
3. **"Mahallede yeni":** ürün kartlarında stok ve fiyat güncelliği rozetleri görünsün.
4. **Esnaf bandı "Dükkânın 3 adımda internette":** sağ tarafta dükkân çizimi olsun.
5. **"Neden Pazarist?":** 3 kart: *Fiyatlar güncel ve şeffaf*, *Stok anlık*, *Esnafın karnesi açık*. Her biri küçük animasyonlu SVG ikonlu.

Ek kurallar:
- Bölümler ekrana girerken `IntersectionObserver` ile **yumuşakça** belirsin.
- Boş durumlar çizimli ve yönlendirici olsun; dar bir sütuna sıkışmasın.

### 3.3 Tüm sitede tasarım cilası (hoca etkisi)
- **Tasarım token'larını genişlet** (`tokens.css`):
  - kategori tema renkleri
  - gradyan token'ları
  - yükseklik/gölge ölçeği
  - animasyon süreleri (`--ease-spring` vb.)
- **Tipografi:** sistem fontu kalsın, ama başlıklarda sıkı `letter-spacing`, net bir boyut ölçeği ve rakamlar için `font-variant-numeric: tabular-nums` kullanılsın.
- **Kartlar:** hover'da hafif yükselme, gölge geçişi, görsel yakınlaşması. Basınca 0.98 ölçek.
- **Butonlar:** birincil butonlarda gradyan, odakta belirgin halka, yüklenirken içinde spinner.
- **Skeleton yükleyiciler:** parıltı (shimmer) efektli.
- **Toast bildirimleri:** sağ altta kayarak gelsin, ikonlu olsun.
- **Header:** kaydırınca cam efektine (`backdrop-filter`) geçsin, sticky kalsın; mobilde açılır menü animasyonlu olsun.
- **Giriş ve kayıt sayfaları:** sol yarıda renkli gradyan ve dükkân çizimi, sağda form (mobilde tek sütun). Kayıtta "Müşteri / Esnaf" seçimi büyük ikonlu iki kart olsun.
- **Favicon:** inline SVG "P" logosunu bütün sayfalara ekle.
- **Tutarlılık:** `kesif`, `sepet`, `siparislerim`, `suzgec`, `bildirimler` sayfaları yeni token ve bileşenlerle **görsel olarak** uyumlu hale getirilsin. İş mantıklarına dokunulmaz.

### 3.4 Kalite kontrol
- 360px, 768px, 1024px ve 1440px genişliklerde her sayfayı kontrol et: taşma ve kırılma yok.
- Tarayıcı konsolunda hata yok.
- Klavyeyle bütün akış yapılabiliyor (sihirbaz dahil); odak halkaları görünüyor.
- `prefers-reduced-motion` açıkken hiçbir şey hareket etmiyor.
- Animasyonlar yalnızca `transform` ve `opacity` kullanıyor (akıcı 60 fps); `width`, `top` gibi layout tetikleyen özellikler animasyonlanmıyor.
- Lighthouse (mobil) skorları: Erişilebilirlik ≥ 95, En İyi Uygulamalar ≥ 95, Performans ≥ 85.

**Commit:** `feat(ui): vibrant animated hero, preferred stores section and site-wide design polish`

---

## GENEL KABUL KRİTERLERİ (paket bitince)

- [ ] Esnaf kayıt → sihirbazla dükkân açma (canlı çizim) → ürün ekleme → admin onayı → vitrinde görünme akışı uçtan uca çalışıyor
- [ ] Müşteri her dükkânda: konu, neler sattığı, ne zamandır Pazarist'te olduğu, tercih skoru ve etiketi, puan, sipariş sayısı, stoktaki ürün oranı, fiyat güncelliği görüyor
- [ ] Her ürün kartında stok durumu (Stokta / Az kaldı + adet / Tükendi) ve fiyat güncelliği görünüyor; fiyat geçmişi grafiği çalışıyor
- [ ] Esnaf panelinde fiyatı eskiyen ürünler için uyarı ve hızlı güncelleme var
- [ ] `python -m app.db.demo_seed` ile site sunuma hazır, dolu ve gerçekçi (2026 sonu fiyatlarıyla) görünüyor
- [ ] Ana sayfa girişi renkli, hareketli ve etkileyici; kontrast ve reduced-motion kuralları sağlanıyor
- [ ] Eski 61 test ve bütün yeni testler geçiyor
- [ ] `.env` commit'e girmemiş; `.env.example` güncel
- [ ] Her oturum sonunda değişen dosyaların kısa listesi raporlanmış
