# Faz 8 — Esnaf-Müşteri Soru/Mesajlaşma Sistemi, Değerlendirme/Yorumlar ve Bildirim Mekanizması

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-7.md`](./faz-7.md) | **Sonraki:** [`faz-9.md`](./faz-9.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 9'a geçilir.

**Faz Hedefi:** Esnaf ile müşteri arasında şeffaf ve güvenli ürün soru-cevap/mesajlaşma kanalını, yalnızca doğrulanmış sipariş sahiplerinin bırakabildiği puanlama/yorum sistemini ve platform geneli bildirim mekanizmasını geliştirmek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `Pydantic 2.10.3`, `SQLAlchemy 2.0.36`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`questions`, `reviews`, `notifications` indeksli tabloları)
- **Front-End Uyumluluk:** `HTML5`, `CSS3`, `JavaScript ES2023+` (XSS korumalı soru/yorum gösterimi ve okunmamış bildirim sayacı)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Esnaf-Müşteri Ürün Soru ve Mesajlaşma Sistemi

- [ ] `Pydantic 2.10.3` (`extra="forbid"`) ile `QuestionCreateRequest` (10–500 karakter), `QuestionAnswerRequest` (5–1000 karakter, `is_public: bool`) ve `QuestionResponse` şemalarını tanımla.
- [ ] `POST /api/v1/products/{product_id}/questions` (`musteri`): ürün veya arka raf detayı hakkında esnafa doğrudan soru gönderme.
- [ ] `GET /api/v1/products/{product_id}/questions` (herkese açık, sayfalı): yalnızca esnafın yanıtlayıp herkese açık işaretlediği soruları listele.
- [ ] `GET /api/v1/stores/me/questions` (`esnaf`, durum filtresi: `yanit_bekleyen | yanitlandi`, sayfalı) ve `PATCH /api/v1/stores/me/questions/{question_id}/answer` uç noktalarını sahiplik kontrolüyle geliştir.
- [ ] `GET /api/v1/questions/me` (`musteri`, sayfalı) ile müşterinin sorduğu tüm soruları ve esnaf yanıtlarını takip etmesini sağla.

## 2. Doğrulanmış Sipariş Tabanlı Değerlendirme ve Yorumlar

- [ ] `Pydantic 2.10.3` (`extra="forbid"`) ile `ReviewCreateRequest` (`rating: 1..5`, `comment: 5..800 karakter`) ve `ReviewResponse` şemalarını tanımla.
- [ ] `POST /api/v1/orders/{order_id}/review` (`musteri`): yalnızca `tamamlandi` durumundaki kendi siparişi için ve sipariş başına en fazla 1 kez mağaza/ürün değerlendirmesi yapılabilmesini doğrula.
- [ ] Yeni değerlendirme eklendiğinde veya Admin tarafından moderasyonla kaldırıldığında ilgili mağazanın `average_rating` ve `review_count` alanlarını tutarlı biçimde güncelle ve mağaza vitrin önbelleğini temizle.
- [ ] `GET /api/v1/stores/{slug}/reviews` (zorunlu sayfalama, puan filtresi) ve Admin moderasyon uç noktasını (`DELETE /api/v1/admin/reviews/{review_id}`) oluştur.

## 3. Platform Bildirim Mekanizması (`/api/v1/notifications`)

- [ ] `backend/app/services/notification_service.py` içinde merkezi bildirim üreticisini yaz ve aşağıdaki olaylara bağla:
  - Yeni sipariş geldiğinde → **Esnafa** bildirim
  - Sipariş durumu güncellendiğinde → **Müşteriye** bildirim
  - Ürün kritik stok eşiğine düştüğünde → **Esnafa** bildirim
  - Ürün sorusu geldiğinde → **Esnafa**, yanıtlandığında → **Müşteriye** bildirim
  - Mağaza doğrulaması onaylandığında/reddedildiğinde → **Esnafa** bildirim
  - 72 Saat Bekleme Listesi süresi dolduğunda → **Müşteriye** hatırlatma bildirimi
- [ ] `GET /api/v1/notifications` (sayfalı, `unread_only` filtresi), `GET /api/v1/notifications/unread-count`, `PATCH /api/v1/notifications/{id}/read` ve `PATCH /api/v1/notifications/read-all` uç noktalarını sahiplik kontrolüyle tamamla.

## 4. 4 Temel İlke Doğrulaması ve Faz 8 Kapanışı

- [ ] **(i) Güvenlik:** Kullanıcıların girdiği soru, yanıt ve yorum içeriklerinde XSS'e karşı HTML etiketleri sanitize/reddediliyor; tamamlanmamış veya başkasına ait siparişe yorum bırakma engelleniyor; bildirimler yalnızca alıcı kullanıcıya açık (IDOR korumalı); tüm sorgular parametreli `SQLAlchemy 2.0.36`.
- [ ] **(ii) Performans ve Hız:** `questions(store_id, status)`, `reviews(store_id, created_at)` ve `notifications(user_id, is_read, created_at)` indeksleri aktif; `SELECT *` yok; tüm listeler sayfalı (`pagination`); puan güncellemesinde ilgili mağaza cache'i temizleniyor.
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Mükerrer yorum, tamamlanmamış sipariş, boş mesaj veya yetkisiz yanıt durumlarında anlaşılır Türkçe geri bildirimler sağlanıyor.
- [ ] **(iv) Front-End Tasarım Kalitesi:** Bildirimler kategori ikonu/tipi, okunma durumu ve göreli zaman damgasıyla; yorumlar yıldız dağılım özetiyle modüler UI bileşenlerine hazır şekilde dönüyor.
- [ ] `pytest 8.3.4` + `httpx 0.28.1` ile soru-cevap akışı, XSS payload koruması, tamamlanmamış siparişe yorum engeli, ortalama puan güncellemesi ve bildirim okundu işaretleme testlerini yazıp geçir.
- [ ] Tamamlanan maddeleri `[x]` işaretle ve `feat(engagement): add merchant-customer Q&A, verified reviews and notification system` mesajıyla GitHub'a commit/push yap.
