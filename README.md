# Pazarist — Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu

> **"Yerel Esnafa Özgün Dijital Vitrin, Bilinçli Tüketiciye Akıllı Ürün Süzgeci"**
>
> **Canlı site:** https://pazarist.onrender.com (ücretsiz sunucu: bir süre girilmediyse ilk açılış yaklaşık 1 dakika sürer)
>
> **Hızlı Bağlantılar:** [`PROJE_MAKALESI.md`](./PROJE_MAKALESI.md) · [`docs/KURULUM.md` (Kurulum & Test)](./docs/KURULUM.md) · [Canlıya alma](./docs/CANLI_YAYIN_REHBERI.md) · [Güvenlik raporu](./docs/GUVENLIK_RAPORU.md) · [Onay çizelgesi (A–F)](./docs/ONAY_CIZELGESI.md) · [`TODO.md` (20 Faz Dizini)](./TODO.md) · [`docs/roadmap/README.md`](./docs/roadmap/README.md) · [Cursor Kuralları](./.cursor/rules/proje_kurallari.mdc) · [Antigravity Kuralları](./.antigravity/rules.md)

| Proje Bilgisi | Açıklama |
| :--- | :--- |
| **Proje Adı** | Pazarist — Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu |
| **Canlı Adres** | https://pazarist.onrender.com |
| **Platform Kapsamı** | Responsive Web/PWA Dijital Vitrin, Esnaf Yönetim & BI Analitik Paneli, Konum Bazlı Keşif ve Akıllı Karar Destek Sistemi |
| **Temel Amaç** | Küçük ve yerel esnafları düşük maliyetle dijital dünyaya taşımak; arka raflarda kalan ürünler dâhil tüm envanteri mahalle bazlı görünür kılarken, tüketicilerin dürtüsel harcamalarını azaltan akıllı ürün süzgeci ve 72 saatlik bekleme mekanizmasıyla bilinçli yerel alışverişi desteklemek |
| **Sabit Teknoloji Yığını** | `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`, `MySQL 8.0 / MariaDB 10.4.32`, `HTML5`, `CSS3`, `JavaScript ES2023+` |
| **Geliştirme Metodolojisi** | Token dostu, 20 bağımsız faza (`docs/roadmap/faz-1.md` – `faz-20.md`) bölünmüş, her fazın ayrı sohbet oturumunda yürütüldüğü test güdümlü geliştirme |

---

## Ekran Görüntüleri

| Ana sayfa | Keşfet | Mahalle sokağı |
| :---: | :---: | :---: |
| ![Ana sayfa](./docs/gorseller/ana-sayfa.jpg) | ![Ürün keşfi](./docs/gorseller/kesfet.jpg) | ![Dükkânların sıralandığı sokak](./docs/gorseller/sokak.jpg) |
| **Siparişlerim** | **Esnaf paneli** | **Yönetim** |
| ![Müşterinin siparişleri](./docs/gorseller/siparislerim.jpg) | ![Esnaf paneli](./docs/gorseller/esnaf-paneli.jpg) | ![Yönetici paneli](./docs/gorseller/yonetim.jpg) |

Bilgisayarında açmak için `PAZARIST-BASLAT.bat` dosyasına çift tıkla.

---

## Proje Özeti

**Pazarist**, yerel ekonominin temel yapı taşı olan mahalle, çarşı ve pasaj esnaflarını düşük teknik bariyerle dijital dünyaya taşıyan; aynı zamanda son kullanıcıları plansız ve dürtüsel alışverişe karşı koruyan **Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu**dur.

- **Esnaf Tarafında:** Her küçük işletmeye kendine özgü bir **dijital vitrin (`/magaza/[slug]`)**, fiziksel dükkânda arka raflarda/depoda kalan ürünleri sergileyebileceği **"Arka Raftan Vitrine"** kurgusu, QR kodlu mağaza afişi, gerçek zamanlı stok/sipariş takibi, fırsat paketleri/sadakat kuponları, müşteri soru-mesajlaşma kanalı ve **İş Zekâsı (BI) / CSV-PDF analitik paneli** sunar.
- **Bilinçli Tüketici Tarafında:** İl, ilçe ve mahalle ölçeğinde doğrulanmış yerel esnafları keşfetme, çok kriterli hızlı ürün arama/filtreleme, şeffaf son 30 gün fiyat geçmişi, **Akıllı Ürün Süzgeci (0–100 Skor)**, **72 Saat Bekleme Listesi**, kişisel aylık bütçe limiti/tasarruf raporu ve Mağazadan Teslim Alma (Gel-Al) veya yerel teslimat seçenekleriyle güvenli alışveriş olanağı sağlar.

---

## 20 Fazlı Modüler Yol Haritası

Her faz ayrı bir dosyada tutulur ve token verimliliği için **ayrı bir sohbet (chat) oturumunda** yürütülür. Ayrıntılar için [`TODO.md`](./TODO.md) ve [`docs/roadmap/README.md`](./docs/roadmap/README.md) dosyalarına bakın:

| Bölüm | Fazlar | Özet Kapsam |
| :--- | :--- | :--- |
| **Çekirdek Platform (`v1.0`)** | [`faz-1.md`](./docs/roadmap/faz-1.md) – [`faz-10.md`](./docs/roadmap/faz-10.md) | İskelet & MySQL/MariaDB şeması, JWT + RBAC, esnaf vitrin & doğrulama, katalog/stok/görsel, konum bazlı keşif & arama, Akıllı Ürün Süzgeci & 72 Saat Bekleme Listesi, sepet & Gel-Al/yerel teslimat, soru-cevap/yorum/bildirim, responsive ön yüz ve E2E/edge-case testleri |
| **İleri Değer & PWA (`v2.0`)** | [`faz-11.md`](./docs/roadmap/faz-11.md) – [`faz-16.md`](./docs/roadmap/faz-16.md) | QR kodlu fiziksel-dijital mağaza köprüsü & favori/stok takibi, arka raf fırsat paketleri & şeffaf 30 gün fiyat geçmişi, kişisel aylık bütçe & tasarruf raporu, esnaf BI analitiği & CSV/PDF raporlama, `audit_logs`/moderasyon/KVKK ve PWA + canlı yayın hazırlığı |
| **Mahalle Kültürü & Sosyal Etki (`v3.0`)** | [`faz-17.md`](./docs/roadmap/faz-17.md) – [`faz-20.md`](./docs/roadmap/faz-20.md) | "Mahallede Var mı?" ters talep & teklif eşleştirme, "Önce Tamir Et" yerel usta rehberi & `CO₂`/yerel ekonomi etki kartı, "Askıda Mahalle" şeffaf sosyal dayanışma & topluluk koleksiyonları, "Ustanın Hikâyesi" zanaat kartları & Bilinçli Komşu profili |

---

## Sistem Mimarisi

```mermaid
flowchart TB
    subgraph Frontend["Sunum Katmanı (HTML5 / CSS3 / JavaScript ES2023+ / PWA)"]
        UI1["Müşteri Keşif, Konum Filtreleme ve Mağaza Vitrinleri"]
        UI2["Akıllı Ürün Süzgeci, 72 Saat Bekleme ve Bütçe Raporu"]
        UI3["Sepet, Sipariş Takibi, Mesajlaşma ve Bildirimler"]
        UI4["Esnaf Yönetim, QR Köprüsü ve BI Analitik Paneli"]
    end

    subgraph Backend["Uygulama ve API Katmanı (Python 3.11+ / FastAPI 0.115.6 / Pydantic 2.10.3)"]
        API1["Kimlik Doğrulama (JWT), RBAC ve Audit/KVKK Servisleri"]
        API2["Mağaza Doğrulama, Dijital Vitrin, Katalog ve Kampanya API'leri"]
        API3["Konum (İl/İlçe/Mahalle) Keşif ve Çok Kriterli Arama Motoru"]
        API4["Akıllı Ürün Süzgeci, 72 Saat Bekleme ve Bütçe Koruma Motoru"]
        API5["Sepet, Sipariş, Soru-Cevap, Değerlendirme ve Bildirim Servisleri"]
    end

    subgraph Data["Veri ve Depolama Katmanı (SQLAlchemy 2.0.36 / MySQL 8.0 - MariaDB 10.4.32)"]
        DB[("İndekslenmiş İlişkisel Veritabanı\n(Kullanıcı, Mağaza, Ürün, Stok, Skor, Bekleme, Sipariş, Mesaj, Audit)")]
        CACHE[("TTL Önbellek Katmanı\nve Güvenli WebP Medya Depolama")]
    end

    UI1 --> API2
    UI1 --> API3
    UI2 --> API4
    UI3 --> API5
    UI4 --> API1
    UI4 --> API2
    UI4 --> API5

    API1 --> DB
    API2 --> DB
    API2 --> CACHE
    API3 --> DB
    API3 --> CACHE
    API4 --> DB
    API5 --> DB
```

---

## Zorunlu 4 Temel Yazılım Mühendisliği İlkesi

1. **(i) Güvenlik:** `.env` gizliliği (`.gitignore` en üstünde `.env` ve `.env.*`), `Argon2id` + JWT oturum güvenliği, `Esnaf / Müşteri / Admin` RBAC ve sahiplik (IDOR) kontrolü, SQL Injection'a karşı parametreli `SQLAlchemy 2.0.36` sorguları, `Pydantic 2.10.3` sunucu tarafı doğrulama ve XSS koruması.
2. **(ii) Performans ve Hız:** Sık sorgulanan alanlarda tekil/bileşik `INDEX`, `SELECT *` yasağı, N+1 önleme, tüm listelerde zorunlu sayfalama (`pagination`), TTL önbellekleme (`caching`) ve arama girdilerinde `300 ms` `debounce`.
3. **(iii) Kullanıcı Deneyimi (UX):** Sade ve yönlendirici Türkçe hata mesajları, yükleniyor (`loading`/`skeleton`), başarılı (`toast`) ve boş durum (`empty state`) geri bildirimleri.
4. **(iv) Front-End Tasarım Kalitesi:** Mobil (`360px+`), tablet ve masaüstü tam uyumlu (`responsive`) tasarım, `:root` tasarım token'ları, `WCAG 2.1 AA` (`>= 4.5:1`) erişilebilir kontrast ve modüler ES2023+ bileşen mimarisi.

---

> Ayrıntılı akademik problem tanımı, hedef kitle analizi ve kazanımlar için [`PROJE_MAKALESI.md`](./PROJE_MAKALESI.md) dosyasını inceleyebilirsiniz.
