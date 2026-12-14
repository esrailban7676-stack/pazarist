# Faz 3 — Gelişmiş Arama/Filtreleme, Görsel Optimizasyon ve Mobil Uygulama

> **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.agent/rules/pazarist-rules.md`](../../.agent/rules/pazarist-rules.md) | **Önceki:** [`faz-2.md`](./faz-2.md) | **Sonraki:** [`faz-4.md`](./faz-4.md)

**Faz Hedefi:** Türkçe karakter toleranslı arama ve çoklu filtreleme motorunu, güvenli `WebP` görsel işleme hattını, temel kullanıcı etkileşimlerini (favoriler, mağaza takibi) ve Android & iOS mobil uygulamasını (`React Native 0.76.5` + `Expo SDK 52.0.0`) tamamlamak.

---

## 1. Gelişmiş Arama, Filtreleme ve Etkileşim API'leri (`PostgreSQL 16.6`)

- [ ] `Alembic 1.14.0` migration ile `pg_trgm` ve `unaccent` eklentilerini etkinleştir; `tags`, `product_tags`, `favorites`, `store_follows` ve `product_views` tablolarını ekle.
- [ ] `products(title, description)` ve `stores(name, district)` sütunlarına `GIN` trigram indeksleri ekleyerek `< 150 ms` arama hedefini sağla.
- [ ] Birleşik arama/filtreleme uç noktasını (`GET /api/v1/search`) geliştir: `q`, `category_slug`, `min_price`, `max_price`, `district`, `visibility` (`vitrin | arka_raf | hepsi`), `tag`, `sort` ve zorunlu sayfalama.
- [ ] Favori (`POST/DELETE /api/v1/favorites/{product_id}`), mağaza takibi (`POST/DELETE /api/v1/stores/{id}/follow`) ve temel ürün görüntülenme sayacı uç noktalarını idempotent biçimde geliştir.

## 2. Güvenli Görsel Yükleme ve WebP Optimizasyon Hattı (`Pillow 11.0.0`)

- [ ] `POST /api/v1/products/{id}/images` ve `POST /api/v1/stores/me/media` uç noktalarını oluştur.
- [ ] Dosya imzası (magic bytes) doğrulaması, izin verilen tür (`JPEG/PNG/WebP`), boyut limiti (`<= 5 MB`), `Image.MAX_IMAGE_PIXELS` sınırı ve `UUIDv4` adlandırmasıyla dosya güvenliğini sağla.
- [ ] Yüklenen fotoğraflardan EXIF konum/cihaz verilerini otomatik temizle ve `WebP` formatında 3 boyut (`thumb: 320px`, `card: 640px`, `detail: 1280px`) üret.

## 3. Web Keşfet, Karşılaştırma ve Çoklu Görsel Arayüzü (`Next.js 15.1.3`)

- [ ] `/kesfet` sayfasını oluştur: 300 ms debounce arama, kategori/fiyat/semt/etiket filtreleri, *"Sadece Arka Raftan Ürünler"* hızlı anahtarı ve URL ile paylaşılabilir filtre durumu.
- [ ] Web tarafında tüm ürün/mağaza görsellerinde `next/image`, `WebP` kaynakları, `lazy-load` ve sabit en-boy oranı (`aspect-[4/3]`) ile `CLS < 0.1` standartlarını uygula.
- [ ] Esnaf paneline sürükle-bırak çoklu fotoğraf yükleyici ve ürün bazlı görüntülenme/favori özet kartlarını ekle.

## 4. Android & iOS Mobil Uygulama (`React Native 0.76.5` + `Expo SDK 52.0.0`)

- [ ] `mobile/` altında `Expo SDK 52.0.0`, `Expo Router 4.0.15`, `TypeScript 5.7.2`, `NativeWind 4.1.23` (web ile ortak tasarım token'ları), `TanStack Query 5.62.7` ve `Axios 1.7.x` kurulumunu yap.
- [ ] Mobil oturum yönetimini `Expo SecureStore 14.0.0` (Keychain/Keystore) ve otomatik token yenileme interceptor'ı ile güvenli biçimde uygula.
- [ ] **Alıcı Ekranları:** Keşfet ana ekranı (*"Arka Raftan Öne Çıkanlar"* karuseli), Bottom Sheet filtreleme, mağaza vitrin ekranı ve ürün detay/favori ekranı — `@shopify/flash-list 1.7.2` + `Expo Image 2.0.x` ile 60 FPS akıcılık.
- [ ] **Esnaf Ekranları:** `Expo Image Picker 16.0.x` ile dükkân içinden kamerayla `< 45 sn` hızlı ürün ekleme, tek dokunuşla stok/görünürlük değiştirme ve zayıf bağlantı durumunda form koruma + yeniden deneme akışı.

## 5. Faz 3 — 4 Temel İlke Doğrulaması ve GitHub Kapanışı

- [ ] **(i) Güvenlik:** Gizli anahtarlar `.env` içinde, mobil token'lar `Expo SecureStore 14.0.0` içinde; arama/etkileşim sorguları parametreli (SQLi korumalı), girdiler sunucu tarafında doğrulanmış ve yüklenen görseller magic-bytes + EXIF temizliğinden geçmiş.
- [ ] **(ii) Performans ve Hız:** `pg_trgm` `GIN` indeksleri aktif, `SELECT *` yerine sadece gerekli sütunlar çekiliyor, tüm arama sonuçları sayfalı, görseller `WebP` + lazy-load ve mobil listeler `@shopify/flash-list 1.7.2` ile 60 FPS.
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Türkçe hata mesajları, yükleniyor (`skeleton`/`loading`), başarılı (`toast`), boş durum (`empty state`) ve zayıf bağlantı kurtarma akışları hem web hem mobilde eksiksiz.
- [ ] **(iv) Front-End Tasarım Kalitesi:** Web (`Tailwind CSS 3.4.17`) ve Mobil (`NativeWind 4.1.23`) ortak renk/tipografi hiyerarşisine sahip, tam responsive ve modüler bileşen mimarisiyle temiz kodlanmış.
- [ ] Türkçe arama, görsel doğrulama/EXIF temizleme ve favori/takip uç noktalarını `pytest 8.3.4` ile test et; mobilden eklenen ürünün web `/magaza/[slug]` vitrininde anlık göründüğünü doğrula.
- [ ] Tamamlanan görevleri `[x]` ile işaretle ve Conventional Commits (`feat(search): ...`, `feat(media): ...`, `feat(mobile): ...`) ile GitHub'a commit/push yap.
