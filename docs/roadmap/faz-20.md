# Faz 20 — "Ustanın Hikâyesi" Zanaat Kartları, Bilinçli Komşu Profili ve 20 Fazlık Tam Sistem Finali

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-19.md`](./faz-19.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Pazarist'in 20 fazlık tüm mimarisinin son farklılaştırıcı modülleri ve nihai sistem doğrulaması bu oturumda tamamlanır.

**Faz Hedefi:** Büyük e-ticaret sitelerinin soğuk ürün listelerinden tamamen ayrışarak esnafın emeğini ve arka raftaki ürünlerin öyküsünü anlatan **"Ustanın Hikâyesi / Zanaat Kartları"**nı, manipülasyonsuz **"Bilinçli Komşu Profili"**ni hayata geçirmek ve **20 fazlık tüm platformun** nihai uçtan uca kalite/teslim onayını tamamlamak.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & API:** `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`, `Pillow 11.0.0`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`craft_stories`, `neighbor_badges`)
- **Front-End & PWA:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Zanaat hikâye kartları, Bilinçli Komşu profili, tam sistem erişilebilirlik finali)
- **Test & Kalite:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. "Ustanın Hikâyesi" ve Arka Raf Zanaat Kartları

- [x] `craft_stories(id, store_id, product_id_nullable, title, story_text, care_tip, years_of_craft, image_url, is_published, created_at)` tablosunu `INDEX(store_id, is_published, created_at)` ile oluştur.
- [x] Esnaf için `POST /api/v1/stores/me/stories`, `PATCH` ve `DELETE` uç noktalarını sahiplik kontrolü ve güvenli görsel yükleme (`Pillow 11.0.0`, WebP, EXIF temizleme) ile yaz.
- [x] Herkese açık `GET /api/v1/stores/{slug}/stories` ve `GET /api/v1/stories/featured` (TTL önbellekli, sayfalı) uç noktalarıyla esnaf vitrinine samimi bir "Dükkânın & Ürünün Hikâyesi" bölümü kazandır.

## 2. Reklamsız, Manipülasyonsuz "Bilinçli Komşu Profili"

- [x] Klasik "daha çok harca, puan kazan" sadakat sistemlerinin aksine **bilinçli ve yerel davranışı** ödüllendiren rozet/katkı kurallarını (`backend/app/services/neighbor_profile_service.py`) yaz:
  - *Bilinçli Karar Verici* (72 Saat Bekleme Listesi kullanımı ve dürtüsel alımdan vazgeçme)
  - *Mahalle Dostu* (Gel-Al yerel siparişler)
  - *Onarım Savunucusu* (Tamir/bakım hizmeti tercihi)
  - *Dayanışma Komşusu* ("Askıda Mahalle" katkısı)
- [x] `GET /api/v1/profile/me/neighbor-summary` uç noktasını oluştur ve ön yüzde kullanıcı profili sayfasında sade, erişilebilir rozet kartlarıyla sergile.

## 3. 20 Fazlık Tam Sistem Regresyonu, Güvenlik & Performans Finali

- [x] Faz 1'den Faz 20'ye tüm modülleri kapsayan tam regresyon test paketini (`pytest 8.3.4` + `httpx 0.28.1`) çalıştır ve %100 geçiş sağla (özellikle Faz 17–20 akışları: Ters Talep, Tamir Önerisi, Askıda Mahalle atomik kilidi, Zanaat Kartları ve Komşu Profili).
- [x] Tüm yeni tablolar için `MySQL 8.0 / MariaDB 10.4.32` `EXPLAIN` indeks denetimini, `SELECT *` yasağı taramasını ve XSS/SQLi/IDOR/RBAC güvenlik denetimini tamamla.
- [x] Tüm sayfalarda mobil (`360px+`), tablet (`768px+`), masaüstü (`1440px+`) responsive düzeni, `WCAG 2.1 AA` kontrast (`>= 4.5:1`), PWA çevrimdışı davranışı ve Türkçe hata/loading/toast/empty state tutarlılığını son kez doğrula.
- [x] `TODO.md`, `README.md`, `PROJE_MAKALESI.md` ve `docs/roadmap/README.md` dosyalarında 20 fazın tamamının güncel durumunu ve final sunum/demo akış kılavuzunu (`docs/DEMO_SENARYOSU.md`) tamamla.

## 4. 4 Temel İlke Nihai Doğrulaması ve 20 Faz Kapanışı

- [x] **(i) Güvenlik:** `.env` ve `.env.*` repoda yok; tüm 20 fazda JWT, RBAC, IDOR, parametreli SQL, Pydantic doğrulama, XSS/CSP, rate limit, `audit_logs` ve KVKK doğrulandı.
- [x] **(ii) Performans ve Hız:** Tüm tablolarda `INDEX`, sıfır `SELECT *`, zorunlu sayfalama, TTL önbellekleme, `300 ms` `debounce` ve PWA statik önbelleği doğrulandı.
- [x] **(iii) Kullanıcı Deneyimi (UX):** Platform genelinde %100 sade Türkçe hata/bilgi mesajları, `loading`/`skeleton`, `toast` ve `empty state` eksiksiz çalışıyor.
- [x] **(iv) Front-End Tasarım Kalitesi:** Tutarlı tasarım sistemi, modüler `HTML5/CSS3/ES2023+` bileşenleri, erişilebilir kontrast ve kusursuz responsive yerleşim tüm ekranlarda onaylandı.
- [x] Tüm `[ ]` maddelerini `[x]` olarak işaretle ve `chore(release): add craft stories, conscious neighbor profile and complete 20-phase final release` mesajıyla GitHub'a commit/push yap.
