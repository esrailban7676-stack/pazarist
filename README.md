# pazarist# Pazarist — Proje Makalesi

**Proje Özeti:** Pazarist, küçük esnafları dijital dünyaya taşıyan ve her esnafa kendine ait özel bir dijital mağaza/vitrin (mini web sitesi) alanı sunan **web ve mobil uygulama destekli** pazar yeri ve vitrin platformudur. Platform, esnafın dükkân içinde görünmeyen, fiziksel vitrine çıkmayan veya stokta arka planda kalan ürünleri dâhil tüm ürünlerini hem web arayüzü hem de mobil uygulama üzerinden kolayca sisteme girip sergilemesine olanak tanır. Bu sayede küçük esnafın görünürlüğünü, marka bilinirliğini ve satış/kazanç potansiyelini artırmayı hedefler.

---

## 1. Problem Tanımı

Günümüzde ticaret hızla dijitalleşirken, yerel ekonominin temel unsurlarından biri olan küçük esnaf ve yerel işletmeler bu dönüşüme uyum sağlamakta çeşitli yapısal engellerle karşılaşmaktadır. Mevcut durum incelendiğinde, hem esnaf hem de alıcı tarafında öne çıkan temel problemler aşağıda özetlenmektedir:

- **Teknik Bilgi, Zaman ve Maliyet Engelleri:** Küçük esnaflar kendi web sitelerini veya mobil uygulamalarını kurma, barındırma ve düzenli olarak yönetme süreçlerinde teknik bilgi, zaman ve maliyet engelleriyle karşılaşmaktadır. Bu durum, işletmelerin dijital dünyada sürdürülebilir ve profesyonel bir varlık oluşturmasını zorlaştırmaktadır.
- **Fiziksel Alan Kısıtı ve Görünmeyen Ürünler:** Fiziksel mağaza alanının sınırlı olması nedeniyle dükkân içinde görünmeyen, arka raflarda ya da depoda kalan veya vitrine konulmayan pek çok ürün potansiyel müşterilerin dikkatinden kaçmakta ve değerlendirilememektedir.
- **Sınırlı Müşteri Kitlesi ve Düşük Bilinirlik:** Küçük esnafın müşteri kitlesi ağırlıklı olarak fiziksel olarak mağazaya uğrayan veya çevresini bilen kişilerle sınırlı kalmaktadır. Erişim alanının dar olması, işletmelerin hem marka bilinirliğini hem de satış hacmini kısıtlamaktadır.
- **Tüketiciler İçin Dağınık Ürün Erişimi ve Karşılaştırma Eksikliği:** Müşteriler, farklı esnaflardaki çeşitli, uygun ve ulaşılabilir ürünlere web veya mobil cihazları üzerinden tek bir düzenli platform aracılığıyla kolayca göz atamamakta ve mağazalar arasında pratik biçimde karşılaştırma yapamamaktadır.

---

## 2. Çözüm Mimarisi

Pazarist, her küçük esnafa "kendine ait küçük bir web sitesi / dijital vitrin" hissi veren, web arayüzü ile mobil uygulamayı ortak bir arka uç üzerinden besleyen modüler ve ölçeklenebilir bir uygulama mimarisiyle tasarlanır. Platformun mimari bileşenleri beş temel başlık altında kurgulanmıştır:

- **Dijital Mağaza / Vitrin Katmanı (Web Frontend):** Son kullanıcıların ve esnafların tarayıcı üzerinden sistemle doğrudan etkileşim kurduğu arayüz katmanıdır. Esnaf profili ve mağaza kimliği sayfası, ürün ekleme/düzenleme ve görünürlük yönetimi ekranları, kategori/filtreleme ve arama özellikleri, ürün detay görünümleri ile kullanıcı dostu ve farklı ekran boyutlarına uyumlu (responsive) arayüz bileşenlerini kapsar.
- **Mobil Uygulama Katmanı (Mobile Client):** Web platformuna ek olarak geliştirilecek mobil uygulama, hem esnaf hem de alıcı deneyimini hareket hâlindeyken erişilebilir kılar. Esnaflar dükkân içindeyken akıllı telefonlarıyla doğrudan ürün fotoğrafı ekleyip stok ve vitrin görünürlüğünü anlık olarak güncelleyebilir; alıcılar ise her an her yerden mağazaları gezip ürünleri inceleyebilir.
- **Uygulama ve İş Mantığı Katmanı (Backend / API):** Python tabanlı servis mimarisi üzerine inşa edilen bu katman, hem web hem de mobil istemcilere ortak API servisleri sunar. Kullanıcı ve esnaf hesap yönetimi, mağaza ve ürün CRUD (oluşturma, okuma, güncelleme, silme) işlemleri, vitrin/ürün filtreleme ve durum yönetimi servisleri ile güvenli ve tutarlı veri akışını yönetir.
- **Veri Katmanı (Veritabanı):** Esnaf ve mağaza kayıtları, ürünler, kategoriler, stok/görünürlük durumları ve temel etkileşim kayıtlarının web ve mobil istemciler arasında eşzamanlı ve bütünlüklü biçimde saklandığı ilişkisel SQL veritabanı yapısından oluşur.
- **Vitrin Mantığı:** Her esnaf, kendi mağaza sayfasında öne çıkan ürünlerin yanı sıra dükkânda arka planda kalan veya fiziksel vitrinde yer bulamayan ürünleri de ayrı başlık, etiket veya kategori mantığıyla listeleyerek dijital raflarda görünür hâle getirebilir.

---

## 3. Hedef Kitle

Pazarist, yerel ticaret ekosistemindeki temel aktörlerin ve akademik proje değerlendirme sürecinin ihtiyaçlarına yönelik üç hedef gruba hitap etmektedir:

- **Birincil Hedef Kitle (Küçük Esnaf ve Yerel İşletmeler):** Kendi web sitesine ve dijital mağaza alanına sahip olmak isteyen, ürünlerini web ve mobil uygulama üzerinden kolayca yöneterek daha geniş kitlelere duyurmayı amaçlayan ve dükkândaki görünmeyen/atıl kalmaya aday ürünleri değerlendirerek gelirini artırmak isteyen mahalle, çarşı ve pasaj esnafları ile küçük işletmelerdir.
- **İkincil Hedef Kitle (Alıcılar / Son Kullanıcılar):** Yerel esnaftan alışveriş yapmak, farklı mağazaların ürünlerini web veya mobil uygulama üzerinden tek noktadan incelemek ve mağazalarda gözden kaçan ya da özel olarak listelenen ürünleri keşfetmek isteyen kullanıcılardır.
- **Akademik Paydaşlar:** Projenin kapsamını, mimarisini ve geliştirme aşamalarını değerlendiren danışman öğretim elemanı ve proje süreci paydaşlarıdır.

---

## 4. Kazanımlar

Pazarist platformunun geliştirilmesiyle birlikte esnaf, alıcı ve yazılım geliştirme süreçleri açısından aşağıdaki kazanımların elde edilmesi hedeflenmektedir:

- **Esnaf İçin Kazanımlar:** Teknik karmaşıklık yaşamadan kendine ait dijital bir vitrine sahip olma, mobil uygulama desteğiyle dükkân içinden hızlıca ürün ekleyip vitrin yönetebilme, görünmeyen veya arka planda kalan ürünlerin sergilenmesiyle ek satış ve kazanç imkânı yakalama, esnaf ve ürün bilinirliğini artırma.
- **Alıcı İçin Kazanımlar:** Çeşitli esnafların ürünlerine web ve mobil uygulama üzerinden her yerden tek bir platformla kolay erişim sağlama, mağaza bazlı inceleme yapabilme ve fiziksel vitrinde fark edilmeyebilecek ürünlere zahmetsizce ulaşabilme kolaylığı.
- **Proje ve Geliştirme Kazanımları:** Gerçek bir ticari ve toplumsal ihtiyaca yönelik uçtan uca çok platformlu (web + mobil) uygulama, ortak API ve ilişkisel veritabanı mimarisi kurgulama; düzenli dokümantasyon ve versiyon kontrolü pratikleriyle ölçülebilir ve sunulabilir bir ürün ortaya koyma.
