# Faz 13 — Kişisel Bütçe Limiti, Aylık Harcama Özeti ve Dürtüsel Alışveriş Tasarruf Raporu

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-12.md`](./faz-12.md) | **Sonraki:** [`faz-14.md`](./faz-14.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 14'e geçilir.

**Faz Hedefi:** Bilinçli tüketicilerin aylık yerel alışveriş bütçe limiti belirlemesini, sepet/sipariş anında bütçe aşım uyarısı almasını ve 72 Saat Bekleme Listesi'nden vazgeçilen ürünlerle elde ettiği toplam tasarrufu kişisel finans özeti hâlinde izlemesini sağlamak.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`user_budgets`, `orders`, `waitlist_items` indeksli agregasyon sorguları)
- **Front-End:** `HTML5`, `CSS3`, `JavaScript ES2023+` (SVG/CSS ilerleme çubukları, bütçe uyarısı, aylık tasarruf paneli)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Kişisel Aylık Bütçe Yönetimi API'leri (`/api/v1/budget`)

- [x] `user_budgets(user_id, year_month, monthly_limit, warning_threshold_pct)` tablosunu `UNIQUE(user_id, year_month)` indeksiyle tanımla ve migration'ını uygula.
- [x] `PUT /api/v1/budget/me` (`musteri`, `Pydantic 2.10.3` ile `monthly_limit > 0`, `warning_threshold_pct: 50..100`) ile aylık alışveriş bütçesi belirleme/güncelleme uç noktasını yaz.
- [x] `GET /api/v1/budget/me/status?month=YYYY-MM` uç noktasını oluştur: bu ayki toplam harcama, kalan bütçe, kullanım yüzdesi ve kategori bazlı harcama dağılımını (`SELECT *` olmadan SQL agregasyonlarıyla) döndür.

## 2. Sepet ve Akıllı Ürün Süzgeci Bütçe Entegrasyonu

- [x] Sepet özeti (`GET /api/v1/cart`) ve Akıllı Ürün Süzgeci (`POST /api/v1/smart-filter/evaluate`) servislerini kullanıcının aktif aylık bütçesiyle entegre et:
  - Sepet tutarı kalan bütçeyi aşıyorsa net ve destekleyici bir `budget_warning` nesnesi döndür (*"Bu sipariş aylık bütçenizi X TL aşıyor; dilerseniz 72 Saat Bekleme Listesi'ne alabilirsiniz."*).
  - Akıllı Ürün Süzgeci'nde `budget_fit` değerlendirmesine kullanıcının gerçek kalan bütçe oranını yardımcı gösterge olarak sun.

## 3. Bilinçli Tüketim ve Tasarruf Raporu Paneli

- [x] `GET /api/v1/budget/me/savings-report?months=6` uç noktasını yaz: son 6 ayın aylık harcama vs. 72 Saat Bekleme Listesi'nde vazgeçilerek **önlenen dürtüsel harcama (tasarruf)** karşılaştırmasını döndür.
- [x] `frontend/pages/butcem.html` sayfasını oluştur: aylık bütçe hedefi düzenleme formu, renk kodlu bütçe ilerleme çubuğu (`success` / `warning` / `danger`), kategori harcama dağılımı ve aylık tasarruf özet kartları (harici ağır grafik kütüphanesi gerektirmeden temiz SVG/CSS görselleştirme).

## 4. 4 Temel İlke Doğrulaması ve Faz 13 Kapanışı

- [x] **(i) Güvenlik:** Bütçe ve harcama raporları kesinlikle yalnızca oturum açmış kullanıcıya özel (`user_id == current_user.id`); negatif limit veya hatalı ay formatı `Pydantic 2.10.3` ile engelleniyor; tüm sorgular parametreli `SQLAlchemy 2.0.36`.
- [x] **(ii) Performans ve Hız:** `user_budgets(user_id, year_month)` ve `orders(user_id, created_at, status)` indeksleri üzerinden hızlı agregasyon yapılıyor; `SELECT *` yok.
- [x] **(iii) Kullanıcı Deneyimi (UX):** Bütçe aşım uyarıları suçlayıcı değil yönlendirici Türkçe ile sunuluyor; ilk kez giren kullanıcı için bütçe belirlemeye yönlendiren `empty state`, yükleniyor `skeleton` ve `toast` bildirimleri aktif.
- [x] **(iv) Front-End Tasarım Kalitesi:** Bütçe ve tasarruf paneli mobil/tablet/masaüstü uyumlu (`responsive`), erişilebilir kontrastlı (`>= 4.5:1`) ve ekran okuyucular için `aria-valuenow`/`aria-valuemax` nitelikli.
- [x] `pytest 8.3.4` + `httpx 0.28.1` ile bütçe belirleme, aşım eşiği tespiti, sepet uyarı entegrasyonu ve 6 aylık tasarruf hesaplama testlerini yazıp geçir.
- [x] Tamamlanan maddeleri `[x]` işaretle ve `feat(budget): add personal monthly budget guardrails and impulse-savings report` mesajıyla GitHub'a commit/push yap.
