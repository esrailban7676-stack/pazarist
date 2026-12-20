# Faz 17 — "Mahallede Var mı?" Ters Talep (İhtiyaç Panosu) ve Esnaf Teklif Eşleştirme Sistemi

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-16.md`](./faz-16.md) | **Sonraki:** [`faz-18.md`](./faz-18.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 18'e geçilir.

**Faz Hedefi:** Geleneksel arama modelini tersine çevirerek müşterilerin aradığı niş, acil veya arka rafta saklı ürünleri **"Mahallede Var mı?" İhtiyaç Panosu**nda paylaşmasını; aynı ilçe/mahalledeki doğrulanmış esnafların depolarındaki/arka raflarındaki uygun ürünlerle hızlı teklif sunarak eşleşmesini sağlamak.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`demand_requests`, `merchant_offers` bileşik konum/kategori indeksli tablolar)
- **Front-End:** `HTML5`, `CSS3`, `JavaScript ES2023+` (İhtiyaç oluşturma formu, esnaf canlı talep panosu, teklif karşılaştırma kartları)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. "Mahallede Var mı?" İhtiyaç Talebi API'leri

- [x] `demand_requests(id, user_id, title, description, category_id, city, district, neighborhood, max_budget, urgency, status, expires_at, created_at)` tablosunu `INDEX(city, district, category_id, status)` ile tanımla ve migration'ını uygula.
- [x] `Pydantic 2.10.3` (`extra="forbid"`) ile `DemandCreateRequest` (`title: 5..120`, `max_budget > 0`, `urgency: normal | bugun_lazim`) ve `DemandResponse` şemalarını yaz.
- [x] `POST /api/v1/demands` (`musteri`): ihtiyaç talebi açma, aynı konumdaki ilgili kategoride doğrulanmış esnaflara otomatik bildirim tetikleme (Faz 8 bildirim servisi) ve spam'e karşı kullanıcı başına aktif talep limiti (örn. maks. 5 aktif talep) koyma.
- [x] `GET /api/v1/demands/me` (`musteri`, sayfalı) ve `PATCH /api/v1/demands/{id}/close` uç noktalarını sahiplik doğrulamasıyla oluştur.

## 2. Esnaf Teklif Eşleştirme ve Tek Tıkla Sepet/Gel-Al Dönüşümü

- [x] `merchant_offers(id, demand_id, store_id, product_id_nullable, offered_price, pickup_ready_minutes, note, status, created_at)` tablosunu `UNIQUE(demand_id, store_id)` indeksiyle tanımla.
- [x] `GET /api/v1/stores/me/nearby-demands` (`esnaf`, zorunlu sayfalama): yalnızca esnafın bulunduğu il/ilçe/mahalledeki açık ihtiyaç taleplerini listele.
- [x] `POST /api/v1/demands/{demand_id}/offers` (`esnaf`, yalnızca doğrulanmış mağazalar): mevcut arka raf/vitrin ürününü bağlayarak veya özel stok notuyla teklif gönderme.
- [x] `GET /api/v1/demands/{demand_id}/offers` (yalnızca talep sahibi müşteri) ve `PATCH /api/v1/demands/{demand_id}/offers/{offer_id}/accept` ile seçilen teklifi onaylayıp müşteriyi doğrudan mağaza vitrinine veya Gel-Al siparişine yönlendirme.

## 3. Ön Yüz İhtiyaç Panosu ve Teklif Karşılaştırma Arayüzü

- [x] Müşteri için `mahallede-var-mi.html` sayfasını oluştur: 3 adımda ihtiyaç oluşturma, gelen esnaf tekliflerini fiyat + mahalle mesafesi + hazır olma süresine göre karşılaştırma, `skeleton` yükleme ve boş durum yönlendirmesi.
- [x] Esnaf paneline **"Mahalle Talepleri"** sekmesi ekle: arka raftaki atıl ürünü anında teklife bağlama ve tek tıkla teklif gönderme akışı.

## 4. 4 Temel İlke Doğrulaması ve Faz 17 Kapanışı

- [x] **(i) Güvenlik:** Teklif yalnızca doğrulanmış `esnaf` hesaplarından kabul edilir; müşteri yalnızca kendi taleplerinin tekliflerini görür/onaylar (IDOR koruması); metin alanları XSS'e karşı temizlenir; tüm sorgular parametreli `SQLAlchemy 2.0.36`.
- [x] **(ii) Performans ve Hız:** `demand_requests(city, district, category_id, status)` ve `merchant_offers(demand_id, status)` indeksleri aktif; `SELECT *` yok; tüm talep ve teklif listeleri sayfalı (`pagination`).
- [x] **(iii) Kullanıcı Deneyimi (UX):** Aktif talep limiti, süresi dolan talep veya yetkisiz teklif hatalarında sade Türkçe mesajlar; teklif gönderme/onaylamada anlık `toast` geri bildirimi mevcut.
- [x] **(iv) Front-End Tasarım Kalitesi:** İhtiyaç kartları ve teklif karşılaştırma tablosu mobil, tablet ve masaüstünde taşmasız responsive, `>= 4.5:1` kontrastlı ve modüler ES2023+ bileşenli.
- [x] `pytest 8.3.4` + `httpx 0.28.1` ile konum eşleştirme, doğrulanmamış esnaf teklif engeli, mükerrer teklif reddi, teklif kabul akışı ve IDOR testlerini yazıp geçir.
- [x] Tamamlanan maddeleri `[x]` işaretle ve `feat(demands): add reverse neighborhood demand board and merchant offer matching` mesajıyla GitHub'a commit/push yap.
