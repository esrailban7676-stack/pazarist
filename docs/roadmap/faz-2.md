# Faz 2 — Esnaf Dijital Vitrinleri, Ürün Listeleme ve "Arka Raftan Vitrine"

> **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.agent/rules/pazarist-rules.md`](../../.agent/rules/pazarist-rules.md) | **Önceki:** [`faz-1.md`](./faz-1.md) | **Sonraki:** [`faz-3.md`](./faz-3.md)

**Faz Hedefi:** Her küçük esnafa kendine ait mini web sitesi (`/magaza/[slug]`) kazandırmak; mağaza/ürün CRUD işlemlerini, görünürlük yönetimini (`Ana Vitrin` / `Arka Raftan` / `Taslak`) ve kullanıcı dostu esnaf yönetim panelini hayata geçirmek.

---

## 1. Mağaza ve Ürün CRUD API Servisleri (`FastAPI 0.115.6`)

- [ ] Mağaza uç noktalarını geliştir: `POST /api/v1/stores`, `GET /api/v1/stores` (sayfalı), `GET /api/v1/stores/{slug}`, `PATCH /api/v1/stores/me`.
- [ ] Ürün uç noktalarını geliştir: `POST /api/v1/products`, `GET /api/v1/products` (sayfalı), `GET /api/v1/products/{id}`, `PATCH /api/v1/products/{id}`, `DELETE /api/v1/products/{id}` (soft delete).
- [ ] Özgün görünürlük yönetimi uç noktasını (`PATCH /api/v1/products/{id}/visibility`) ekle (`vitrin`, `arka_raf`, `depo_gizli`, `taslak` + `shelf_note`).
- [ ] Kategori ağacı uç noktasını (`GET /api/v1/categories`) oluştur.
- [ ] Tüm mağaza/ürün yazma işlemlerinde sahiplik kontrolü (`store.owner_id == current_user.id`) ve `selectinload`/`joinedload` ile N+1 sorgu korumasını uygula.
- [ ] Tüm listeleme uç noktalarında zorunlu sayfalama (`page`, `limit <= 50`, `total`, `items`) şemasını standartlaştır.

## 2. Esnaf Mini Web Sitesi ve Ürün Detay Ekranları (`Next.js 15.1.3`)

- [ ] Ana Vitrin Portalı (`/`) sayfasını oluştur: platform tanıtımı, öne çıkan yerel esnaf mağazaları ve kategori kartları.
- [ ] Esnaf Mini Web Sitesi (`/magaza/[slug]`) sayfasını Server Components (SSR) ile geliştir: mağaza kapağı, logo, hikâye, ilçe/adres/iletişim bilgileri ve paylaşılabilir benzersiz bağlantı.
- [ ] Mağaza sayfasında iki net vitrin alanı kurgula: **"Öne Çıkan Vitrin Ürünleri"** ve **"Arka Raftan / Depodan Seçkiler"** (özel rozet ve raf notu vurgusuyla).
- [ ] Ürün Detay Sayfası (`/urun/[id]`) geliştir: görsel önizleme, fiyat, stok durumu, raf notu, açıklama ve ilgili esnaf mağaza kartı.
- [ ] Modüler vitrin bileşenlerini oluştur (`StoreHeader`, `ProductCard`, `VisibilityBadge`, `Pagination`, `EmptyState`, `ProductCardSkeleton`).

## 3. Esnaf Yönetim Paneli (`/panel`) ve UX Akışları

- [ ] Teknik bilgi gerektirmeyen **"Mağazanı 3 Adımda Aç"** başlangıç akışını oluştur (1. Mağaza Adı & Semt, 2. Tanıtım & İletişim, 3. İlk Ürünü Ekle).
- [ ] Sade Türkçe etiketlerle (`Ana Vitrinde Göster`, `Arka Raftan Sergile`, `Şimdilik Gizli`) ürün ekleme/düzenleme ekranını ve tek tıkla görünürlük anahtarını geliştir.
- [ ] `TanStack Query 5.62.7` ile iyimser güncelleme (optimistic UI), yükleme iskeletleri, boş durum yönlendirmeleri ve başarı/hata toast geri bildirimlerini bağla.
- [ ] Tüm form ve kartlarda mobil öncelikli (`360px` → `1440px`) responsive ızgara, `>= 44x44 px` dokunma hedefleri ve klavye erişilebilirliğini (a11y) doğrula.

## 4. Faz 2 — 4 Temel İlke Doğrulaması ve GitHub Kapanışı

- [ ] **(i) Güvenlik:** Gizli bilgiler yalnızca `.env` içinde; tüm mağaza/ürün sorguları parametreli (`SQLAlchemy 2.0.36`), tüm girdiler `Pydantic 2.10.3` ile sunucu tarafında doğrulanmış ve sahiplik kontrolü (IDOR → `403`) aktif.
- [ ] **(ii) Performans ve Hız:** Sık sorgulanan sütunlar indeksli, `SELECT *` yerine yalnızca gerekli sütunlar çekiliyor, N+1 sorgular `selectinload` ile önlenmiş ve tüm listeler sayfalı (`limit <= 50`).
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Hata mesajları anlaşılır Türkçe; yükleniyor (`loading`/`skeleton`), başarılı (`toast`) ve boş durum (`empty state`) geri bildirimleri eksiksiz.
- [ ] **(iv) Front-End Tasarım Kalitesi:** `Next.js 15.1.3` + `Tailwind CSS 3.4.17` arayüzü mobil/masaüstü `responsive`, tutarlı renk/tipografi hiyerarşili ve modüler bileşenlerle (`StoreHeader`, `ProductCard`, `VisibilityBadge`) temiz kodlanmış.
- [ ] `pytest 8.3.4` ile mağaza/ürün CRUD, görünürlük geçişi, sayfalama ve IDOR engeli (`403`) testlerini geçir.
- [ ] Tamamlanan tüm görev kutucuklarını `[x]` olarak işaretle ve `.env` / build dosyalarının dışlandığını doğrula.
- [ ] Conventional Commits (`feat(stores): ...`, `feat(products): ...`, `feat(vitrin): ...`) ile GitHub'a commit ve push yap.
