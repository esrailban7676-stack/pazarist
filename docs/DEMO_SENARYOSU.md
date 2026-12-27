# Pazarist Sunum Senaryosu

`PAZARIST-BASLAT.bat` ile siteyi aç. Müşteri ve esnafı iki ayrı tarayıcıda (ya da biri gizli pencerede) açarsan akış canlı görünür. Hesaplar `docs/KURULUM.md` içinde.

1. **Giriş (ziyaretçi):** Ana sayfa, kategoriler, *Sokak*. Dükkânlar saatine göre açık ya da kapalı görünür.
2. **Bilinçli alışveriş (müşteri):** *Bakır tepsi 40 cm* ürününü aç, **Fiyat geçmişi** ile indirimin gerçek olduğunu göster. **Önce süzgeçten geçir** de, sonuçta tamir önerisi çıkar.
3. **Sipariş (müşteri):** Tepsiyi sepete ekle, `KOMSU10` kuponunu uygula, siparişi ver. *Bütçem* sayfasında kalan tutar değişir.
4. **Mahallede var mı? (iki taraf):** Müşteri Moda, Kadıköy için bir ürün sorar. Esnaf *Bende var* ile teklif verir, müşteri *Bunu seçtim* der.
5. **Tamir (iki taraf):** Müşteri *Bakır kalaylama* için randevu ister. Esnaf panelde *Tamir* sekmesinden kabul eder.
6. **Askıda Mahalle:** Müşteri bir ürün bırakır, başka bir müşteri (`musteri2@pazarist.com`) kod alır, esnaf aynı sayfada kodu doğrular.
7. **Esnaf paneli:** *Satışlar*, *Kampanyalar* ve *Hikâyem* sekmeleri.
8. **Yönetim:** Selin Seramik başvurusunu onayla, *Seçkiler* ve *İşlem kaydı* sekmelerini göster.
