# Faz 15 — Güvenlik Sertleştirme, Denetim Kayıtları (Audit Log), Moderasyon ve Veri Gizliliği (KVKK)

> **Genel Dizin:** [`TODO.md`](../../TODO.md) | **Ana Yol Haritası:** [`README.md`](./README.md) | **Kurallar:** [`.cursor/rules/proje_kurallari.mdc`](../../.cursor/rules/proje_kurallari.mdc) · [`.antigravity/rules.md`](../../.antigravity/rules.md) | **Önceki:** [`faz-14.md`](./faz-14.md) | **Sonraki:** [`faz-16.md`](./faz-16.md)
>
> **Sohbet İzolasyon Kuralı:** Bu faz yalnızca kendi ayrı sohbet (chat) oturumunda çalıştırılır. Tüm `[ ]` maddeleri tamamlanıp doğrulandıktan ve GitHub'a push edildikten sonra yeni bir sohbette Faz 16'ya geçilir.

**Faz Hedefi:** Platformun uzun vadeli güvenilirliğini ve yasal uyumluluğunu sağlamak üzere değiştirilemez **Denetim Kayıtları (`audit_logs`)**, kullanıcı **İçerik Şikâyet ve Admin Moderasyon** akışı, gelişmiş hız sınırlama (rate limiting) ve **KVKK uyumlu kişisel veri dışa aktarma / güvenli hesap silme** özelliklerini tamamlamak.

---

## Kullanılan Teknolojiler ve Sabit Sürümler

- **Backend & Güvenlik:** `Python 3.11+`, `FastAPI 0.115.6`, `SQLAlchemy 2.0.36`, `Pydantic 2.10.3`, `PyJWT 2.10.1`
- **Veritabanı:** `MySQL 8.0` / `MariaDB 10.4.32` (`audit_logs`, `content_reports`)
- **Front-End:** `HTML5`, `CSS3`, `JavaScript ES2023+` (Şikâyet bildir modalı, Admin moderasyon ve denetim günlüğü, Hesap & Gizlilik ekranı)
- **Test:** `pytest 8.3.4`, `httpx 0.28.1`

---

## 1. Denetim Kayıtları (`audit_logs`) ve Hız Sınırlama (Rate Limiting)

- [ ] `audit_logs(id, actor_user_id, action, target_type, target_id, ip_address, metadata_json, created_at)` tablosunu `INDEX(actor_user_id, created_at)` ve `INDEX(action, created_at)` ile oluştur.
- [ ] Kritik güvenlik ve yönetim olaylarını otomatik kaydet: başarısız giriş denemeleri, parola değişimi, Admin mağaza onay/red, kullanıcı askıya alma, yorum silme ve veri dışa aktarma talepleri.
- [ ] `GET /api/v1/admin/audit-logs` (`admin`, tarih/aksiyon/aktör filtreli, zorunlu sayfalama) uç noktasını oluştur.
- [ ] Giriş, kayıt, soru gönderme, şikâyet ve arama uç noktalarında IP + kullanıcı bazlı hız sınırlama (rate limit) middleware'ini net Türkçe `429 Too Many Requests` yanıtıyla sertleştir.

## 2. İçerik Şikâyet ve Admin Moderasyon İş Akışı

- [ ] `content_reports(id, reporter_id, target_type, target_id, reason_code, description, status, resolved_by, resolution_note, created_at)` tablosunu oluştur.
- [ ] `POST /api/v1/reports` (giriş yapmış kullanıcı): yanıltıcı ürün, sahte indirim, uygunsuz yorum veya kural dışı mağaza bildirimi oluşturma (mükerrer spam şikâyeti engelleme).
- [ ] `GET /api/v1/admin/reports` (durum filtreli, sayfalı) ve `PATCH /api/v1/admin/reports/{report_id}/resolve` (`admin`) ile şikâyeti inceleme, içeriği pasife alma veya reddetme akışını tamamla.

## 3. KVKK Uyumlu Veri Gizliliği ve Hesap Yönetimi

- [ ] `GET /api/v1/privacy/me/export` (kimlik doğrulamalı): kullanıcının profil, sipariş, akıllı süzgeç, bekleme listesi, soru ve yorum verilerini parola hassas alanları hariç tutarak yapılandırılmış JSON olarak indirmesini sağla.
- [ ] `POST /api/v1/privacy/me/delete-account` (mevcut parola teyitli): kişisel tanımlayıcı verileri güvenli biçimde anonimleştirirken geçmiş sipariş kayıtlarının mali/referans bütünlüğünü koru ve tüm aktif JWT token'larını iptal et.
- [ ] Ön yüzde **"Hesap ve Gizlilik"** sayfası ile ürün/yorum kartlarına **"Bildir"** modalını ve Admin paneline **"Moderasyon & Denetim Kayıtları"** sekmelerini ekle.

## 4. 4 Temel İlke Doğrulaması ve Faz 15 Kapanışı

- [ ] **(i) Güvenlik:** Kritik işlemler denetim kaydına yazılıyor; rate limiting aktif; hesap silme ek parola onayı ve token iptali gerektiriyor; tüm sorgular parametreli `SQLAlchemy 2.0.36` ve girdiler `Pydantic 2.10.3` doğrulamalı; XSS ve IDOR kapalı.
- [ ] **(ii) Performans ve Hız:** `audit_logs` ve `content_reports` tablolarında zaman/durum indeksleri aktif; `SELECT *` yok; tüm admin inceleme tabloları sayfalı (`pagination`).
- [ ] **(iii) Kullanıcı Deneyimi (UX):** Hız sınırı aşımı, şikâyet gönderimi ve hesap silme onayında sade, şeffaf ve yönlendirici Türkçe uyarılar, `loading` ve `toast` geri bildirimleri sunuluyor.
- [ ] **(iv) Front-End Tasarım Kalitesi:** Şikâyet modalı, Admin moderasyon listesi ve Gizlilik ekranı tüm cihaz boyutlarında responsive, klavye erişimli ve `>= 4.5:1` kontrastlı.
- [ ] `pytest 8.3.4` + `httpx 0.28.1` ile denetim kaydı üretimi, rate limit `429`, şikâyet-moderasyon yaşam döngüsü, veri dışa aktarma ve anonimleştirme sonrası giriş reddi testlerini yazıp geçir.
- [ ] Tamamlanan maddeleri `[x]` işaretle ve `feat(security): add audit logs, rate limiting, moderation workflow and KVKK privacy tools` mesajıyla GitHub'a commit/push yap.
