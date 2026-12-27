# Proje geliştirme aşamaları: kanıt çizelgesi

Danışman değerlendirme formundaki A–F maddelerinin projede nerede karşılandığını gösterir.
Durum sütunu 27 Aralık 2026 tarihlidir. ✅ hazır, ⏳ yapılacak.

| Kod | İstenen | Nerede? | Durum |
| :-- | :--- | :--- | :-- |
| **A** | Kapak, klasör düzeni, GitHub bağlantıları, belgeler | [`README.md`](../README.md), [`docs/`](./) | ✅ |
| **B** | Problem, çözüm mimarisi, hedef kitle, kazanımlar | [`PROJE_MAKALESI.md`](../PROJE_MAKALESI.md) bölüm 1, 2, 3 ve 4 | ✅ |
| **C-a** | Faz faz, işaretlenen yol haritası | [`TODO.md`](../TODO.md) | ✅ |
| **C-b** | Teknolojiler ve net sürümleri | [`docs/roadmap/README.md`](./roadmap/README.md) bölüm 1, [`requirements.txt`](../backend/requirements.txt) | ✅ |
| **C-c** | Token dostu: her faz ayrı dosya | [`faz-1.md`](./roadmap/faz-1.md) – [`faz-20.md`](./roadmap/faz-20.md) | ✅ |
| **C-d** | 4 ilke yol haritasında ve kural dosyalarında | [Yol haritası bölüm 4](./roadmap/README.md), [`.cursor/rules`](../.cursor/rules/proje_kurallari.mdc), [`.antigravity`](../.antigravity/rules.md), [`.agent/rules`](../.agent/rules/pazarist-rules.md) | ✅ |
| **C-e** | GitHub'da ve düzenli geliştirme | Commit geçmişi: 7 Aralık'tan bugüne, konu konu | ✅ |
| **D-a** | Her faz ayrı sohbette | Antigravity sohbetleri. GitHub'da izi: fazların ayrı commit'leri ve `faz_..._calistir` dallarının birleşmeleri | ✅ Sohbetler sunumda gösterilir |
| **D-b** | Fazlar sırayla, yerelde hatasız | `PAZARIST-BASLAT.bat`, [`KURULUM.md`](./KURULUM.md) | ✅ |
| **D-c** | Fonksiyonel ve uç durum testleri | `backend/tests` (her fazın kendi test dosyası var), `TESTLERI-CALISTIR.bat` | ✅ |
| **E** | Yayın hataları giderilmiş, `.env` tamam, veritabanı geçişleri sorunsuz | [`.env.production.example`](../.env.production.example), `backend/alembic/versions`, [`GUVENLIK_RAPORU.md`](./GUVENLIK_RAPORU.md) | ✅ Uygulama canlı ayarla açıldı, 16 geçiş SQLite üzerinde çalıştı. Canlı sitede SQLite var, MySQL/MariaDB henüz denenmedi |
| **F** | Canlı sunucu, SSL, alan adı | [`render.yaml`](../render.yaml), [`UCRETSIZ_YAYIN.md`](./UCRETSIZ_YAYIN.md), [`CANLI_YAYIN_REHBERI.md`](./CANLI_YAYIN_REHBERI.md), [`sunucu_kur.sh`](../scripts/sunucu_kur.sh) | ✅ https://pazarist.onrender.com yayında, HTTPS çalışıyor. Ücretsiz alt alan adı ve SQLite kullanılıyor; yeni kayıtlar servis uyuyunca sıfırlanır |

## Faz ve test eşleşmesi

| Faz | Test dosyası | Faz | Test dosyası |
| :-- | :--- | :-- | :--- |
| 1 | `test_faz1_core.py` | 11 | `test_faz11_engagement_bridge.py` |
| 2 | `test_faz2_auth.py` | 12 | `test_faz12_promotions.py` |
| 3 | `test_faz3_stores.py` | 13 | `test_faz13_budget.py` |
| 4 | `test_faz4_catalog.py` | 14 | `test_faz14_analytics.py` |
| 5 | `test_faz5_search.py` | 15 | `test_faz15_security.py` |
| 6 | `test_faz6_smart_filter.py` | 16 | `test_faz16_pwa_a11y_deploy.py` |
| 7 | `test_faz7_orders.py` | 17 | `test_faz17_demands.py` |
| 8 | `test_faz8_engagement.py` | 18 | `test_faz18_repair_and_impact.py` |
| 9 | Ekranlar tarayıcıda denenir | 19 | `test_faz19_community.py` |
| 10 | `test_faz10_e2e.py`, `test_faz10_edge_security.py`, `test_faz10_performance.py` | 20 | `test_faz20_stories_and_neighbor.py` |

Fazlardan sonra eklenenler: `test_final_ozellikleri.py`, `test_mahalle_ozellikleri.py`, `test_store_scorecard_pricing.py`, `test_guvenlik.py`.
