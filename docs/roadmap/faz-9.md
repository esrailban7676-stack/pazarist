# Faz 9 — Responsive Ön Yüz Tasarım Sistemi, Esnaf Yönetim Paneli ve Müşteri Vitrin Arayüzü

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-8.md`](./faz-8.md) | **Sonraki:** [`faz-10.md`](./faz-10.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 10'a geçilir.

**Faz Hedefi:** `HTML5`, `CSS3` ve `JavaScript ES2023+` ile mobil, tablet ve masaüstü tam uyumlu (`responsive`), tutarlı renk/tipografi tasarım sistemine sahip, erişilebilir (WCAG 2.1 AA) müşteri keşif/vitrin/akıllı süzgeç arayüzleri ile esnaf yönetim ve analitik panelini uçtan uca hayata geçirmek.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Front-End:** `HTML5` (semantik yapı), `CSS3` (`:root` tasarım token'ları, Grid/Flexbox, responsive kırılımlar), `JavaScript ES2023+` (ES Modules, `fetch`, `AbortController`, `debounce`)
- **Backend Entegrasyonu:** `FastAPI 0.115.6` REST API (Faz 1 – Faz 8 uç noktaları)
- **Kalite Standartları:** `WCAG 2.1 AA` kontrast (`>= 4.5:1`), Mobile-First (`360px+`), XSS güvenli DOM üretimi (`textContent`)

---

## 1. Tasarım Sistemi (`CSS3` Token'ları) ve Modüler Bileşen Kütüphanesi

- [ ] `frontend/css/tokens.css` içinde tutarlı renk paletini (sıcak yerel çarşı/butik tonları, durum renkleri: `success`, `warning`, `danger`), tipografi hiyerarşisini, `8px` spacing ölçeğini, border-radius ve gölge token'larını tanımla (tüm metinlerde minimum `4.5:1` kontrast).
- [ ] `frontend/css/layout.css` ve `components.css` ile mobil (`360px+`), tablet (`768px+`) ve masaüstü (`1200px+`) kırılımlarında kusursuz çalışan responsive grid ve bileşen stillerini yaz; `prefers-reduced-motion` desteği ve görünür `:focus-visible` odak halkaları ekle.
- [ ] `frontend/js/components/` altında tekrar kullanılabilir modüler ES2023+ bileşenlerini oluştur: `navbar.js`, `toast.js`, `skeleton.js`, `emptyState.js`, `pagination.js`, `productCard.js`, `storeCard.js`, `modal.js`.
- [ ] `frontend/js/api/client.js` içinde merkezi `fetch` sarmalayıcısını yaz: otomatik JWT başlığı, `401` token yenileme, ağ/sunucu hatalarının anlaşılır Türkçe mesajlara çevrilmesi ve tüm kullanıcı metinlerinin `textContent` ile XSS-güvenli işlenmesi.

## 2. Müşteri Arayüzleri: Keşif, Mağaza Vitrini, Akıllı Ürün Süzgeci ve Sipariş

- [ ] **Ana Sayfa ve Konum Bazlı Keşif (`index.html`, `kesif.html`):** İl/ilçe/mahalle seçicileri, `300 ms` debounce'lu arama çubuğu, kategori/fiyat/görünürlük (`Ana Vitrin` / `Arka Raf Fırsatı`) filtreleri, yükleniyor `skeleton` kartları, sayfalama ve boş durum (`empty state`) yönlendirmesi.
- [ ] **Esnaf Dijital Vitrini (`magaza.html`):** Mağaza kimlik başlığı, *"Doğrulanmış Yerel Esnaf"* rozeti, çalışma saatleri, **Ana Vitrin** ve **Arka Raftan Sergile** sekmeleri, müşteri yorumları ve ürün soru-cevap alanı.
- [ ] **Akıllı Ürün Süzgeci & 72 Saat Bekleme Listesi (`suzgec.html` / modal):** İnteraktif skorlama formu, renkli 0–100 Bilinçli Satın Alma Skoru göstergesi, açıklayıcı gerekçeler, canlı 72 saat geri sayım kartları ve toplam önlenen dürtüsel harcama (TL) özet paneli.
- [ ] **Sepet, Sipariş Takibi ve Bildirimler (`sepet.html`, `siparislerim.html`, `bildirimler.html`):** Mağazadan Teslim Alma (Gel-Al kodu) / Yerel Teslimat seçimi, sipariş durum zaman çizelgesi, bildirim merkezi ve giriş/kayıt sayfaları (`giris.html`, `kayit.html`).

## 3. Esnaf Yönetim ve Analitik Paneli (`esnaf-panel.html`)

- [ ] **Özet Analitik Dashboard:** Vitrin görüntülenme, aktif/arka raf ürün oranı, bekleyen siparişler, kritik stok uyarı kartları ve ortalama mağaza puanı görsel özet kutuları.
- [ ] **Mağaza ve Ürün Yönetimi Sekmesi:** Tek tıkla `Ana Vitrin ↔ Arka Raftan Sergile ↔ Taslak` görünürlük değiştirme, hızlı stok güncelleme, görsel yükleme önizlemesi ve doğrulama durumu takibi.
- [ ] **Sipariş ve Soru-Cevap Yönetimi Sekmesi:** Gelen siparişlerin durumunu güncelleme (`onayla`, `hazırla`, `teslime hazır`, `tamamla`), müşteri sorularını yanıtlama ve herkese açık yayınlama.
- [ ] **Admin Doğrulama Ekranı (`admin-panel.html`):** Bekleyen esnaf mağaza başvurularını inceleme, tek tıkla onaylama veya gerekçeli reddetme arayüzü.

## 4. 4 Temel İlke Doğrulaması ve Faz 9 Kapanışı

- [ ] **(i) Güvenlik:** Front-end'de kullanıcı kaynaklı hiçbir veri ham `innerHTML` ile basılmıyor (tüm dinamik alanlarda `textContent` / güvenli DOM oluşturma); rol dışı panellere erişimde otomatik yönlendirme ve oturum kapatmada güvenli temizlik aktif.
- [ ] **(ii) Performans ve Hız:** Tüm arama/filtre girişlerinde `300 ms` `debounce` + `AbortController` çalışıyor; ürün görselleri `loading="lazy"` ve optimize `WebP` boyutlarıyla yükleniyor; tüm listelerde sayfalama mevcut.
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Tüm formlarda ve API çağrılarında net Türkçe hata mesajları, `loading`/`skeleton`, `toast` bildirimleri ve yönlendirici `empty state` bileşenleri eksiksiz çalışıyor.
- [ ] **(iv) Front-End Tasarım Kalitesi:** `360px` mobil, `768px` tablet ve `1440px` masaüstü ekranlarda sıfır yatay taşma (`overflow-x`), tutarlı renk/tipografi token'ları, `>= 4.5:1` erişilebilir kontrast, en az `44x44 px` dokunma alanları ve modüler bileşen yapısı doğrulandı.
- [ ] Tamamlanan maddeleri `[x]` işaretle ve `feat(frontend): build responsive design system, storefront, smart filter and merchant dashboard` mesajıyla GitHub'a commit/push yap.
