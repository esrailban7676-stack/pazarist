# Pazarist'i Render'da ücretsiz yayınlama

Render tek serviste hem siteyi hem API'yi çalıştırır. HTTPS sertifikası ve `....onrender.com` adresi kendiliğinden gelir.
Ayarlar depodaki [`render.yaml`](../render.yaml) dosyasındadır.

## Kurulum

1. Son kayıtları GitHub'a gönder: `git push origin main`
2. https://dashboard.render.com/register adresinde **GitHub** ile giriş yap.
3. **New → Blueprint** seç, `pazarist` deposunu bağla.
4. İstenen üç bilgiyi yaz:

| Ayar | Ne yazılır? |
| :--- | :--- |
| `ADMIN_EMAIL` | Yönetici girişinde kullanacağın e-posta |
| `ADMIN_PASSWORD` | En az 12 karakter, içinde harf ve rakam |
| `DEMO_PASSWORD` | Örnek müşteri ve esnaf hesaplarının parolası. En az 8 karakter, yönetici parolasından farklı |

5. **Apply** düğmesine bas. Kurulum birkaç dakika sürer, "Live" yazınca adres açılır.

Parolalar GitHub'a yazılmaz, yalnızca Render'da durur. Örnek hesaplar: `musteri@pazarist.com`, `esnaf@pazarist.com`.

## Ücretsiz planın sınırları

- 15 dakika kimse girmezse servis uyur. İlk açılış yaklaşık 1 dakika sürer; sunumdan önce siteyi bir kez aç.
- Kalıcı disk yoktur. Servis uyuyunca ya da yeniden kurulunca yeni kayıtlar silinir, örnek veriler geri gelir.
- Bu yüzden veritabanı burada SQLite'tır. Kalıcı MySQL/MariaDB kurulumu [`CANLI_YAYIN_REHBERI.md`](./CANLI_YAYIN_REHBERI.md) dosyasındadır.
- Yönetici için telefon kodu burada kalıcı olmaz, uzun bir parola kullan.
- E-posta gönderimi kapalıdır, "Parolamı unuttum" kodu gelmez.
