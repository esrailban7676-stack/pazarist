# Pazarist — Proje Makalesi

> **"Her Küçük Esnafa Kendi Dijital Vitrini, Arka Raftaki Her Ürüne Yeni Bir Görünürlük"**

| Proje Bilgisi | Açıklama |
| :--- | :--- |
| **Proje Adı** | Pazarist |
| **Platform Kapsamı** | Web Tabanlı Pazar Yeri, Dijital Vitrin ve Mobil Uygulama |
| **Temel Amaç** | Küçük esnafları dijital dünyaya taşımak; her esnafa kendine ait mini web sitesi/dijital mağaza alanı sunarak vitrine çıkmayan ve arka planda kalan ürünler dâhil tüm envanteri görünür kılmak |
| **Mimari Yaklaşım** | Web + Mobil İstemci, Python Tabanlı Ortak Servis/API Katmanı ve İlişkisel SQL Veritabanı |

### Proje Özeti

**Pazarist**, yerel ekonominin temel dinamiğini oluşturan küçük esnafları düşük giriş engeliyle dijital dünyaya taşıyan, **web ve mobil uygulama destekli** bir pazar yeri ve dijital vitrin platformudur. Platform, her esnafa yalnızca sıradan bir ilan profili değil, kendine ait özel bir **dijital mağaza / mini web sitesi** deneyimi sunar. Pazarist'in en ayırt edici özelliği, esnafın fiziksel dükkân içinde görünmeyen, vitrine çıkamayan, arka raflarda ya da depoda kalan ürünleri dâhil tüm ürün çeşitliliğini hem web arayüzü hem de mobil uygulama üzerinden saniyeler içinde dijital raflara taşıyabilmesidir. Bu bütüncül yaklaşım sayesinde küçük esnafın çevrimiçi görünürlüğünün, marka bilinirliğinin ve satış/kazanç potansiyelinin sürdürülebilir biçimde artırılması hedeflenmektedir.

---

## 1. Problem Tanımı

Dijital ticaretin hızla büyüdüğü günümüzde büyük ölçekli perakendeciler gelişmiş e-ticaret altyapıları ve mobil uygulamalarla müşteri erişimini her geçen gün genişletirken, mahalle, çarşı ve pasaj kültürünün taşıyıcısı olan küçük esnaflar bu dönüşümün dışında kalma riskiyle karşı karşıyadır. Saha gerçekleri ve kullanıcı davranışları incelendiğinde, hem esnaf hem de tüketici tarafında dört temel yapısal problem öne çıkmaktadır:

1. **Teknik Bilgi, Zaman ve Maliyet Engelleri:**
   Küçük esnafların kendilerine ait bir web sitesi veya mobil uygulama geliştirmesi, alan adı/sunucu barındırma süreçlerini yürütmesi, tasarım ve güvenlik güncellemelerini takip etmesi yüksek maliyet, teknik uzmanlık ve düzenli zaman yatırımı gerektirmektedir. Bu engeller, pek çok yerel işletmenin dijital dünyada profesyonel ve düzenli bir varlık oluşturmasını doğrudan kısıtlamaktadır.

2. **Fiziksel Mağaza Kısıtı ve "Görünmeyen Ürün" Sorunu:**
   Fiziksel dükkânların vitrin ve sergileme alanları sınırlıdır. Bu nedenle esnafın elinde bulunan pek çok kaliteli, işlevsel ve satışa hazır ürün arka raflarda, kutularda veya depoda kalmakta; fiziksel vitrine çıkamadığı için potansiyel müşterilerin dikkatinden tamamen kaçmaktadır. Görünmeyen bu envanter zamanla atıl stok hâline gelerek esnaf açısından doğrudan gelir kaybına yol açmaktadır.

3. **Sınırlı Müşteri Kitlesi ve Düşük Marka Bilinirliği:**
   Küçük işletmelerin müşteri erişimi ağırlıklı olarak dükkânın önünden geçen, mahalleyi bilen veya kulaktan kulağa tavsiyeyle gelen yerel çevreyle sınırlı kalmaktadır. Dijital keşfedilebilirliğin bulunmaması, hem yeni müşteri kazanımını hem de işletmenin uzun vadeli büyüme ve satış hacmini daraltmaktadır.

4. **Alıcılar İçin Dağınık Ürün Erişimi ve Karşılaştırma Eksikliği:**
   Tüketiciler, yerel esnaflarda bulunan çeşitli, uygun ve ulaşılabilir ürünlere web veya mobil cihazları üzerinden tek bir düzenli platform aracılığıyla göz atamamaktadır. Hangi mağazada hangi ürünün bulunduğunu bilmek, seçenekleri incelemek ve farklı esnaflar arasında kolayca karşılaştırma yapmak pratik bir dijital altyapı olmadığı için oldukça güçleşmektedir.

---

## 2. Çözüm Mimarisi

**Pazarist**, tanımlanan sorunlara kalıcı ve erişilebilir bir çözüm üretmek amacıyla her küçük esnafa *"kendine ait küçük bir web sitesi / dijital vitrin"* hissi veren, **web arayüzü ile mobil uygulamayı tek bir ortak arka uç üzerinden yöneten** modüler ve ölçeklenebilir bir sistem mimarisiyle tasarlanmıştır.

```mermaid
flowchart TB
    subgraph Istemci["İstemci Katmanı (Çok Platformlu Erişim)"]
        W["Web Dijital Vitrin ve Mağaza Arayüzü"]
        M["Mobil Uygulama (Esnaf ve Alıcı Deneyimi)"]
    end

    subgraph Uygulama["Uygulama ve İş Mantığı Katmanı (Python Backend / API)"]
        A["Kimlik Doğrulama ve Hesap Yönetimi"]
        B["Mağaza ve Ürün CRUD Servisleri"]
        C["Vitrin, Etiket ve Filtreleme Motoru"]
    end

    subgraph Veri["Veri Katmanı (İlişkisel SQL Veritabanı)"]
        D[("Esnaf, Mağaza, Ürün, Kategori, Stok ve Etkileşim Kayıtları")]
    end

    W --> A
    W --> B
    W --> C
    M --> A
    M --> B
    M --> C
    A --> D
    B --> D
    C --> D
```

### 2.1. Dijital Mağaza / Vitrin Katmanı (Web Frontend)
Son kullanıcıların ve esnafların tarayıcı üzerinden eriştiği bu katman, sade, anlaşılır ve kullanıcı dostu bir deneyim üzerine kuruludur:
- **Esnaf Profili ve Mağaza Kimliği Sayfası:** Her işletmeye özel mağaza başlığı, tanıtım bilgisi ve kurumsal görünüm sunan mini web sitesi yapısı.
- **Ürün ve Görünürlük Yönetimi Ekranları:** Esnafın teknik bilgiye ihtiyaç duymadan yeni ürün eklemesine, mevcut ürünleri düzenlemesine ve sergileme durumunu tek tıkla yönetmesine olanak tanıyan kontrol paneli.
- **Keşif, Arama ve Filtreleme Arayüzü:** Kategori bazlı gezinme, anahtar kelimeyle hızlı arama, filtreleme ve zenginleştirilmiş ürün detay görünümleri.
- **Responsive Tasarım:** Masaüstü, tablet ve mobil tarayıcılarda tutarlı çalışan uyarlanabilir arayüz bileşenleri.

### 2.2. Mobil Uygulama Katmanı (Mobile Client)
Web platformuna ek olarak geliştirilecek mobil uygulama, küçük esnafın günlük iş akışına hız ve pratiklik kazandırır:
- **Anlık Ürün Yükleme ve Dükkân İçi Yönetim:** Esnaf, bilgisayar başına geçmeye gerek kalmadan akıllı telefon kamerasıyla ürün fotoğrafı çekip açıklamasıyla birlikte doğrudan dijital vitrinine ekleyebilir; stok ve görünürlük durumunu anında güncelleyebilir.
- **Her Yerden Kesintisiz Alıcı Erişimi:** Alıcılar hareket hâlindeyken yerel esnafların dijital mağazalarını gezebilir, aradıkları ürünleri kolayca inceleyebilir ve yeni listelenen fırsatları takip edebilir.

### 2.3. Uygulama ve İş Mantığı Katmanı (Backend / API)
**Python tabanlı servis mimarisi** ile kurgulanan bu katman, hem web hem de mobil istemcilere ortak API uç noktaları sunarak veri tutarlılığı ve geliştirme verimliliği sağlar:
- **Kullanıcı ve Esnaf Hesap Yönetimi:** Kayıt, giriş, rol bazlı yetkilendirme ve profil yönetimi süreçleri.
- **Mağaza ve Ürün CRUD Servisleri:** Mağaza ve ürün kayıtlarının güvenli biçimde oluşturulması, okunması, güncellenmesi ve silinmesi.
- **Vitrin, Filtreleme ve Durum Yönetimi:** Ürünlerin kategori, etiket, stok ve vitrin görünürlüğü kurallarına göre dinamik biçimde sunulması ile güvenli veri akışı kontrolü.

### 2.4. Veri Katmanı (Veritabanı)
Platformun tüm yapısal verileri **ilişkisel bir SQL veritabanı** üzerinde bütünlük ve performans ilkeleri gözetilerek modellenir:
- Esnaf ve mağaza kimlik kayıtları,
- Ürün detayları, fiyat/açıklama alanları ve kategori ilişkileri,
- Stok, aktiflik ve vitrin görünürlük durumları,
- Temel kullanıcı etkileşim ve sorgulama kayıtları.

Bu yapı sayesinde web ve mobil istemciler aynı güncel veri kaynağı üzerinden eşzamanlı ve tutarlı biçimde çalışır.

### 2.5. Özgün Vitrin Mantığı: "Arka Raftan Dijital Vitrine"
Pazarist'i standart listeleme sistemlerinden ayıran temel yaklaşım, fiziksel mağazanın alan sınırlarını dijital ortamda ortadan kaldıran esnek vitrin kurgusudur. Her esnaf, kendi mağaza sayfasında:
- **Öne Çıkan Vitrin Ürünleri** ile mağazasının ana ürün grubunu sergileyebilir,
- **Arka Rafta / Depoda Kalan ve Fiziksel Vitrine Çıkamayan Ürünler** için ise ayrı başlık, etiket veya özel kategori mantığını kullanarak görünmeyen envanterini dijital raflarda alıcılarla buluşturabilir.

---

## 3. Hedef Kitle

Pazarist, yerel ticaret ekosistemindeki temel aktörlerin ve akademik değerlendirme süreçlerinin beklentilerini karşılayacak şekilde üç ana hedef grup ekseninde konumlandırılmıştır:

| Hedef Grup | Profil | Temel İhtiyaç ve Platformdan Beklenti |
| :--- | :--- | :--- |
| **Birincil Hedef Kitle (Küçük Esnaf ve Yerel İşletmeler)** | Mahalle, çarşı ve pasaj esnafları ile küçük ölçekli yerel işletmeler | Teknik yük ve yüksek maliyet olmadan kendine ait dijital vitrine/mini web sitesine sahip olmak; web ve mobil uygulama üzerinden tüm ürünlerini (özellikle görünmeyen ve atıl kalmaya aday stoklarını) sergileyerek daha geniş kitlelere ulaşmak ve gelirini artırmak |
| **İkincil Hedef Kitle (Alıcılar / Son Kullanıcılar)** | Yerel esnaftan alışveriş yapmak isteyen bireysel tüketiciler | Farklı esnafların ürünlerini web veya mobil uygulama üzerinden tek bir düzenli platformda incelemek, karşılaştırmak ve fiziksel vitrinlerde gözden kaçabilecek özel/ekonomik ürünleri kolayca keşfetmek |
| **Akademik Paydaşlar** | Danışman öğretim elemanı ve akademik proje süreci değerlendiricileri | Projenin problem-çözüm tutarlılığını, çok platformlu yazılım mimarisini, dokümantasyon disiplinini ve aşamalı geliştirme çıktılarının akademik ölçütlere uygunluğunu değerlendirmek |

---

## 4. Kazanımlar

Pazarist projesinin hayata geçirilmesiyle esnaf, alıcı ve yazılım mühendisliği/akademik süreçler boyutunda somut ve ölçülebilir kazanımlar elde edilmesi hedeflenmektedir:

### 4.1. Esnaf İçin Kazanımlar
- **Düşük Bariyerli Dijitalleşme:** Teknik karmaşıklık ve yüksek kurulum/bakım maliyetleri yaşamadan kendine ait düzenli bir dijital mağaza/vitrin sahibi olma.
- **Görünmeyen Ürünlerden Ek Gelir Üretimi:** Fiziksel dükkânda arka raflarda kalan veya vitrine sığmayan ürünlerin dijital raflarda sergilenmesiyle atıl stokları satışa dönüştürme ve kazanç potansiyelini artırma.
- **Mobil Pratiklik ve Zaman Tasarrufu:** Mobil uygulama desteği sayesinde dükkân içindeyken ürün fotoğrafı ekleme, fiyat/stok güncelleme ve vitrin yönetimini dakikalar içinde gerçekleştirme.
- **Artan Bilinirlik ve Yeni Müşteri Erişimi:** Fiziksel lokasyon sınırlarını aşarak işletmenin ve ürün çeşitliliğinin daha geniş bir çevrede tanınmasını sağlama.

### 4.2. Alıcı İçin Kazanımlar
- **Tek Noktadan Çoklu Mağaza Erişimi:** Farklı yerel esnafların ürünlerine web ve mobil uygulama üzerinden her yerden hızlı, düzenli ve kategorize edilmiş biçimde ulaşma.
- **Şeffaf ve Mağaza Bazlı İnceleme:** Esnaf profillerini ve ürün çeşitliliğini tek ekranda karşılaştırarak bilinçli alışveriş kararı verebilme.
- **Gizli Kalmış Ürünleri Keşfetme Kolaylığı:** Fiziksel mağaza vitrinlerinde fark edilmeyebilecek, depoda veya arka raflarda bekleyen uygun ve özgün ürünlere zahmetsizce erişebilme.

### 4.3. Proje ve Geliştirme Kazanımları
- **Uçtan Uca Çok Platformlu Mimari Deneyimi:** Gerçek bir ticari ve toplumsal ihtiyaca yönelik web arayüzü, mobil uygulama, Python tabanlı ortak API servisleri ve ilişkisel SQL veritabanını kapsayan bütünsel bir yazılım mimarisi kurgulama.
- **Ölçülebilir Mühendislik ve Akademik Çıktı:** Modüler tasarım, düzenli teknik dokümantasyon ve versiyon kontrolü pratikleriyle sürdürülebilir, test edilebilir ve akademik standartlarda sunulabilir bir yazılım ürünü ortaya koyma.
