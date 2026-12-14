# Faz 3 — Yerel Esnaf Profili, Mağaza Doğrulama ve Dijital Vitrin Yönetim API'leri

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-2.md`](./faz-2.md) | **Sonraki:** [`faz-4.md`](./faz-4.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 4'e geçilir.

**Faz Hedefi:** Her yerel esnafın kendine ait dijital mağazasını/vitrini (`/magaza/[slug]`) oluşturması, konum ve çalışma saatlerini yönetmesi, Admin onaylı mağaza doğrulama akışından geçmesi ve vitrin özet verilerini yüksek performansla sunması için tüm servis ve API uç noktalarını geliştirmek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `Pydantic 2.10.3`, `SQLAlchemy 2.0.36`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (indeksli `stores` ve `store_verifications` tabloları)
- **Front-End Uyumluluk:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Vitrin API veri sözleşmesi)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Esnaf Profili ve Mağaza Oluşturma/Yönetim API'leri

- [x] `Pydantic 2.10.3` (`extra="forbid"`) ile `StoreCreateRequest`, `StoreUpdateRequest`, `StorePublicResponse`, `StoreDetailResponse` ve `StoreVerificationActionRequest` şemalarını oluştur.
- [x] Türkçe karakter uyumlu, benzersiz URL `slug` üreticisini (`"Örnek Kırtasiye"` → `"ornek-kirtasiye"`) ve çakışma çözücüsünü geliştir.
- [x] `POST /api/v1/stores` (yalnızca `esnaf` rolü): esnafın mağaza adı, sloganı, açıklaması, telefon, il/ilçe/mahalle, açık adres, çalışma saatleri ve teslimat seçenekleriyle (`gel_al`, `yerel_teslimat`) mağazasını açmasını sağla.
- [x] `GET /api/v1/stores/me` ve `PATCH /api/v1/stores/me` uç noktalarıyla esnafın yalnızca kendi mağazasını görüntüleyip güncellemesini sağla (sunucu tarafı sahiplik kontrolü / IDOR engeli).
- [x] `PATCH /api/v1/stores/me/visibility` ile mağazanın dijital vitrinini yayına alma veya geçici olarak kapalı moda çekme akışını uygula.

## 2. Admin Mağaza Doğrulama Akışı ("Doğrulanmış Yerel Esnaf")

- [x] Mağaza doğrulama durumlarını (`beklemede`, `onaylandi`, `reddedildi`) ve red sebebini (`rejection_reason`) tutan alanları/tabloyu servis katmanına bağla.
- [x] `GET /api/v1/admin/stores/pending` (yalnızca `admin`, zorunlu sayfalama) ile onay bekleyen esnaf mağazalarını listele.
- [x] `PATCH /api/v1/admin/stores/{store_id}/verify` uç noktasını yaz: Admin mağazayı onayladığında `"Doğrulanmış Esnaf"` rozetini aktif et; reddettiğinde esnafa anlaşılır Türkçe açıklama kaydet.

## 3. Herkese Açık Dijital Vitrin ve Analitik Özet Uç Noktaları

- [x] `GET /api/v1/stores/{slug}` uç noktasını yaz: mağaza profili, doğrulama rozeti, çalışma saatleri, konum bilgisi, vitrin/arka raf ürün sayaçları ve ortalama puan özetini (`SELECT *` kullanmadan, açık kolon seçimiyle) döndür.
- [x] `GET /api/v1/stores` uç noktasını zorunlu sayfalama (`page`, `limit` varsayılan `20`, maks. `50`) ve temel doğrulama/aktiflik filtresiyle uygula.
- [x] Sık okunan mağaza vitrin yanıtları için TTL tabanlı önbellekleme (`caching`) katmanını (`backend/app/core/cache.py`) oluştur; mağaza güncellendiğinde ilgili cache anahtarını otomatik temizle (`cache invalidation`).
- [x] `GET /api/v1/stores/me/analytics` uç noktasının temel sürümünü oluştur: vitrin görüntülenme sayacı, toplam aktif ürün, arka raf ürün oranı ve doğrulama durumu özetini döndür.

## 4. 4 Temel İlke Doğrulaması ve Faz 3 Kapanışı

- [x] **(i) Güvenlik:** Mağaza yazma uç noktaları yalnızca `esnaf` rolüne ve sahiplik kontrolüne (`store.owner_id == current_user.id`) bağlı; doğrulama işlemleri yalnızca `admin` rolünde; tüm metin alanları `Pydantic 2.10.3` ile uzunluk/format doğrulamasından geçiyor ve XSS riskli etiketler temizleniyor.
- [x] **(ii) Performans ve Hız:** `stores.slug`, `stores.owner_id` ve `stores(city, district, neighborhood)` indeksleri aktif; `SELECT *` kullanılmıyor; listelerde sayfalama ve vitrin okumasında TTL `caching` çalışıyor.
- [x] **(iii) Kullanıcı Deneyimi (UX):** Aynı esnafın mükerrer mağaza açma girişimi, bulunamayan `slug` veya reddedilen doğrulama durumlarında sade, yönlendirici Türkçe mesajlar dönüyor.
- [x] **(iv) Front-End Tasarım Kalitesi:** Mağaza vitrin yanıtı, responsive mağaza başlığı (`store-header`), doğrulama rozeti ve konum bilgisi kartlarını doğrudan besleyecek temiz/tutarlı veri yapısında sunuluyor.
- [x] `pytest 8.3.4` + `httpx 0.28.1` ile mağaza oluşturma, `slug` benzersizliği, IDOR engelleme (`403`), Admin onay/red akışı ve cache invalidation testlerini yazıp geçir.
- [x] Tamamlanan maddeleri `[x]` işaretle ve `feat(stores): add local merchant profile, verification and digital storefront APIs` mesajıyla GitHub'a commit/push yap.
