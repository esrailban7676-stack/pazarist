# Faz 14 — Esnaf Gelişmiş İş Zekâsı (BI) Analitiği, Stok Devir Hızı ve CSV/PDF Raporlama Modülü

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-13.md`](./faz-13.md) | **Sonraki:** [`faz-15.md`](./faz-15.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 15'e geçilir.

**Faz Hedefi:** Küçük esnafların işletme kararlarını sezgisel değil veriye dayalı alabilmesi için dönem bazlı satış/dönüşüm analitiği, **"Arka Raf Performans Raporu"**, stok devir hızı göstergeleri ve tek tıkla **CSV / yazdırılabilir PDF rapor dışa aktarımı** modülünü geliştirmek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & Raporlama:** `Python 3.11+` (`csv`, `io`), `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`product_view_events`, `orders`, `order_items`, `qr_scan_events`)
- **Front-End:** `HTML5`, `CSS3` (`@media print` PDF yazdırma düzeni dâhil), `JavaScript ES2023+`
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Esnaf İş Zekâsı (BI) ve Dönüşüm Analitik API'leri

- [ ] `Pydantic 2.10.3` ile `AnalyticsDateRangeQuery` (`start_date`, `end_date`, maks. 365 gün) doğrulamasını tanımla.
- [ ] `GET /api/v1/stores/me/analytics/overview` (`esnaf`): seçilen tarih aralığında toplam ciro, sipariş sayısı, ortalama sepet tutarı, Gel-Al vs. Yerel Teslimat oranı ve QR afiş tarama sayısını döndür.
- [ ] `GET /api/v1/stores/me/analytics/back-shelf-impact`: *"Arka Raftan Sergile"* ürünlerinin toplam görüntülenme, sepete eklenme ve satışa dönüşüm oranını (`arka_raf` kaynaklı ek geliri) hesapla.
- [ ] `GET /api/v1/stores/me/analytics/product-insights` (sayfalı): en çok satan ürünler, çok görüntülenip satılmayan ürünler (fiyat/açıklama gözden geçirme önerisi) ve tahmini stok tükenme günü düşük olan ürünleri listele.

## 2. Güvenli CSV ve Yazdırılabilir PDF Rapor Dışa Aktarımı

- [ ] `GET /api/v1/stores/me/reports/orders.csv` ve `GET /api/v1/stores/me/reports/inventory.csv` (`esnaf`, `StreamingResponse`): UTF-8 BOM destekli (Excel Türkçe karakter uyumlu) ve **CSV Formula Injection** (`=`, `+`, `-`, `@` önek korumalı) güvenli CSV dışa aktarımı geliştir.
- [ ] Esnaf panelinde tek tıkla düzenli mağaza dönem raporu yazdırmayı/PDF olarak kaydetmeyi sağlayan `@media print` uyumlu rapor görünümü oluştur.

## 3. Esnaf Analitik Dashboard Arayüzü

- [ ] `esnaf-panel.html` içindeki Analitik sekmesini tarih aralığı seçicisi (`Son 7 Gün`, `Son 30 Gün`, `Bu Ay`, `Özel Aralık`), özet KPI kartları, dönem ciro trend grafiği (temiz SVG) ve CSV/PDF dışa aktarım butonlarıyla genişlet.
- [ ] Analitik özet yanıtlarını esnaf başına kısa süreli (örn. 120 sn) TTL önbellekle hızlandır; yeni sipariş veya stok güncellemesinde cache'i temizle.

## 4. 4 Temel İlke Doğrulaması ve Faz 14 Kapanışı

- [ ] **(i) Güvenlik:** Analitik ve rapor uç noktaları kesinlikle `esnaf` rolüne ve mağaza sahipliğine bağlı; CSV çıktılarında Formula Injection koruması uygulanıyor; tarih parametreleri `Pydantic 2.10.3` ile doğrulanıyor; tüm SQL sorguları parametreli.
- [ ] **(ii) Performans ve Hız:** Tarih aralığı ve mağaza bazlı bileşik indeksler aktif; `SELECT *` yok; ürün içgörü listeleri sayfalı (`pagination`) ve özet KPI'lar TTL önbellekli (`caching`).
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Veri olmayan yeni mağazalar için yönlendirici `empty state`, rapor üretilirken `loading` göstergesi ve indirme tamamlandığında `toast` bildirimi mevcut.
- [ ] **(iv) Front-End Tasarım Kalitesi:** Analitik grafikler ve KPI kartları mobil, tablet, masaüstü ve yazdırma (`@media print`) düzenlerinde taşmasız ve yüksek kontrastlı (`>= 4.5:1`).
- [ ] `pytest 8.3.4` + `httpx 0.28.1` ile dönem ciro hesabı, arka raf dönüşüm metrikleri, CSV Formula Injection koruması ve başka esnafın raporuna erişim (`403`) testlerini yazıp geçir.
- [ ] Tamamlanan maddeleri `[x]` işaretle ve `feat(analytics): add merchant BI dashboard, back-shelf ROI metrics and safe CSV/PDF reports` mesajıyla GitHub'a commit/push yap.
