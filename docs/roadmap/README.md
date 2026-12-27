# Pazarist — Ana Yol Haritası ve Teknoloji Standartları

> **Proje Makalesi:** [`../../PROJE_MAKALESI.md`](../../PROJE_MAKALESI.md) | **Genel Dizin:** [`../../TODO.md`](../../TODO.md) | **AI Kuralları:** [`../../.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`../../.antigravity/rules.md`](../../.antigravity/rules.md)

**Pazarist (Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu)**, yerel esnafları dijital vitrinlerle müşterilere ulaştıran; arka raflarda kalan ürünleri görünür kılan ve tüketicileri Akıllı Ürün Süzgeci + 72 Saat Bekleme Listesi ile dürtüsel harcamalardan koruyan modüler bir web platformudur.

---

## 1. Sabitlenmiş Teknoloji Yığını ve Net Sürüm Numaraları

| Kategori | Teknoloji | Sabit Sürüm | Kullanım Amacı |
| :--- | :--- | :--- | :--- |
| **Backend Dili** | Python | `3.11+` (önerilen: `3.12.7`) | Sunucu tarafı iş mantığı ve REST API servisleri |
| **API Framework** | FastAPI + Uvicorn | `FastAPI 0.115.6` / `Uvicorn 0.32.1` | Yüksek performanslı REST API ve otomatik OpenAPI (`/docs`) |
| **ORM & Migration** | SQLAlchemy + Alembic | `SQLAlchemy 2.0.36` / `Alembic 1.14.0` | Parametreli ORM sorguları, indeksler ve şema sürümleme |
| **Girdi Doğrulama** | Pydantic + pydantic-settings | `Pydantic 2.10.3` / `2.6.1` | Sunucu tarafı katı şema doğrulama ve `.env` yönetimi |
| **Veritabanı** | MySQL / MariaDB | `MySQL 8.0` / `MariaDB 10.4.32` | İlişkisel veritabanı, bileşik indeksler ve ACID transaction |
| **Veritabanı Sürücüsü** | PyMySQL | `PyMySQL 1.1.1` (`cryptography 44.0.0`) | MySQL/MariaDB güvenli bağlantı sürücüsü |
| **Kimlik & Güvenlik** | PyJWT + argon2-cffi | `PyJWT 2.10.1` / `argon2-cffi 23.1.0` | JWT Access/Refresh oturum yönetimi ve Argon2id parola özetleme |
| **Görsel İşleme** | Pillow | `Pillow 11.0.0` | Görsel doğrulama, EXIF temizleme ve WebP optimizasyonu |
| **Web Front-End** | HTML5, CSS3, JavaScript | `HTML5` / `CSS3` / `JavaScript ES2023+` | Responsive vitrin, akıllı ürün süzgeci ve esnaf yönetim/analitik paneli |
| **Test & Kalite** | pytest + httpx | `pytest 8.3.4` / `httpx 0.28.1` | E2E fonksiyonel, güvenlik, RBAC ve uç durum (edge-case) testleri |

---

## 2. Token Dostu 20 Fazlı Yol Haritası

Her faz ayrı bir dosyada tutulur ve **mutlaka ayrı bir sohbet (chat) oturumunda** yürütülür:

| Faz | Faz Başlığı | Dosya Bağlantısı | Durum |
| :--- | :--- | :--- | :--- |
| **Faz 1** | Proje İskeleti, Veritabanı Şeması, İndeksleme ve Güvenlik Altyapısı (`.env`, `.gitignore`, DB bağlantısı) | [`faz-1.md`](./faz-1.md) | ✅ Tamamlandı |
| **Faz 2** | Kimlik Doğrulama (Kayıt/Giriş), JWT Oturum Yönetimi ve Rol Bazlı Yetkilendirme (`Esnaf` / `Müşteri` / `Admin`) | [`faz-2.md`](./faz-2.md) | ✅ Tamamlandı |
| **Faz 3** | Yerel Esnaf Profili, Mağaza Doğrulama ve Dijital Vitrin Yönetim API'leri | [`faz-3.md`](./faz-3.md) | ✅ Tamamlandı |
| **Faz 4** | Ürün Kataloğu, Kategori Yönetimi, Stok Takibi ve Görsel Yükleme Modülü | [`faz-4.md`](./faz-4.md) | ✅ Tamamlandı |
| **Faz 5** | Konum (İl/İlçe/Mahalle) Bazlı Esnaf Keşfi ve Gelişmiş Çok Kriterli Ürün Arama/Filtreleme API'si | [`faz-5.md`](./faz-5.md) | ✅ Tamamlandı |
| **Faz 6** | Akıllı Ürün Süzgeci ve Dürtüsel Harcama Önleyici Karar Destek Motoru (Skorlama + 72 Saat Bekleme Listesi) | [`faz-6.md`](./faz-6.md) | ✅ Tamamlandı |
| **Faz 7** | Sepet Yönetimi, Sipariş Oluşturma ve Yerel Teslimat / Mağazadan Teslim Alma Akışı | [`faz-7.md`](./faz-7.md) | ✅ Tamamlandı |
| **Faz 8** | Esnaf-Müşteri Soru/Mesajlaşma Sistemi, Değerlendirme/Yorumlar ve Bildirim Mekanizması | [`faz-8.md`](./faz-8.md) | ✅ Tamamlandı |
| **Faz 9** | Responsive Ön Yüz Tasarım Sistemi, Esnaf Yönetim Paneli ve Müşteri Vitrin Arayüzü (UX & Tasarım Kalitesi) | [`faz-9.md`](./faz-9.md) | ✅ Tamamlandı |
| **Faz 10** | Uçtan Uca Fonksiyonel Testler, Uç Durum (Edge-Case) Doğrulamaları, Performans Optimizasyonu ve Dokümantasyon Finali | [`faz-10.md`](./faz-10.md) | ✅ Tamamlandı |
| **Faz 11** | QR Kodlu Fiziksel-Dijital Mağaza Köprüsü, Favori Mağazalar ve Arka Raf Fırsat Takibi | [`faz-11.md`](./faz-11.md) | ✅ Tamamlandı |
| **Faz 12** | Esnaf Kampanya, Arka Raf Stok Çevirme Paketleri ve Şeffaf Fiyat Geçmişi | [`faz-12.md`](./faz-12.md) | ✅ Tamamlandı |
| **Faz 13** | Kişisel Bütçe Limiti, Aylık Harcama Özeti ve Dürtüsel Alışveriş Tasarruf Raporu | [`faz-13.md`](./faz-13.md) | ✅ Tamamlandı |
| **Faz 14** | Esnaf Gelişmiş İş Zekâsı (BI) Analitiği, Stok Devir Hızı ve CSV/PDF Raporlama Modülü | [`faz-14.md`](./faz-14.md) | ✅ Tamamlandı |
| **Faz 15** | Güvenlik Sertleştirme, Denetim Kayıtları (`audit_logs`), Moderasyon ve Veri Gizliliği (KVKK) | [`faz-15.md`](./faz-15.md) | ✅ Tamamlandı |
| **Faz 16** | PWA (Ana Ekrana Ekleme / Çevrimdışı Önbellek), Erişilebilirlik Denetimi ve Canlı Yayın (Deployment) Hazırlığı | [`faz-16.md`](./faz-16.md) | ✅ Tamamlandı |
| **Faz 17** | "Mahallede Var mı?" Ters Talep (İhtiyaç Panosu) ve Esnaf Teklif Eşleştirme Sistemi | [`faz-17.md`](./faz-17.md) | ✅ Tamamlandı |
| **Faz 18** | "Önce Tamir Et / Yenile" Yerel Usta Rehberi ve Sürdürülebilirlik Etki Kartı (`CO₂` & Mahalle Ekonomisi) | [`faz-18.md`](./faz-18.md) | ✅ Tamamlandı |
| **Faz 19** | "Askıda Mahalle" Şeffaf Sosyal Dayanışma Modülü ve Yerel Topluluk Koleksiyonları | [`faz-19.md`](./faz-19.md) | ✅ Tamamlandı |
| **Faz 20** | "Ustanın Hikâyesi" Zanaat Kartları, Bilinçli Komşu Profili ve 20 Fazlık Tam Sistem Finali | [`faz-20.md`](./faz-20.md) | ✅ Tamamlandı |

---

## 3. Tüm Fazlarda Geçerli Çalışma Disiplini

- **4 Temel İlke:** **(i) Güvenlik**, **(ii) Performans ve Hız**, **(iii) Kullanıcı Deneyimi (UX)** ve **(iv) Front-End Tasarım Kalitesi** her fazın kapanışında doğrulanır.
- **Sohbet İzolasyonu ve Token Tasarrufu:** Her faz yeni ve temiz bir sohbet oturumunda yürütülür; yalnızca aktif `docs/roadmap/faz-X.md` dosyası okunur.
- **GitHub & Conventional Commits:** Her faz kapanışında `.env` ve `.env.*` dosyalarının `.gitignore` kapsamında kaldığı doğrulanır; tüm `[ ]` maddeleri `[x]` işaretlenerek GitHub'a (`origin main`) gönderilir.
