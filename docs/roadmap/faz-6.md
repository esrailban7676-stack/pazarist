# Faz 6 — Akıllı Ürün Süzgeci ve Dürtüsel Harcama Önleyici Karar Destek Motoru

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-5.md`](./faz-5.md) | **Sonraki:** [`faz-7.md`](./faz-7.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 7'ye geçilir.

**Faz Hedefi:** Tüketicilerin plansız ve dürtüsel alışveriş yapmasını önlemek için çok kriterli **Bilinçli Satın Alma Skorlama Motoru (0–100)** ile otomatik **72 Saat Bekleme Listesi** ve bilinçli tüketim özet istatistiklerini (`FastAPI 0.115.6` + `SQLAlchemy 2.0.36`) geliştirmek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & Karar Motoru:** `Python 3.11+`, `FastAPI 0.115.6`, `Pydantic 2.10.3`, `SQLAlchemy 2.0.36`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`smart_filter_scores`, `waitlist_items` indeksli tabloları)
- **Front-End Uyumluluk:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Skor çubuğu, gerekçe kartı ve 72 saat geri sayım verisi)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Akıllı Ürün Süzgeci — Ağırlıklı Karar Destek ve Skorlama Motoru

- [ ] `Pydantic 2.10.3` (`extra="forbid"`) ile `SmartFilterEvaluateRequest` şemasını tanımla: `product_id`, `need_level` (1–5), `budget_fit` (1–5), `usage_frequency` (1–5), `already_own_similar` (bool), `planned_purchase` (bool), `user_note` (opsiyonel, maks. 300 karakter).
- [ ] `backend/app/services/smart_filter_service.py` içinde deterministik ve açıklanabilir **Bilinçli Satın Alma Skoru (0–100)** algoritmasını yaz:
  - `75 – 100`: **"Bilinçli İhtiyaç — Güvenle Alınabilir"** (yeşil rozet)
  - `45 – 74`: **"Düşünmeye Değer — 72 Saat Bekleme Önerilir"** (kehribar rozet)
  - `0 – 44`: **"Yüksek Dürtüsel Harcama Riski — Bekleme Listesine Al"** (kırmızı/uyarı rozeti)
- [ ] Skorun neden bu aralıkta çıktığını madde madde açıklayan şeffaf Türkçe gerekçe listesi (`reasons[]`) ve tahmini tasarruf önerisi üret.
- [ ] `POST /api/v1/smart-filter/evaluate` (giriş yapmış `musteri`) uç noktasını yaz: değerlendirmeyi `smart_filter_scores` tablosuna kaydet ve skor `< 75` ise kullanıcıya tek tıkla 72 Saat Bekleme Listesi'ne ekleme aksiyonu öner.
- [ ] `GET /api/v1/smart-filter/history` uç noktasını zorunlu sayfalama (`page`, `limit`) ve sahiplik filtresiyle (`user_id == current_user.id`) oluştur.

## 2. 72 Saat Bekleme Listesi (Cooling-Off Mekanizması)

- [ ] `POST /api/v1/waitlist` uç noktasını yaz: ürünü `created_at` anından tam **72 saat** sonraya (`unlock_at = utcnow() + 72h`) kilitli olarak kullanıcının bekleme listesine ekle (aynı ürün için aktif mükerrer kaydı önle).
- [ ] `GET /api/v1/waitlist` uç noktasını oluştur: kullanıcının bekleme listesindeki ürünleri kalan süre (`remaining_seconds`), güncel ürün fiyatı/stok durumu ve durum etiketiyle (`beklemede | sure_doldu | vazgecildi | satin_alindi`) sayfalı olarak döndür.
- [ ] `PATCH /api/v1/waitlist/{item_id}/decision` uç noktasını yaz:
  - 72 saat dolmadan `"satin_alindi"` geçişinde dürtüsel alım uyarısı (veya açık `override_confirmed=True` onayı) iste.
  - `"vazgecildi"` seçildiğinde ürün tutarını kullanıcının **Önlenen Dürtüsel Harcama (Tasarruf)** istatistiğine yansıt.
- [ ] `DELETE /api/v1/waitlist/{item_id}` ile bekleme listesinden güvenli kaldırma işlemini sahiplik kontrolüyle ekle.

## 3. Bilinçli Tüketim Özeti (Kullanıcı Tasarruf Analitiği)

- [ ] `GET /api/v1/smart-filter/summary` uç noktasını geliştir: toplam süzgeçten geçirilen ürün sayısı, 72 saat bekleyip vazgeçilen ürün adedi, **korunan toplam bütçe (TL)** ve ortalama bilinçli alışveriş skoru metriklerini yalnızca gerekli kolonları/agregasyonları sorgulayarak döndür.

## 4. 4 Temel İlke Doğrulaması ve Faz 6 Kapanışı

- [ ] **(i) Güvenlik:** Değerlendirme ve bekleme listesi kayıtları yalnızca giriş yapmış kullanıcıya aittir (`user_id == current_user.id`, IDOR korumalı); tüm girişler `Pydantic 2.10.3` ile aralık (1–5) ve uzunluk doğrulamasından geçer; tüm sorgular parametreli `SQLAlchemy 2.0.36`.
- [ ] **(ii) Performans ve Hız:** `waitlist_items(user_id, status, unlock_at)` ve `smart_filter_scores(user_id, created_at)` indeksleri aktif; `SELECT *` yok; geçmiş ve liste uç noktalarında zorunlu sayfalama uygulanıyor.
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Skorlama sonuçları, 72 saat geri sayım mesajları ve vazgeçme/tasarruf geri bildirimleri yargılamayan, destekleyici ve sade Türkçe ile dönüyor.
- [ ] **(iv) Front-End Tasarım Kalitesi:** Skor aralıkları renk/kontrast token'larına (`success`, `warning`, `danger`) eşlenebilir temiz veri sözleşmesiyle sunuluyor; boş bekleme listesi için yönlendirici `empty state` verisi hazır.
- [ ] `pytest 8.3.4` + `httpx 0.28.1` ile skor sınır değerleri (0/44/45/74/75/100), 72 saat kilidi, erken satın alma uyarısı, vazgeçme sonrası tasarruf hesabı ve başka kullanıcının bekleme listesine erişim (`403`) testlerini yazıp geçir.
- [ ] Tamamlanan maddeleri `[x]` işaretle ve `feat(smart-filter): implement conscious buying scorer and 72-hour cooling-off waitlist` mesajıyla GitHub'a commit/push yap.
