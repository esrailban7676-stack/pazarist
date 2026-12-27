# Pazarist güvenlik taraması raporu

Tarih: 27 Aralık 2026. Tarama, projenin kendi bilgisayarda çalışan kopyasında yapıldı. Yayındaki sitenin denetimi en alttadır.

## Nasıl tarandı?

| Yöntem | Ne yapıldı? |
| :--- | :--- |
| Kod okuma | Giriş, yetki, dosya yükleme, ayar ve yayın dosyaları tek tek okundu. |
| Yetki denemesi | 152 API ucuna girişsiz, müşteri ve esnaf olarak istek atıldı. |
| Başkasının kaydı (IDOR) | 21 denemede ikinci bir hesapla başkasının ürünü, siparişi, sorusu değiştirilmeye çalışıldı. |
| Saldırı denemesi | SQL enjeksiyonu, klasör dışına çıkma, imzasız anahtar, yönetici olarak kayıt, rol yükseltme, kaba kuvvet. |
| Kütüphane kontrolü | Sabit sürümler herkese açık açık (CVE) kayıtlarıyla karşılaştırıldı. |

Nmap, OWASP ZAP, Lynis ve pip-audit henüz çalıştırılmadı: ilk üçü yayındaki sunucu, sonuncusu internet ister.

## Bulgular, kritikten düşüğe

| No | Seviye | Bulgu | Ne olabilirdi? | Durum |
| :-- | :--- | :--- | :--- | :--- |
| 1 | **Kritik** | `.env.production.example` içindeki örnek `JWT_SECRET_KEY` canlıda kabul ediliyordu. | Dosya değiştirilmeden kopyalanırsa, GitHub'daki anahtarı gören herkes kendine yönetici girişi üretebilirdi. | Kapatıldı: örnek anahtar ve örnek veritabanı parolasıyla uygulama açılmıyor. |
| 2 | **Yüksek** | Hız sınırı, isteyenin yazabildiği `X-Forwarded-For` başlığına güveniyordu. | Her istekte adres değiştirilerek sınırsız parola denenebilirdi. Denendi, 40 istek sınıra takılmadı. | Kapatıldı: başlık yalnızca güvenilen vekil arkasında okunuyor. |
| 3 | **Yüksek** | Starlette 0.41.3: `Range` başlığıyla işlemci kilitleme (CVE-2025-62727). | `/uploads` adresine gelen tek bir istek sunucuyu meşgul edebilirdi. | Kodda kapatıldı; sunucuda yeni sürüm kurulacak. |
| 4 | **Yüksek** | python-multipart 0.0.20: aşırı sayıda bölüm başlığıyla yorma (CVE-2026-42561). | Dosya yükleme uçları yavaşlatılabilirdi. | Kodda azaltıldı (gövde sınırı); sunucuda yeni sürüm kurulacak. |
| 5 | Orta | İçerik güvenlik kuralı (CSP) yalnızca API yanıtlarında vardı, sayfalarda yoktu. Nginx bazı dosyalarda öbür başlıkları da düşürüyordu. | Bir XSS açığı çıkarsa ikinci engel olmazdı. | Kapatıldı: `deploy/guvenlik-basliklari.conf`. |
| 6 | Orta | Yenileme anahtarı HttpOnly çerezin yanında yanıt gövdesinde de dönüyordu. | Çerezin gizli olmasının yararı kalmıyordu. | Kapatıldı: gövdede boş. |
| 7 | Orta | İstek gövdesinin boyu sınırsızdı. | Dev isteklerle bellek ve disk doldurulabilirdi. | Kapatıldı: metin 256 KB, görsel 6 MB. |
| 8 | Orta | Hız sınırı sayaçları bellekten hiç silinmiyordu. | Uzun sürede bellek dolardı. | Kapatıldı: süresi geçen sayaç atılıyor. |
| 9 | Orta | Pillow 11.0.0: PSD gibi biçimlerde bellek taşması (CVE-2026-25990). | Özel hazırlanmış bir görselle uygulama çökertilebilirdi. Baytlar önceden denetlendiği için zordu. | Kapatıldı: yalnızca JPEG, PNG ve WebP çözücüsü açılıyor; sunucuda yeni sürüm kurulacak. |
| 10 | Orta | Canlıda yönetici hesabı açmanın tarif edilmiş bir yolu yoktu. | Veritabanına elle, zayıf parolayla eklenebilirdi. | Kapatıldı: `python -m app.db.create_admin`. |
| 11 | Düşük | API haritası (`/docs`, `/openapi.json`) canlıda açıktı, sağlık ucu ortam adını söylüyordu. | Saldırgana kolaylık. | Kapatıldı. |
| 12 | Düşük | Parola değiştirme ve sıfırlama uçlarında adres başına sınır yoktu. | Açık kalmış oturumdan parola tahmini. | Kapatıldı. |
| 13 | Düşük | PyJWT 2.10.1 bilinmeyen `crit` başlığını reddetmiyor (CVE-2026-32597), cryptography 44.0.0 eski (CVE-2026-26007). | Etkisi düşük: proje HS256 kullanıyor, `crit` ve SECT eğrisi kullanmıyor. | Sunucuda yeni sürüm kurulacak. |
| 14 | Düşük | Yerel denemede üretilen yönetici parolası 6 rakamdı. | Yalnızca aynı bilgisayardan erişilir. | Yeni kurulumda daha uzun. |
| 15 | **Yüksek** | Yönetici hesabı yalnızca parolayla korunuyordu. | Parola ele geçerse bütün site yönetilebilirdi. | Kapatıldı: isteğe bağlı iki aşamalı giriş (telefon kodu, RFC 6238). Kod bir kez geçer, anahtarı veritabanında durmaz. |
| 16 | Orta | Bir hesaba çok sayıda farklı adresten parola denenebiliyordu. | Sınır adres başınaydı, dağıtık deneme yakalanmıyordu. | Kapatıldı: hesap başına 15 dakikada 20 deneme. Tek adres bu sınıra ulaşamaz, yani başkasını kilitleyemez. |
| 17 | Orta | Kopyalanmış yenileme anahtarı reddediliyordu ama öbür oturumlar açık kalıyordu. | Anahtarı çalan kişi oturumunu sürdürebilirdi. | Kapatıldı: eski anahtar yeniden kullanılırsa hesabın bütün oturumları kapanır. |
| 18 | Orta | `qwerty123` gibi çok bilinen parolalar kabul ediliyordu. | İlk denemelerde tahmin edilirdi. | Kapatıldı: çok bilinenler reddediliyor. |
| 19 | Düşük | Hatalı giriş sayaçları bellekten silinmiyordu (8 numaranın ikinci yeri). | Uzun sürede bellek dolardı. | Kapatıldı. |
| 20 | Düşük | API yanıtlarında önbellek yasağı yoktu. | Ortak bilgisayarda sipariş bilgisi önbellekte kalabilirdi. | Kapatıldı: `Cache-Control: no-store`. |
| 21 | Düşük | Sunucu kurulumunda SSH parolayla açık kalabiliyordu, yedek yoktu. | Sunucuya parola denemesi, veri kaybı. | Betiğe eklendi: anahtar varsa parola kapanır, her gece yedek alınır, servis daha dar yetkiyle çalışır. Sunucuda denenecek. |

## Denenip sağlam çıkanlar

- Yönetici uçlarının hepsi girişsiz, müşteri ve esnaf isteklerini reddetti.
- 21 "başkasının kaydı" denemesinin hepsi 403 ile döndü.
- SQL enjeksiyonu sonuç vermedi: sorgular parametreli.
- İmzasız (`alg: none`) anahtar, dışarıdan yönetici kaydı ve rol yükseltme reddedildi.
- Son ürün için aynı anda 8 sipariş: biri geçti, stok 0'da kaldı. Askıdaki son ürün için 4 istek: biri geçti.
- Eksi, sıfır, kesirli ve çok büyük adet ile istekte fiyat gönderme reddedildi. Kupon ikinci kez kullanılamadı.
- "Siparişi ver"e aynı anda 6 kez basılınca tek sipariş oluştu.
- İsteğe yazılan HTML etiketi temizlendi, kapatılan hesabın açık oturumu hemen kesildi.
- Klasör dışına çıkma denemeleri 404 döndü, `.env` depoda yok.
- Aynı hesaba 5 yanlış paroladan sonra giriş 5 dakika kapanıyor.
- Parolalar Argon2id ile saklanıyor, ekranda `innerHTML` kullanılmıyor, yabancı siteye CORS izni yok.

## Bilerek açık bırakılanlar

- Kayıt sayfası "bu e-posta kayıtlı" der. Kullanım kolaylığı için; hız sınırı toplu denemeyi yavaşlatır.
- E-posta adresi doğrulanmaz. İki aşamalı giriş yalnızca yönetici içindir ve kurulumda açılması gerekir.
- Hız sınırı bellekte tutulur; bu yüzden sunucuda tek işçi (`--workers 1`) çalışır.

## Yayındaki sitenin denetimi

https://pazarist.onrender.com, 27 Aralık 2026 akşamı, tarayıcıdan denetlendi.

| Denetim | Sonuç |
| :--- | :--- |
| HTTPS, `http://` ile girince yönlendirme | Çalışıyor |
| CSP, HSTS, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy, COOP, CORP | Hepsi geliyor |
| `/.env`, `/.git/config`, `/render.yaml`, veritabanı dosyası, `/docs`, `/openapi.json` | 404 |
| Yönetici ucu ve profil ucu, girişsiz | 401 |
| Örnek hesaba GitHub'da yazan yerel parolayla giriş | Reddedildi |

Yayındaki kütüphaneler `requirements.txt` sürümleridir; 3, 4, 9 ve 13 numaralı bulgular orada kod önlemiyle karşılanır,
yeni sürümlere geçiş yapılacak işler arasındadır. Nmap, ZAP ve Lynis çalıştırılmadı.

Kapatılan maddelerin testleri `backend/tests/test_guvenlik.py` dosyasındadır.
