# Pazarist Kullanım Kılavuzu

Bu kılavuz, siteyi ilk kez açan birinin Pazarist'i tanıması ve denemesi için hazırlandı.

**Canlı site:** https://pazarist.onrender.com

> Site ücretsiz sunucuda çalışır. Bir süre kimse girmediyse ilk açılış yaklaşık 1 dakika sürer.

| Bölüm | |
| :--- | :--- |
| [1. Pazarist nedir?](#1-pazarist-nedir) | [5. Esnaf olarak kullan](#5-esnaf-olarak-kullan) |
| [2. Siteyi aç ve giriş yap](#2-siteyi-aç-ve-giriş-yap) | [6. Yönetici olarak kullan](#6-yönetici-olarak-kullan) |
| [3. 10 dakikada incele](#3-10-dakikada-incele) | [7. Değerlendirme için nereye bakılır?](#7-değerlendirme-için-nereye-bakılır) |
| [4. Müşteri olarak kullan](#4-müşteri-olarak-kullan) | [8. Sık sorulanlar](#8-sık-sorulanlar) |

---

## 1. Pazarist nedir?

Pazarist, mahalle esnafının ürünlerini internette gösterdiği, müşterinin de almadan önce düşünmesine yardım eden bir sitedir.

- **Esnaf** dükkânını açar, ürünlerini koyar, siparişlerini yönetir.
- **Müşteri** yakınındaki dükkânları gezer, siparişini verir, ödemesini teslimde yapar.
- **Yönetici** dükkân başvurularını onaylar, siteyi denetler.

Diğer alışveriş sitelerinden en büyük farkı **Akıllı Süzgeç**'tir: "Buna gerçekten ihtiyacın var mı?" diye sorar ve puan verir.

## 2. Siteyi aç ve giriş yap

Dükkânlara ve ürünlere bakmak için **hesap gerekmez**. Sipariş vermek için sağ üstteki **Giriş yap** ya da **Kayıt ol** düğmesine bas.

| Rol | E-posta | Ne görünür? |
| :--- | :--- | :--- |
| Müşteri | `musteri@pazarist.com` | Sepet, siparişler, bütçe, süzgeç |
| Esnaf | `esnaf@pazarist.com` | Hasan Usta Bakırcılık dükkânının paneli |
| Yönetici | Öğrencide | Yönetim paneli |

> Canlı sitenin parolaları güvenlik için burada yazmaz, Esra İlban'dan istenir. Projeyi kendi bilgisayarında çalıştıranlar için yerel hesaplar [`KURULUM.md`](./KURULUM.md) dosyasındadır.

**Telefona kurmak için (Android):** Siteyi Chrome'da aç, **⋮ → Ana ekrana ekle → Yükle**. **iPhone:** Safari'de **Paylaş → Ana Ekrana Ekle**.

## 3. 10 dakikada incele

Müşteri ve esnafı aynı anda görmek için birini normal, diğerini gizli pencerede aç.

| Adım | Kim? | Ne yapılır? | Ne görülür? |
| :---: | :--- | :--- | :--- |
| 1 | Herkes | **Sokak** sayfasında saati kaydır | Dükkânlar saatine göre açılıp kapanır |
| 2 | Müşteri | *Bakır tepsi 40 cm* ürününde **Fiyat geçmişi**'ne bas | İndirimin gerçek olup olmadığı |
| 3 | Müşteri | **Önce süzgeçten geçir**, soruları yanıtla, **Sonucu göster** | 100 üzerinden puan ve nedenleri |
| 4 | Müşteri | Ürünü sepete ekle, `KOMSU10` kuponunu yaz, **Siparişi ver** | İndirim ve sipariş kaydı |
| 5 | Esnaf | **Siparişler** sekmesinde **Siparişi onayla** | Müşteride durum değişir |
| 6 | Esnaf | **Satışlar** sekmesini aç | Satış grafiği, CSV indirme, yazdırma |
| 7 | Yönetici | **Başvurular**'da Selin Seramik için **Onayla** | Yeni dükkân yayına girer |

## 4. Müşteri olarak kullan

### Dükkân ve ürün bul
**Keşfet** sayfasında ürün adı yaz ya da il, ilçe, mahalle, kategori ve fiyata göre süz. **Sokak** sayfasında aynı mahallenin dükkânlarını yan yana gör.

### Akıllı Süzgeç
Ürünü seç, birkaç soruyu yanıtla, **Sonucu göster**'e bas.

![Akıllı Süzgeç sonucu: 100 üzerinden 48 puan ve nedenleri](./gorseller/suzgec.jpg)

- **75 ve üstü:** İçin rahat, alabilirsin.
- **45 ile 74 arası:** 72 saat beklet.
- **45'in altı:** Vazgeçmeyi düşün.

Beklettiğin ürün için sonra **Alacağım** ya da **Vazgeçtim** dersin. Vazgeçersen tutarı kumbaranda görünür. Bu gerçek para değildir, harcamadığın tutarı gösterir.

### Sipariş ver
1. **Sepete ekle**'ye bas, sağ üstten **Sepetim**'i aç.
2. Kuponun varsa yaz, **Uygula**'ya bas.
3. **Dükkândan kendim alacağım** ya da **Adresime getirilsin** seç.
4. **Teslimde nakit** ya da **Teslimde kart** seç, **Siparişi ver**'e bas.
5. Durumunu **Siparişlerim** sayfasından izle.

Sitede kart bilgisi istenmez, ödeme esnafa yapılır.

### Diğer sayfalar

| Sayfa | Ne işe yarar? |
| :--- | :--- |
| **Var mı?** | Aradığını yazıp **Mahalleye sor** dersin. Esnaf fiyat verir, beğendiğine **Bunu seçtim** dersin. |
| **Tamir** | Yakındaki ustayı bulur, **Randevu iste** dersin. |
| **Askıda** | Komşun için ürün bırakırsın ya da **Bana lazım** deyip kodla alırsın. |
| **Bütçem** | Aylık sınır koyarsın, yaklaşınca site uyarır. |
| **Profil** | Bilgilerini değiştirir, verilerini indirir ya da hesabını silersin. |

## 5. Esnaf olarak kullan

### Dükkân aç
**Dükkân aç** sayfasından esnaf olarak kayıt ol ve dükkân bilgilerini gir. Başvuru yöneticiye gider, onaylanınca dükkân yayına girer.

### Panel

![Esnaf paneli](./gorseller/esnaf-paneli.jpg)

| Sekme | Ne yapılır? |
| :--- | :--- |
| **Ürünlerim** | Ürün ekle, fiyatını ve stoğunu değiştir |
| **Siparişler** | Siparişi onayla, hazırla, teslim et |
| **Sorular** | Müşterinin sorusunu yanıtla, istersen herkese açık yayınla |
| **Satışlar** | Son 14 günün grafiği, en çok satanlar, CSV indirme, yazdırma |
| **Kampanyalar** | Kupon ve indirimli paket hazırla |
| **Tamir** | Yaptığın işleri yaz, randevuları yönet |
| **Hikâyem** | Ustalığını anlat |

Panelin üstünde **Dükkânımı düzenle**, **Müşteri gibi gör**, **QR afişim** ve **Geçici olarak kapat** düğmeleri vardır.

## 6. Yönetici olarak kullan

![Yönetici paneli](./gorseller/yonetim.jpg)

| Sekme | Ne yapılır? |
| :--- | :--- |
| **Başvurular** | Yeni dükkânı onayla ya da reddet |
| **Kullanıcılar** | Hesap ara, gerekirse kapat |
| **Kategoriler** | Kategori ekle, düzenle, gizle |
| **Mesajlar** | İletişim formundan gelenleri oku |
| **Şikâyetler** | Bildirilen içerikleri sonuçlandır |
| **Seçkiler** | Ana sayfada görünen ürün listelerini hazırla |
| **İşlem kaydı** | Kimin ne zaman ne yaptığını gör |

## 7. Değerlendirme için nereye bakılır?

| Aranan | Dosya |
| :--- | :--- |
| Problem, çözüm, hedef kitle, kazanımlar | [`PROJE_MAKALESI.md`](../PROJE_MAKALESI.md) |
| 20 fazlık yol haritası | [`TODO.md`](../TODO.md), [`docs/roadmap/`](./roadmap/README.md) |
| Formdaki A–F maddelerinin karşılığı | [`ONAY_CIZELGESI.md`](./ONAY_CIZELGESI.md) |
| Güvenlik bulguları ve önlemleri | [`GUVENLIK_RAPORU.md`](./GUVENLIK_RAPORU.md) |
| Testler | [`backend/tests`](../backend/tests) |
| Bilgisayarda çalıştırma | [`KURULUM.md`](./KURULUM.md) |

## 8. Sık sorulanlar

**Site neden geç açıldı?** Ücretsiz sunucu kullanılmadığında uyur. Yaklaşık 1 dakika bekle.

**Dünkü siparişim neden yok?** Ücretsiz sunucuda kalıcı disk yoktur. Site uyuyunca yeni kayıtlar silinir, örnek veriler geri gelir.

**"E-posta adresi veya parola hatalı" diyor.** Adres çubuğunda `pazarist.onrender.com` yazdığına bak. Canlı site ile bilgisayardaki sürümün hesapları ayrıdır.

**Çok yanlış denedim, giriş kapandı.** 5 yanlış denemeden sonra giriş 5 dakika kapanır.

**Parolamı unuttum e-postası gelmiyor.** Canlı sitede e-posta gönderimi kapalıdır.

**Dükkânlar gerçek mi?** Hayır. Dükkânlar, ürünler ve kişiler örnektir. Lütfen gerçek adres ve telefon yazma.
