# Faz 19 — "Askıda Mahalle" Sosyal Dayanışma Modülü ve Yerel Topluluk Koleksiyonları

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-18.md`](./faz-18.md) | **Sonraki:** [`faz-20.md`](./faz-20.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 20'ye geçilir.

**Faz Hedefi:** Köklü mahalle ve esnaf kültürümüzdeki **"Askıda Ürün"** dayanışmasını şeffaf, onur kırıcı olmayan ve suistimale kapalı dijital bir modele taşımak; ayrıca mevsimlik/tematik **Yerel Topluluk Koleksiyonları** ile mahalle esnafının keşfedilebilirliğini artırmak.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`suspended_items`, `suspended_redemptions`, `community_collections`, `collection_items`)
- **Front-End:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Askıda Mahalle panosu, anonim kodlu teslim akışı, tematik koleksiyon vitrini)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. "Askıda Mahalle" Şeffaf Sosyal Dayanışma API'leri

- [ ] `suspended_items(id, store_id, product_id, donor_user_id, quantity_total, quantity_remaining, status, created_at)` ve `suspended_redemptions(id, suspended_item_id, claim_code, claimed_by_user_id_nullable, redeemed_at, status)` tablolarını `INDEX(store_id, status)` ve `UNIQUE(claim_code)` ile oluştur.
- [ ] Esnafın hangi temel ürünlerin askıya uygun olduğunu işaretleyebilmesini (`is_suspendable: bool`, örn. kırtasiye seti, temel ihtiyaç) sağla.
- [ ] `POST /api/v1/askida` (giriş yapmış müşteri veya esnaf): doğrulanan ürün stoğundan atomik olarak düşerek askıya ürün bırakma; bağışçı kimliğini isteğe bağlı anonim tutma.
- [ ] `GET /api/v1/askida` (il/ilçe/mahalle filtreli, sayfalı): mahalledeki aktif askıda ürün sayaçlarını şeffaf biçimde listele.
- [ ] `POST /api/v1/askida/{item_id}/claim` (suistimale karşı kullanıcı başına haftalık makul limit + atomik satır kilidi) ile tek kullanımlık anonim **Teslim Kodu** üret; esnafın `POST /api/v1/stores/me/askida/redeem` ile kodu doğrulayıp teslimi tamamlamasını sağla.

## 2. Yerel Topluluk Koleksiyonları (Mevsimlik & Tematik Seçkiler)

- [ ] `community_collections(id, title, slug, description, city, district, created_by_admin_id, is_published, created_at)` ve `collection_items(collection_id, product_id, editor_note, display_order)` tablolarını oluştur.
- [ ] `GET /api/v1/collections` (TTL önbellekli, sayfalı) ve `GET /api/v1/collections/{slug}` uç noktalarını yaz (örn. *"Okula Dönüş Yerel Kırtasiyeler"*, *"Arka Raftan Nadide Parçalar"*, *"Kışa Hazırlık Mahalle Ustaları"*).
- [ ] Admin için koleksiyon oluşturma/ürün ekleme (`POST /api/v1/admin/collections`, `POST /api/v1/admin/collections/{id}/items`) ve cache temizleme uç noktalarını geliştir.

## 3. Ön Yüz Dayanışma ve Koleksiyon Arayüzleri

- [ ] `askida-mahalle.html` sayfasını oluştur: mahalle bazlı askıda ürün sayaçları, tek tıkla "Askıya Bırak", gizlilik dostu "Askıdan Talep Et" akışı ve şeffaf topluluk dayanışma özeti.
- [ ] Ana sayfa ve keşif sayfasına **Yerel Topluluk Koleksiyonları** vitrin şeridini ekle.

## 4. 4 Temel İlke Doğrulaması ve Faz 19 Kapanışı

- [ ] **(i) Güvenlik:** Askıda ürün düşümü ve teslim kodu kullanımı atomik `SELECT ... FOR UPDATE` ile yarış durumlarına karşı korumalı; haftalık talep limiti aktif; bağışçı/alıcı mahremiyeti korunuyor; tüm sorgular parametreli `SQLAlchemy 2.0.36`.
- [ ] **(ii) Performans ve Hız:** Konum/durum ve `claim_code` indeksleri aktif; `SELECT *` yok; koleksiyonlar TTL önbellekli (`caching`) ve listeler sayfalı (`pagination`).
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Hassas ve kapsayıcı Türkçe dil kullanılıyor; limit aşımı veya tükenen askı kalemlerinde net yönlendirici mesajlar, `loading`, `toast` ve `empty state` geri bildirimleri mevcut.
- [ ] **(iv) Front-End Tasarım Kalitesi:** Dayanışma kartları ve koleksiyon vitrini mobil, tablet ve masaüstünde responsive, `>= 4.5:1` kontrastlı ve tasarım token'larıyla uyumlu.
- [ ] `pytest 8.3.4` + `httpx 0.28.1` ile askıya bırakma, eşzamanlı talep kilidi, haftalık limit aşımı, tek kullanımlık kod tekrar kullanım reddi ve koleksiyon önbellek testlerini yazıp geçir.
- [ ] Tamamlanan maddeleri `[x]` işaretle ve `feat(community): add Askida Mahalle solidarity system and local curated collections` mesajıyla GitHub'a commit/push yap.
