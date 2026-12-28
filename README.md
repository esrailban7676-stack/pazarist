<div align="center">

<a href="https://pazarist.onrender.com"><img src="./docs/gorseller/kapak.jpg" alt="Pazarist: Mahallenin tatlı dükkânları burada" width="100%"></a>

# Pazarist

**Mahalle esnafına dijital vitrin, alışverişe akıllı süzgeç.**

[![Canlı site](https://img.shields.io/badge/Canl%C4%B1_site-pazarist.onrender.com-4B24C9?style=for-the-badge)](https://pazarist.onrender.com)
[![Testler](https://img.shields.io/badge/test-158_ge%C3%A7ti-1F9D6B?style=for-the-badge)](./backend/tests)
[![Fazlar](https://img.shields.io/badge/faz-20_%2F_20-FFD23F?style=for-the-badge)](./TODO.md)

**[Kullanım kılavuzu](./docs/KULLANIM_KILAVUZU.md)** · [Makale](./PROJE_MAKALESI.md) · [Kurulum](./docs/KURULUM.md) · [Sunum senaryosu](./docs/DEMO_SENARYOSU.md) · [Güvenlik raporu](./docs/GUVENLIK_RAPORU.md) · [Onay çizelgesi](./docs/ONAY_CIZELGESI.md) · [Yol haritası](./docs/roadmap/README.md)

</div>

| | |
| :--- | :--- |
| **Hazırlayan** | Esra İlban |
| **Okul** | Bartın Üniversitesi |
| **Danışman** | Öğr. Gör. Celal Demir |
| **Canlı adres** | https://pazarist.onrender.com |
| **İlk kez mi bakıyorsun?** | [Kullanım kılavuzu](./docs/KULLANIM_KILAVUZU.md): giriş, 10 dakikalık inceleme ve ekranlar |

> Site ücretsiz sunucuda çalışır. Bir süre kimse girmediyse ilk açılış yaklaşık 1 dakika sürer.

---

## Neden Pazarist?

Köşedeki bakırcının raflarında ne olduğunu mahalleli bile bilmiyor. Büyük alışveriş sitelerinde ise düşünmeden satın almak çok kolay. Pazarist bu iki soruna birlikte çözüm arar:

- **Esnafa** kendi tabelası, rafı ve hikâyesi olan bir dükkân verir.
- **Müşteriye** "Buna gerçekten ihtiyacım var mı?" diye sorduran sakin bir alışveriş sunar.

<img src="./docs/gorseller/telefon.jpg" alt="Telefonda ana sayfa, ürün, mahalle sokağı, akıllı süzgeç ve Askıda Mahalle ekranları" width="100%">

## Pazarist'i farklı yapan altı şey

| Özellik | Ne yapar? |
| :--- | :--- |
| **Akıllı Süzgeç** | Almadan önce beş soru sorar, 0 ile 100 arasında puan verir ve nedenini açıklar. |
| **72 saat beklet** | Kararsız kaldığın ürünü bekletir. Vazgeçersen tutarı tasarruf kumbarana yazılır. |
| **Mahalle sokağı** | Dükkânları sokakta yan yana gösterir. Saati kaydırınca kimin açık olduğunu görürsün. |
| **Mahallede var mı?** | Aradığını yazarsın, elinde olan esnaf sana fiyat verir. |
| **Önce ustaya sor** | Yenisini almadan önce yakındaki tamirciden randevu alırsın. |
| **Askıda Mahalle** | Bir ürünü askıya bırakırsın, ihtiyacı olan komşun kodla teslim alır. |

<details>
<summary><b>Akıllı Süzgeç puanı nasıl hesaplanır?</b></summary>

<br>

| Soru | En çok puan |
| :--- | :---: |
| Ne kadar ihtiyacın var? | 35 |
| Bütçene uygun mu? | 25 |
| Ne sıklıkla kullanırsın? | 20 |
| Bunu önceden planlamış mıydın? | 12 |
| Evde benzeri yok mu? | 8 |

**75 ve üstü:** alabilirsin. **45–74:** 72 saat beklet. **45'in altı:** vazgeçmeyi düşün. Kurallar sabittir, aynı cevaplar hep aynı puanı verir.

</details>

## Kim ne yapabilir?

| Müşteri | Esnaf | Yönetici |
| :--- | :--- | :--- |
| Mahalleye, fiyata ve kategoriye göre arar | Dükkânını açar, vitrinini düzenler | Dükkân başvurularını inceler, onaylar |
| Sipariş verir, dükkândan alır ya da teslimat ister | Ürün, stok ve fiyat yönetir | Kullanıcıları ve kategorileri yönetir |
| Fiyat geçmişine bakar, indirimin gerçek olup olmadığını görür | Kupon ve fırsat paketi hazırlar | Şikâyetleri sonuçlandırır |
| Aylık bütçe koyar, tasarrufunu izler | Satışını izler, siparişleri CSV olarak indirir | Mahalle seçkileri hazırlar |
| Esnafa soru sorar, aldığını değerlendirir | QR afişini basıp vitrinine asar | İşlem kayıtlarını görür |

## Ekranlar

| Keşfet | Mahalle sokağı |
| :---: | :---: |
| ![Ürün keşfi](./docs/gorseller/kesfet.jpg) | ![Dükkânların sıralandığı sokak](./docs/gorseller/sokak.jpg) |
| **Esnaf paneli** | **Yönetim** |
| ![Esnaf paneli](./docs/gorseller/esnaf-paneli.jpg) | ![Yönetici paneli](./docs/gorseller/yonetim.jpg) |

## Çalıştır

**Hemen dene:** https://pazarist.onrender.com adresini aç. Android'de Chrome menüsünden **Ana ekrana ekle** dersen telefonuna uygulama gibi kurulur.

**Bilgisayarında aç (Windows):** Python 3.11, 3.12 ya da 3.13 kuruluyken `PAZARIST-BASLAT.bat` dosyasına çift tıkla. Paketler, veritabanı ve örnek dükkânlar kendiliğinden hazırlanır.

**Testleri çalıştır:** `TESTLERI-CALISTIR.bat` dosyasına çift tıkla.

MySQL/MariaDB ile kurulum [`KURULUM.md`](./docs/KURULUM.md), kendi sunucuna yayınlama [`CANLI_YAYIN_REHBERI.md`](./docs/CANLI_YAYIN_REHBERI.md), ücretsiz yayın [`UCRETSIZ_YAYIN.md`](./docs/UCRETSIZ_YAYIN.md) dosyasındadır.

## Nasıl çalışıyor?

```mermaid
flowchart LR
    K["Telefon ya da bilgisayar<br/>HTML, CSS, JavaScript (PWA)"] -->|HTTPS| G["Güvenlik katmanı<br/>başlıklar, hız sınırı, boyut sınırı"]
    G --> R["API<br/>FastAPI, 152 uç"]
    R --> Y["Yetki<br/>müşteri, esnaf, yönetici"]
    Y --> S["İş kuralları<br/>sipariş, süzgeç, teklif, tamir, askı"]
    S --> V[("Veritabanı<br/>45 tablo")]
    S --> O["Önbellek ve<br/>temizlenmiş görseller"]
```

| Katman | Teknoloji ve sürüm |
| :--- | :--- |
| Sunucu | Python 3.11+, FastAPI 0.115.6, Pydantic 2.10.3 |
| Veri | SQLAlchemy 2.0.36, Alembic 1.14.0, MySQL 8.0 / MariaDB 10.4.32 (yerel deneme ve ücretsiz yayında SQLite) |
| Ön yüz | HTML5, CSS3, JavaScript ES2023+, hazır arayüz kütüphanesi yok |
| Oturum | Argon2id parola özeti, JWT, HttpOnly çerez, yöneticiye isteğe bağlı telefon kodu |
| Test | pytest 8.3.4, httpx 0.28.1 |

```text
pazarist/
├── backend/      API, iş kuralları, veritabanı geçişleri, testler
├── frontend/     Sayfalar, bileşenler, tasarım renkleri
├── deploy/       Nginx, Caddy ve servis ayarları
├── docs/         Kurulum, güvenlik, sunum ve 20 fazın yol haritası
├── scripts/      Sunucu kurulumu, yedek ve güvenlik taraması
└── render.yaml   Ücretsiz yayın ayarı
```

## Dört temel ilke

1. **Güvenlik:** Gizli bilgiler `.env` dosyasında kalır. Her istekte rol ve kayıt sahibi denetlenir. Bulunan 21 madde ve alınan önlemler [güvenlik raporunda](./docs/GUVENLIK_RAPORU.md) yazar.
2. **Performans ve hız:** İndeksli sorgular, sayfalama, önbellek ve arama kutusunda 300 ms bekleme kullanılır.
3. **Kullanıcı deneyimi:** Kısa Türkçe metinler, yükleniyor ve boş durum ekranları, geri alınamayan işlerde ikinci onay vardır.
4. **Tasarım kalitesi:** Her dükkânın kendi rengi ve maskotu var. 360 piksel telefondan masaüstüne uyum ve okunur kontrast hedeflenir.

## 20 fazda geliştirildi

Her fazın kendi dosyası vardır ve fazlar yapay zekâ asistanıyla ayrı sohbetlerde yürütülmüştür. Tam liste [`TODO.md`](./TODO.md) dosyasındadır.

| Fazlar | Kapsam |
| :--- | :--- |
| [1](./docs/roadmap/faz-1.md) – [10](./docs/roadmap/faz-10.md) | Veritabanı, giriş ve roller, dükkân, ürün, arama, süzgeç, sipariş, soru ve yorum, ön yüz, uçtan uca testler |
| [11](./docs/roadmap/faz-11.md) – [16](./docs/roadmap/faz-16.md) | QR afiş, kupon ve fiyat geçmişi, bütçe, satış raporları, KVKK ve denetim kaydı, telefona kurulum |
| [17](./docs/roadmap/faz-17.md) – [20](./docs/roadmap/faz-20.md) | Mahallede var mı?, tamir rehberi, Askıda Mahalle, ustaların hikâyeleri |

## Bilinen sınırlar

- Ücretsiz sunucuda kalıcı disk yok: servis uyuyunca yeni kayıtlar silinir, örnek dükkânlar geri gelir.
- Canlı sitede e-posta gönderimi kapalı, bu yüzden parola yenileme kodu gitmez.
- Online ödeme alınmaz. Ödeme teslimde nakit ya da kartla yapılır.
- MySQL/MariaDB kurulumu hazırdır ama canlı sunucuda henüz denenmemiştir.

---

<div align="center">

**Bu bir okul projesidir.** Dükkânlar, ürünler ve kişiler örnektir.

</div>
