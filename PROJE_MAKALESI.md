# Pazarist — Proje Makalesi

> **"Yerel Esnafa Özgün Dijital Vitrin, Bilinçli Tüketiciye Akıllı Ürün Süzgeci"**

| Proje Bilgisi | Açıklama |
| :--- | :--- |
| **Proje Adı** | Pazarist — Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu |
| **Canlı Adres** | https://pazarist.onrender.com |
| **Platform Kapsamı** | Responsive Web Dijital Vitrin, Esnaf Yönetim & Analitik Paneli, Konum Bazlı Keşif ve Akıllı Karar Destek Sistemi |
| **Temel Amaç** | Küçük ve yerel esnafları düşük maliyetle dijital dünyaya taşımak; arka raflarda kalan ürünler dâhil tüm envanteri mahalle bazlı görünür kılarken, tüketicilerin dürtüsel harcamalarını azaltan akıllı ürün süzgeci ve 72 saatlik bekleme mekanizmasıyla bilinçli yerel alışverişi desteklemek |
| **Teknoloji Yığını** | `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`, `MySQL 8.0 / MariaDB 10.4.32`, `HTML5`, `CSS3`, `JavaScript ES2023+` |
| **Geliştirme Metodolojisi** | Token dostu, 20 bağımsız faza (`faz-1.md` – `faz-20.md`) bölünmüş aşamalı ve test güdümlü yazılım geliştirme |

---

### Proje Özeti

**Pazarist**, yerel ekonominin temel yapı taşı olan mahalle, çarşı ve pasaj esnaflarını düşük teknik bariyerle dijital dünyaya taşıyan; aynı zamanda son kullanıcıları plansız ve dürtüsel alışverişe karşı koruyan **Yerel Esnaf Dijital Vitrin ve Akıllı Ürün Süzgeci Platformu**dur.

Platform iki temel değeri tek bir bütünleşik mimaride birleştirir:
1. **Esnaf Tarafında:** Her küçük işletmeye sıradan bir ilan sayfası yerine kurumsal kimliğini yansıtan kendine özgü bir **dijital vitrin**, fiziksel dükkânda arka raflarda/depoda kalan ürünleri sergileyebileceği **"Arka Raftan Vitrine"** kurgusu, gerçek zamanlı stok/sipariş takibi, müşteri soru-mesajlaşma kanalı ve mağaza performansını ölçen bir **analitik panel** sunar.
2. **Tüketici Tarafında:** İl, ilçe ve mahalle ölçeğinde güvenilir yerel esnafları keşfetme, çok kriterli hızlı ürün arama/filtreleme, mağazadan teslim alma veya yerel teslimat seçenekleriyle sipariş oluşturma ve özellikle **Akıllı Ürün Süzgeci & 72 Saat Bekleme Listesi** karar destek motoru sayesinde ihtiyacını objektif skorlarla değerlendirerek bilinçli satın alma kararı verme olanağı sağlar.

---

## 1. Problem Tanımı

Büyük e-ticaret pazaryerlerinin algoritmik reklam baskısı, yüksek komisyon oranları ve ani tüketimi tetikleyen ("son 2 ürün!", "fırsat bitiyor!") tasarım kalıpları, hem küçük yerel esnaflar hem de bilinçli tüketiciler açısından derin yapısal sorunlar üretmektedir:

1. **Yerel Esnaf İçin Yüksek Dijitalleşme Bariyeri ve Komisyon Baskısı:**
   Küçük esnafların kendi web sitesini kurması, güvenlik/bakım süreçlerini yürütmesi veya büyük pazaryerlerinin yüksek komisyon ve lojistik kurallarına uyum sağlaması ciddi maliyet ve teknik bilgi gerektirir. Bu durum yerel işletmelerin çevrimiçi görünürlüğünü ve sürdürülebilir kârlılığını kısıtlar.

2. **Fiziksel Vitrin Kısıtı ve "Görünmeyen Arka Raf Envanteri":**
   Fiziksel dükkânların sergileme alanı sınırlıdır. Esnafın elindeki kaliteli, işlevsel ve uygun fiyatlı pek çok ürün arka raflarda veya depoda kaldığı için müşteriler tarafından fark edilemez; zamanla atıl stoka dönüşerek doğrudan gelir kaybı doğurur.

3. **Mahalle / Konum Bazlı Yerel Keşif Eksikliği:**
   Tüketiciler kendi ilçelerindeki veya mahallelerindeki doğrulanmış yerel esnaflarda hangi ürünlerin anlık stokta bulunduğunu, hangi mağazadan aynı gün teslim alabileceklerini tek bir düzenli platform üzerinden sorgulayamamaktadır.

4. **Dürtüsel Harcama (Impulse Buying) ve Karar Destek Eksikliği:**
   Geleneksel alışveriş platformları kullanıcıyı düşünmeden, hızlıca satın almaya yönlendirir. Tüketicilerin bir ürünün gerçekten ihtiyaç olup olmadığını, bütçe/kullanım sıklığı/alternatif/dayanıklılık ekseninde ölçebileceği ve kararını soğutabileceği yapılandırılmış bir **akıllı süzgeç ve bekleme mekanizması** bulunmamaktadır.

5. **Dağınık Sipariş, Stok ve İletişim Süreçleri:**
   Yerel esnafla telefon veya sosyal medya mesajlaşmaları üzerinden yürütülen ürün sorma, stok teyidi, sipariş takibi ve teslimat planlaması kayıt dışı kalmakta; bu da hem esnaf için operasyonel yük hem de müşteri için güven ve takip eksikliği yaratmaktadır.

---

## 2. Çözüm Mimarisi

**Pazarist**, yukarıdaki sorunları bütüncül, güvenli, yüksek performanslı ve modüler biçimde çözmek üzere **20 fazlı** (Faz 1–10 Çekirdek Platform + Faz 11–16 İleri Değer & PWA + Faz 17–20 Mahalle Kültürü & Sosyal Etki) aşamalı bir mimari üzerine tasarlanmıştır. Sistem; modern standartlara uygun **Responsive Web/PWA Ön Yüzü**, **Python/FastAPI REST API Katmanı** ve **indekslenmiş ilişkisel SQL Veritabanı** olmak üzere üç ana katmandan oluşur.

```mermaid
flowchart TB
    subgraph Frontend["Sunum Katmanı (HTML5 / CSS3 / JavaScript ES2023+)"]
        UI1["Müşteri Keşif, Konum Filtreleme ve Mağaza Vitrinleri"]
        UI2["Akıllı Ürün Süzgeci ve 72 Saat Bekleme Paneli"]
        UI3["Sepet, Sipariş Takibi, Mesajlaşma ve Bildirimler"]
        UI4["Esnaf Yönetim Paneli (Vitrin, Stok, Sipariş ve Analitik)"]
    end

    subgraph Backend["Uygulama ve API Katmanı (Python 3.11+ / FastAPI 0.115.6 / Pydantic 2.10.3)"]
        API1["Kimlik Doğrulama (JWT) ve RBAC (Esnaf / Müşteri / Admin)"]
        API2["Mağaza Doğrulama, Dijital Vitrin ve Katalog/Stok Servisleri"]
        API3["Konum (İl/İlçe/Mahalle) Keşif ve Çok Kriterli Arama Motoru"]
        API4["Akıllı Ürün Süzgeci ve 72 Saat Bekleme Karar Motoru"]
        API5["Sepet, Sipariş, Mesajlaşma, Değerlendirme ve Bildirim Servisleri"]
    end

    subgraph Data["Veri ve Depolama Katmanı (SQLAlchemy 2.0.36 / MySQL 8.0 - MariaDB 10.4.32)"]
        DB[("İndekslenmiş İlişkisel Veritabanı\n(Kullanıcı, Mağaza, Ürün, Stok, Skor, Bekleme Listesi, Sipariş, Mesaj, Bildirim)")]
        CACHE[("Önbellek Katmanı (TTL Cache)\nve Güvenli Medya Depolama")]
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

### 2.1. Çekirdek Güvenlik, Kimlik Doğrulama ve Rol Mimarisi (Faz 1 – Faz 2)
- Tüm gizli yapılandırmalar yalnızca `.env` dosyasında saklanır ve `.gitignore` ile sürüm kontrolü dışında tutulur.
- `FastAPI 0.115.6` ve `Pydantic 2.10.3` ile tüm istek gövdeleri, yol ve sorgu parametreleri sunucu tarafında katı biçimde doğrulanır.
- `SQLAlchemy 2.0.36` ORM ve parametreli sorgular (`prepared statements`) kullanılarak SQL Injection riski tamamen ortadan kaldırılır.
- JWT tabanlı kısa ömürlü erişim (Access) ve yenileme (Refresh) oturum yönetimiyle **Esnaf**, **Müşteri** ve **Admin** rolleri endpoint ve veri sahipliği düzeyinde (RBAC / IDOR koruması) ayrıştırılır.

### 2.2. Esnaf Dijital Vitrin Yönetimi, "Arka Raftan Vitrine" ve Katalog/Stok Modülü (Faz 3 – Faz 4)
- Her yerel esnaf, Admin onaylı mağaza doğrulama akışından geçerek kendine özel URL'ye (`/magaza/[slug]`), kurumsal bilgilere, çalışma saatlerine ve vitrin düzenine sahip dijital mağazasını yönetir.
- Ürünler `vitrin` (Ana Vitrin), `arka_raf` (Arka Raftan Sergile) ve `taslak/pasif` görünürlük durumlarıyla sınıflandırılır; böylece fiziksel dükkânda sergilenemeyen ürünler dijital raflarda öne çıkarılır.
- Kategori hiyerarşisi, kritik stok eşiği takibi, güvenli dosya yükleme (MIME/magic bytes doğrulama, boyut limiti ve optimizasyon) ile envanter yönetimi tek merkezden yürütülür.

### 2.3. Konum (İl/İlçe/Mahalle) Bazlı Keşif ve Çok Kriterli Arama Motoru (Faz 5)
- Tüketiciler il, ilçe ve mahalle seçerek kendi çevrelerindeki doğrulanmış yerel esnafları ve anlık stokta olan ürünleri keşfedebilir.
- Anahtar kelime, kategori, fiyat aralığı, görünürlük etiketi (ana vitrin / arka raf fırsatı), mağaza puanı ve stok durumu kriterleriyle birleşik filtreleme ve sıralama yapılır.
- Veritabanı bileşik indeksleri (`INDEX`), `SELECT *` yasağı, zorunlu sayfalama (`pagination`), önbellekleme (`caching`) ve ön yüzde `debounce` kullanımıyla yüksek arama hızı garanti altına alınır.

### 2.4. Akıllı Ürün Süzgeci ve Dürtüsel Harcama Önleyici Karar Destek Motoru (Faz 6)
- Pazarist'i klasik e-ticaret sitelerinden ayıran en yenilikçi modüldür.
- Kullanıcı bir ürünü satın almadan önce **Akıllı Ürün Süzgeci**'nden geçirebilir: İhtiyaç düzeyi, bütçe uyumu, kullanım sıklığı, mevcut alternatif sahipliği ve yerel/sürdürülebilirlik değeri gibi kriterler üzerinden ağırlıklı bir **Bilinçli Satın Alma Skoru (0–100)** hesaplanır ve açıklayıcı karar önerisi sunulur.
- Eşik değerin altında kalan veya kullanıcının emin olamadığı ürünler doğrudan **72 Saat Bekleme Listesi**'ne eklenir; geri sayım tamamlandığında kullanıcıya hatırlatma yapılarak dürtüsel satın alma yerine gerçek ihtiyaç odaklı karar vermesi desteklenir.

### 2.5. Sepet, Sipariş ve Yerel Teslimat / Mağazadan Teslim Alma Akışı (Faz 7)
- Atomik stok doğrulaması ve transaction bütünlüğü ile sepetten siparişe geçiş yönetilir; eşzamanlı stok tükenmesi ve negatif stok gibi uç durumlar (edge-case) engellenir.
- Yerel ticaretin doğasına uygun olarak **Mağazadan Teslim Alma (Gel-Al)** ve **Yerel/Mahalle İçi Teslimat** seçenekleri sunulur; sipariş durum yaşam döngüsü (`beklemede`, `onaylandi`, `hazirlaniyor`, `teslime_hazir`, `tamamlandi`, `iptal`) hem esnaf hem müşteri tarafından anlık izlenir.

### 2.6. Esnaf-Müşteri Mesajlaşma, Değerlendirme, Bildirim ve Analitik Panel (Faz 8 – Faz 9)
- Müşteriler ürün veya mağaza hakkında doğrudan esnafa soru yöneltebilir; esnaf soruları yanıtlayıp isterse sık sorulan soruları ürün sayfasında herkese açık hâle getirebilir.
- Yalnızca tamamlanmış sipariş sahibi müşterilerin puan ve yorum bırakabildiği doğrulanmış değerlendirme sistemiyle mağaza güven skoru oluşturulur.
- Yeni sipariş, kritik stok uyarısı, gelen soru, 72 saat bekleme süresi dolumu ve mağaza doğrulama olayları için bildirim merkezi çalışır.
- Esnaf yönetim panelinde özet **Analitik Dashboard** (en çok görüntülenen ürünler, arka raf dönüşüm oranı, sipariş özeti, kritik stok uyarıları ve ortalama mağaza puanı) sunulur.

### 2.7. Kalite Güvencesi, Performans Optimizasyonu ve Çekirdek Sürüm Finali (Faz 10)
- `pytest` ve `httpx` ile uçtan uca fonksiyonel testler, güvenlik/yetkilendirme sınır testleri, stok çakışması ve 72 saat bekleme listesi zaman aşımı gibi uç durum (edge-case) doğrulamaları tamamlanır.
- SQL sorgu planları (`EXPLAIN`), indeks verimliliği, sayfalama, cache isabet oranı, XSS/CSRF/SQLi güvenliği ve responsive erişilebilirlik (WCAG 2.1 AA) denetimleri yapılarak çekirdek sürüm (`v1.0`) stabilize edilir.

### 2.8. İleri Değer, İş Zekâsı, Güvenlik ve PWA Canlı Yayın Modülleri (Faz 11 – Faz 16)
- **QR Fiziksel-Dijital Köprü & Takip (Faz 11):** Esnaf vitrinine asılabilen QR kod afişleriyle müşteriler anında dijital mağaza ve arka raf ürünlerine erişir; favori mağaza/ürün takibi ile fiyat düşüşü ve tekrar stok bildirimleri alır.
- **Arka Raf Fırsat Paketleri & Şeffaf Fiyat Geçmişi (Faz 12):** Esnaf atıl stoklarını paketler ve mahalle sadakat kuponlarıyla eritirken, son 30 günün fiyat geçmişi kaydı sahte indirimleri engeller.
- **Kişisel Bütçe Limiti & Tasarruf Raporu (Faz 13):** Bilinçli tüketiciler aylık harcama sınırı koyar, sepet aşım uyarısı alır ve 72 Saat Bekleme Listesi'yle korudukları bütçeyi aylık raporlarla izler.
- **Esnaf İş Zekâsı (BI) & CSV/PDF Raporlama (Faz 14):** Arka raf dönüşüm oranı, çok görüntülenip satılmayan ürün analizleri, stok devir hızı ve muhasebe uyumlu güvenli CSV/PDF raporlar üretilir.
- **Denetim Kayıtları, Moderasyon ve KVKK (Faz 15):** Kritik güvenlik olayları değiştirilemez `audit_logs` tablosuna işlenir; şikâyet/moderasyon akışı ve KVKK uyumlu veri dışa aktarma/hesap anonimleştirme sunulur.
- **PWA ve Canlı Yayın Hazırlığı (Faz 16):** Web Manifest ve Service Worker ile uygulama telefon ana ekranına kurulabilir hâle gelir; veritabanı yedekleme betikleri ve üretim yapılandırmasıyla platform canlıya hazır teslim edilir. Yayından önce yapılan güvenlik taramasının bulguları ve düzeltmeleri [`docs/GUVENLIK_RAPORU.md`](./docs/GUVENLIK_RAPORU.md) dosyasındadır.

### 2.9. Fark Yaratan Mahalle Kültürü, Sürdürülebilirlik ve Sosyal Etki Modülleri (Faz 17 – Faz 20)
- **"Mahallede Var mı?" Ters Talep ve Teklif Eşleştirme (Faz 17):** Müşteri aradığı niş veya arka rafta saklı ürünü ihtiyaç panosuna yazar; mahalledeki doğrulanmış esnaflar depolarındaki uygun ürünlerle fiyat ve Gel-Al süresi teklifi gönderir.
- **"Önce Tamir Et / Yenile" Yerel Usta Rehberi ve Sürdürülebilirlik Etki Kartı (Faz 18):** Akıllı Ürün Süzgeci yenisini almadan önce mahalledeki tamir ustalarını önerebilir; her Gel-Al siparişi, tamir ve 72 saatlik tasarruf kararı kullanıcının karbon/yerel ekonomi etki kartına yansır.
- **"Askıda Mahalle" Sosyal Dayanışma ve Topluluk Koleksiyonları (Faz 19):** Köklü "askıda ürün" kültürü anonim tek kullanımlık teslim kodları ve suistimal korumalı sayaçlarla şeffaf dijital dayanışmaya dönüşür; mevsimlik mahalle seçkileriyle yerel keşif güçlenir.
- **"Ustanın Hikâyesi" Zanaat Kartları ve Bilinçli Komşu Profili (Faz 20):** Esnafın emeğini ve arka raf ürünlerinin öyküsünü anlatan zanaat kartları ile harcamayı değil bilinçli/yerel davranışı ödüllendiren Bilinçli Komşu profili sunulur ve tüm 20 fazın nihai sistem doğrulaması tamamlanır.

---

## 3. Hedef Kitle

Pazarist, yerel ekonomi ekosistemindeki üç temel paydaş grubunun ihtiyaçlarına doğrudan yanıt verir:

| Hedef Grup | Profil | Temel İhtiyaç ve Platformdan Beklenti |
| :--- | :--- | :--- |
| **1. Yerel Esnaflar ve Küçük İşletmeler (Birincil)** | Mahalle, çarşı ve pasaj esnafları; tuhafiye, kırtasiye, züccaciye, butik, hırdavat, aktar ve benzeri yerel işletmeler | Teknik uzmanlık ve yüksek maliyet olmadan kendine ait dijital vitrine sahip olmak; arka raflarda kalan ürünleri görünür kılmak; stok, sipariş, müşteri soruları ve temel satış analizlerini tek panelden kolayca yönetmek |
| **2. Bilinçli Tüketiciler ve Mahalle Alıcıları (Birincil)** | Yerel esnafı desteklemek isteyen, bütçesini ve tüketim alışkanlıklarını kontrollü yöneten bireysel kullanıcılar | Kendi il/ilçe/mahallesindeki doğrulanmış esnafları ve gizli kalmış ürünleri kolayca keşfetmek; Akıllı Ürün Süzgeci ve 72 Saat Bekleme Listesi ile dürtüsel harcamadan kaçınarak doğru ürünü güvenle satın almak veya mağazadan teslim almak |
| **3. Platform Yöneticileri ve Akademik Paydaşlar (İkincil)** | Sistem yöneticileri (Admin), proje danışmanı ve değerlendirme jürisi | Esnaf doğrulama ve içerik güvenliğini denetlemek; 20 fazlı geliştirme sürecinin güvenlik, performans, UX ve front-end tasarım kalitesi ölçütlerine (C basamağı rubrik kriterlerine) tam uyumunu doğrulamak |

---

## 4. Hedeflenen Kazanımlar

### 4.1. Yerel Esnaf İçin Kazanımlar
- **Düşük Maliyetli Dijital Dönüşüm:** Özel yazılım veya ajans maliyeti olmadan dakika içinde kurumsal görünümlü dijital mağaza açma.
- **Atıl ve Arka Raf Stoklarının Gelire Dönüşmesi:** Fiziksel vitrine sığmayan ürünlerin dijital "Arka Raftan Vitrine" alanında sergilenmesiyle ek ciro elde etme.
- **Veriye Dayalı Mağaza Yönetimi:** Analitik panel, kritik stok uyarıları ve müşteri soru/yorum kayıtlarıyla hangi ürünün talep gördüğünü somut verilerle izleme.
- **Yerel Güven ve Sadakat:** Doğrulanmış mağaza rozeti, doğrudan soru-cevap iletişimi ve Gel-Al kolaylığı sayesinde mahalle müşterisiyle kalıcı bağ kurma.

### 4.2. Bilinçli Tüketiciler İçin Kazanımlar
- **Dürtüsel Harcamada Somut Azalma:** Akıllı Ürün Süzgeci skorlaması ve 72 Saat Bekleme Listesi sayesinde pişmanlık yaratan anlık harcamaları önleme ve bütçe tasarrufu sağlama.
- **Konum Odaklı Hızlı Erişim:** Kargo beklemeden, mahallesindeki veya ilçesindeki esnafın stoktaki ürününü görerek aynı gün mağazadan teslim alma.
- **Şeffaf Karşılaştırma ve Güvenli İletişim:** Doğrulanmış sipariş yorumları, net fiyat/stok bilgisi ve esnafa doğrudan soru sorma özelliğiyle sürprizsiz alışveriş deneyimi.

### 4.3. Toplumsal ve Yerel Ekonomi Kazanımları
- **Yerel Sermayenin Mahallede Kalması:** Tüketici harcamalarının yerel esnafa yönelmesiyle mahalle ekonomisinin ve esnaf kültürünün güçlenmesi.
- **Sürdürülebilir Tüketim Alışkanlığı:** İhtiyaç dışı tüketimin ve gereksiz kargo taşımacılığının (Gel-Al modeliyle) azaltılması.

### 4.4. Yazılım Mühendisliği ve Akademik Kazanımlar
- **4 Temel İlkeye Tam Uyum:** Güvenlik (`.env`, JWT, RBAC, parametreli sorgular, Pydantic, XSS), Performans (INDEX, `SELECT *` yasağı, pagination, caching, debounce), UX (Türkçe hata mesajları, loading/toast/empty state) ve Front-End Tasarım Kalitesi (responsive tasarım, renk/tipografi sistemi, erişilebilir kontrast, modüler bileşenler) standartlarının eksiksiz uygulanması.
- **Token Dostu, İzlenebilir 20 Fazlı Geliştirme Disiplini:** Her fazın ayrı bir yol haritası dosyasında (`docs/roadmap/faz-1.md` – `faz-20.md`) ve ayrı bir sohbet oturumunda, doğrulanabilir `[ ]` kontrol listeleri ve testlerle yürütülmesi.
