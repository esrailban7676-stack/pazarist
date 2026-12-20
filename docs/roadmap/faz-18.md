# Faz 18 — "Önce Tamir Et / Yenile" Yerel Usta Rehberi ve Sürdürülebilirlik Etki Kartı

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-17.md`](./faz-17.md) | **Sonraki:** [`faz-19.md`](./faz-19.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 19'a geçilir.

**Faz Hedefi:** Bilinçli tüketim vizyonunu *"yenisini almadan önce mahallendeki ustaya tamir ettir"* yaklaşımıyla derinleştirmek; esnafların **Tamir / Bakım / Tadilat Hizmeti** sunmasını, Akıllı Ürün Süzgeci'nin uygun durumlarda yerel tamir ustası önermesini ve kullanıcı/esnaf için somut **Sürdürülebilirlik & Yerel Ekonomi Etki Kartı** üretilmesini sağlamak.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`repair_services`, `repair_appointments`, `impact_metrics`)
- **Front-End:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Yerel usta keşif kartları, randevu talebi, Sürdürülebilirlik Etki Kartı)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Yerel Tamir / Bakım / Tadilat Hizmetleri ve Randevu Akışı

- [x] `repair_services(id, store_id, title, category_id, estimated_min_price, estimated_max_price, turnaround_days, description, is_active)` ve `repair_appointments(id, service_id, user_id, store_id, item_description, preferred_date, status, created_at)` tablolarını konum/kategori indeksleriyle oluştur.
- [x] Esnaf için `POST /api/v1/stores/me/repair-services`, `PATCH` ve `DELETE` uç noktalarını sahiplik doğrulamasıyla yaz (ayakkabı, terzi, saat, küçük ev aleti, bisiklet, elektronik vb.).
- [x] Herkese açık `GET /api/v1/repair-services` (il/ilçe/mahalle + kategori filtreli, sayfalı) ve müşteri için `POST /api/v1/repair-services/{service_id}/appointments` randevu talep uç noktalarını geliştir.
- [x] Esnafın gelen tamir randevularını onaylama/tamamlama (`PATCH /api/v1/stores/me/repair-appointments/{id}/status`) ve bildirim gönderme akışını bağla.

## 2. Akıllı Ürün Süzgeci — "Yenisini Almadan Önce Tamir Et" Entegrasyonu

- [x] Faz 6'daki `POST /api/v1/smart-filter/evaluate` motorunu genişlet: kullanıcı `already_own_similar=True` işaretlediğinde veya ilgili kategoride aynı ilçede aktif tamir hizmeti sunan esnaf bulunduğunda, yanıt içine şeffaf bir **`repair_alternatives[]`** öneri listesi (yakındaki en fazla 3 doğrulanmış usta) ekle.

## 3. Sürdürülebilirlik ve Yerel Ekonomi Etki Kartı

- [x] `GET /api/v1/impact/me` (`musteri`): kullanıcının **Gel-Al** siparişleriyle önlediği tahmini kargo karbon salımı (`kg CO₂`), **mahalle esnafında kalan toplam harcama (TL)**, **tamir ettirdiği ürün adedi** ve **72 Saat Bekleme Listesi'yle önlediği gereksiz tüketim** metriklerini hesapla.
- [x] `GET /api/v1/stores/me/impact` (`esnaf`): esnafın kurtardığı arka raf ürün sayısı, tamamladığı tamir hizmeti adedi ve yerel Gel-Al oranıyla oluşturduğu çevresel/ekonomik katkı özetini döndür.
- [x] Ön yüzde `tamir-rehberi.html` sayfası ile profil/panel ekranlarına paylaşılabilir ve erişilebilir **Sürdürülebilirlik Etki Kartı** modüler bileşenini ekle.

## 4. 4 Temel İlke Doğrulaması ve Faz 18 Kapanışı

- [x] **(i) Güvenlik:** Tamir hizmeti yazma yalnızca `esnaf` sahipliğinde; randevu verileri yalnızca talep eden müşteri ve ilgili esnafa açık (IDOR korumalı); fiyat aralıkları ve tarihler `Pydantic 2.10.3` ile doğrulanıyor; tüm sorgular parametreli `SQLAlchemy 2.0.36`.
- [x] **(ii) Performans ve Hız:** `repair_services(store_id, category_id, is_active)` ve `repair_appointments(store_id, status)` indeksleri aktif; `SELECT *` yok; usta listeleri sayfalı ve etki özetleri TTL önbellekli (`caching`).
- [x] **(iii) Kullanıcı Deneyimi (UX):** Tamir önerisi zorlayıcı değil ilham verici sade Türkçe ile sunuluyor; randevu oluşturma ve etki kartında `loading`, `toast` ve `empty state` geri bildirimleri eksiksiz.
- [x] **(iv) Front-End Tasarım Kalitesi:** Usta kartları ve Etki Kartı mobil/tablet/masaüstü uyumlu (`responsive`), `>= 4.5:1` kontrastlı ve semantik ikon/etiketli.
- [x] `pytest 8.3.4` + `httpx 0.28.1` ile tamir hizmeti CRUD, Akıllı Süzgeç tamir alternatifi önerisi, randevu durum akışı ve CO₂/yerel katkı hesaplama testlerini yazıp geçir.
- [x] Tamamlanan maddeleri `[x]` işaretle ve `feat(sustainability): add local repair directory, smart-filter repair hints and impact card` mesajıyla GitHub'a commit/push yap.
