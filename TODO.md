
# Pazarist — 20 Fazlı Proje Yol Haritası ve Genel Dizin (`TODO.md`)

> **Proje Makalesi:** [`PROJE_MAKALESI.md`](./PROJE_MAKALESI.md) | **Ana Yol Haritası & Sürümler:** [`docs/roadmap/README.md`](./docs/roadmap/README.md) | **AI Kuralları:** [`.cursor/rules/proje_kurallari.mdc`](./.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](./.antigravity/rules.md)

**Pazarist (Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu)** projesinin geliştirme süreci, token (bağlam) verimliliği ve yüksek yazılım kalitesi için **20 bağımsız faz dosyasına** (Faz 1–10 Çekirdek Platform + Faz 11–16 İleri Değer & PWA + Faz 17–20 Mahalle Kültürü & Sosyal Etki) bölünmüştür.

> **Token Dostu ve İzole Çalışma Kuralı:**
> Her faz (`faz-1.md` – `faz-20.md`) **mutlaka ayrı bir sohbet (chat) oturumunda** çalıştırılır. Tek seferde birden fazla faz okunmaz veya başlatılmaz; yalnızca aktif faz dosyası yüklenir, tüm `[ ]` maddeleri `[x]` olarak doğrulanıp GitHub'a push edildikten sonra yeni bir sohbette bir sonraki faza geçilir.

---

## 20 Fazlı Geliştirme Dizini

### Bölüm A — Çekirdek Platform (Faz 1 – Faz 10)

| Faz | Faz Başlığı ve Kapsamı | Aktif Faz Dosyası | Durum |
| :--- | :--- | :--- | :--- |
| **Faz 1** | Proje İskeleti, Veritabanı Şeması, İndeksleme ve Güvenlik Altyapısı (`.env`, `.gitignore`, DB bağlantısı) | [`docs/roadmap/faz-1.md`](./docs/roadmap/faz-1.md) | ✅ Tamamlandı |
| **Faz 2** | Kimlik Doğrulama (Kayıt/Giriş), JWT Oturum Yönetimi ve Rol Bazlı Yetkilendirme (`Esnaf` / `Müşteri` / `Admin`) | [`docs/roadmap/faz-2.md`](./docs/roadmap/faz-2.md) | ✅ Tamamlandı |
| **Faz 3** | Yerel Esnaf Profili, Mağaza Doğrulama ve Dijital Vitrin Yönetim API'leri | [`docs/roadmap/faz-3.md`](./docs/roadmap/faz-3.md) | ✅ Tamamlandı |
| **Faz 4** | Ürün Kataloğu, Kategori Yönetimi, Stok Takibi ve Görsel Yükleme Modülü | [`docs/roadmap/faz-4.md`](./docs/roadmap/faz-4.md) | ✅ Tamamlandı |
| **Faz 5** | Konum (İl/İlçe/Mahalle) Bazlı Esnaf Keşfi ve Gelişmiş Çok Kriterli Ürün Arama/Filtreleme API'si | [`docs/roadmap/faz-5.md`](./docs/roadmap/faz-5.md) | ✅ Tamamlandı |
| **Faz 6** | Akıllı Ürün Süzgeci ve Dürtüsel Harcama Önleyici Karar Destek Motoru (Skorlama + 72 Saat Bekleme Listesi) | [`docs/roadmap/faz-6.md`](./docs/roadmap/faz-6.md) | ✅ Tamamlandı |
| **Faz 7** | Sepet Yönetimi, Sipariş Oluşturma ve Yerel Teslimat / Mağazadan Teslim Alma Akışı | [`docs/roadmap/faz-7.md`](./docs/roadmap/faz-7.md) | ✅ Tamamlandı |
| **Faz 8** | Esnaf-Müşteri Soru/Mesajlaşma Sistemi, Değerlendirme/Yorumlar ve Bildirim Mekanizması | [`docs/roadmap/faz-8.md`](./docs/roadmap/faz-8.md) | ✅ Tamamlandı |
| **Faz 9** | Responsive Ön Yüz Tasarım Sistemi, Esnaf Yönetim Paneli ve Müşteri Vitrin Arayüzü (UX & Tasarım Kalitesi) | [`docs/roadmap/faz-9.md`](./docs/roadmap/faz-9.md) | ✅ Tamamlandı |
| **Faz 10** | Uçtan Uca Fonksiyonel Testler, Uç Durum (Edge-Case) Doğrulamaları, Performans Optimizasyonu ve Dokümantasyon Finali | [`docs/roadmap/faz-10.md`](./docs/roadmap/faz-10.md) | ✅ Tamamlandı |

### Bölüm B — İleri Değer, İş Zekâsı, Güvenlik ve Canlı Yayın (Faz 11 – Faz 16)

| Faz | Faz Başlığı ve Kapsamı | Aktif Faz Dosyası | Durum |
| :--- | :--- | :--- | :--- |
| **Faz 11** | QR Kodlu Fiziksel-Dijital Mağaza Köprüsü, Favori Mağazalar ve Arka Raf Fırsat Takibi (Stok/Fiyat Uyarıları) | [`docs/roadmap/faz-11.md`](./docs/roadmap/faz-11.md) | ✅ Tamamlandı |
| **Faz 12** | Esnaf Kampanya, Arka Raf Stok Çevirme Paketleri ve Son 30 Gün Şeffaf Fiyat Geçmişi (Sahte İndirim Koruması) | [`docs/roadmap/faz-12.md`](./docs/roadmap/faz-12.md) | ✅ Tamamlandı |
| **Faz 13** | Kişisel Bütçe Limiti, Aylık Harcama Özeti ve Dürtüsel Alışveriş Tasarruf Raporu | [`docs/roadmap/faz-13.md`](./docs/roadmap/faz-13.md) | ✅ Tamamlandı |
| **Faz 14** | Esnaf Gelişmiş İş Zekâsı (BI) Analitiği, Stok Devir Hızı ve Güvenli CSV/PDF Raporlama Modülü | [`docs/roadmap/faz-14.md`](./docs/roadmap/faz-14.md) | ✅ Tamamlandı |
| **Faz 15** | Güvenlik Sertleştirme, Denetim Kayıtları (`audit_logs`), İçerik Şikâyet/Moderasyon ve Veri Gizliliği (KVKK) | [`docs/roadmap/faz-15.md`](./docs/roadmap/faz-15.md) | ✅ Tamamlandı |
| **Faz 16** | PWA (Ana Ekrana Ekleme / Çevrimdışı Önbellek), Erişilebilirlik Denetimi ve Canlı Yayın (Deployment) Hazırlığı | [`docs/roadmap/faz-16.md`](./docs/roadmap/faz-16.md) | ✅ Tamamlandı |

### Bölüm C — Fark Yaratan Mahalle Kültürü, Sürdürülebilirlik ve Sosyal Etki (Faz 17 – Faz 20)

| Faz | Faz Başlığı ve Kapsamı | Aktif Faz Dosyası | Durum |
| :--- | :--- | :--- | :--- |
| **Faz 17** | "Mahallede Var mı?" Ters Talep (İhtiyaç Panosu) ve Esnaf Teklif Eşleştirme Sistemi | [`docs/roadmap/faz-17.md`](./docs/roadmap/faz-17.md) | ✅ Tamamlandı |
| **Faz 18** | "Önce Tamir Et / Yenile" Yerel Usta Rehberi ve Sürdürülebilirlik Etki Kartı (`CO₂` & Mahalle Ekonomisi) | [`docs/roadmap/faz-18.md`](./docs/roadmap/faz-18.md) | ✅ Tamamlandı |
| **Faz 19** | "Askıda Mahalle" Şeffaf Sosyal Dayanışma Modülü ve Yerel Topluluk Koleksiyonları | [`docs/roadmap/faz-19.md`](./docs/roadmap/faz-19.md) | ✅ Tamamlandı |
| **Faz 20** | "Ustanın Hikâyesi" Zanaat Kartları, Bilinçli Komşu Profili ve 20 Fazlık Tam Sistem Finali | [`docs/roadmap/faz-20.md`](./docs/roadmap/faz-20.md) | ✅ Tamamlandı |

---

### Final Sürümünde Eklenenler (faz planının dışında)

- [x] Yenilenen giriş ve kayıt, KVKK/koşul onayı, kayıttan sonra otomatik giriş
- [x] Tek kullanımlık kodla parola yenileme, profil sayfası, parola değiştirme
- [x] Hakkımızda, İletişim formu, KVKK, Kullanım koşulları ve 404 sayfaları
- [x] Yönetim: özet, kullanıcılar, kategoriler, mesajlar
- [x] Esnafa 14 günlük satış grafiği, siparişte teslimde nakit/kart seçimi
- [x] Örnek veriler, Türkçe harfe duyarlı arama (ı/I, i/İ)
- [x] Mahalle sokağı, tasarruf kumbarası ve yazdırılabilir QR afiş
- [x] 20 fazın ekranları yeni tasarımda tek projede birleştirildi (27 Aralık 2026)

---

## Sabitlenmiş Temel Teknolojiler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `Uvicorn 0.32.1`, `SQLAlchemy 2.0.36`, `Alembic 1.14.0`, `Pydantic 2.10.3`, `PyJWT 2.10.1`, `argon2-cffi 23.1.0`, `Pillow 11.0.0`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`PyMySQL 1.1.1`)
- **Front-End:** `HTML5`, `CSS3`, `JavaScript ES2023+`
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## Tüm Fazlarda Bağlayıcı 4 Temel İlke

Ayrıntılı teknik kurallar [`.cursor/rules/proje_kurallari.mdc`](./.cursor/rules/proje_kurallari.mdc) ve [`.antigravity/rules.md`](./.antigravity/rules.md) dosyalarında tanımlıdır:

- **(i) Güvenlik:** `.env` gizliliği (`.gitignore` en üstünde `.env` ve `.env.*`), JWT/oturum güvenliği, rol bazlı yetkilendirme (`Esnaf` / `Müşteri` / `Admin`), SQL Injection'a karşı parametreli sorgular (`SQLAlchemy 2.0.36`), `Pydantic 2.10.3` sunucu tarafı girdi doğrulama ve XSS koruması.
- **(ii) Performans ve Hız:** Veritabanı indeksleri (`INDEX`), `SELECT *` yasağı, zorunlu sayfalama (`pagination`), önbellekleme (`caching`) ve arama isteklerinde `debounce`.
- **(iii) Kullanıcı Deneyimi (UX):** Sade ve yönlendirici Türkçe hata mesajları; yükleniyor (`loading`/`skeleton`), başarılı (`toast`) ve boş durum (`empty state`) geri bildirimleri.
- **(iv) Front-End Tasarım Kalitesi:** Mobil, tablet ve masaüstü tam uyumlu (`responsive`) tasarım, tutarlı renk/tipografi sistemi, erişilebilir kontrast (`>= 4.5:1`) ve modüler bileşen yapısı.
