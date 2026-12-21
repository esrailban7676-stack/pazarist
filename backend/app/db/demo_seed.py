"""Sunum ve yerel geliştirme için gerçekçi 2026 sonu Türkiye piyasası demo verisi tohumlama aracı.

Kullanım:
    cd backend
    python -m app.db.demo_seed

Güvenlik:
    - Yalnızca `APP_ENV != "production"` iken çalışır.
    - Parola koda gömülmez; `.env` içindeki `DEMO_PASSWORD` değişkeninden okunur.
    - Tekrar çalıştırıldığında mevcut kayıtları çoğaltmaz (idempotent).
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base, utc_now
from app.db.seed_locations import seed_turkey_locations
from app.db.session import build_engine
import app.models  # noqa: F401
from app.models.catalog import Category, Product, ProductPriceHistory
from app.models.commerce import Order, OrderItem
from app.models.engagement import Review
from app.models.promotions import PriceHistory
from app.models.store import Store, StoreVerification
from app.models.user import User

DEMO_CATEGORIES: tuple[tuple[str, str, str], ...] = (
    ("Kırtasiye ve Kitap", "kirtasiye-ve-kitap", "Defter, kalem, kitap ve ofis malzemeleri"),
    ("Züccaciye ve Ev Eşyası", "zuccaciye-ve-ev-esyasi", "Bakır, seramik, mutfak ve ev gereçleri"),
    ("Tuhafiye ve Tekstil", "tuhafiye-ve-tekstil", "Örgü ipleri, kumaş, dikim ve el işi tekstil"),
    ("Hırdavat ve Nalbur", "hirdavat-ve-nalbur", "El aletleri, tamir malzemeleri ve nalburiye"),
    ("Aktar ve Doğal Ürünler", "aktar-ve-dogal-urunler", "Bitkisel yağlar, baharat, bal ve doğal gıda"),
    ("Butik ve Aksesuar", "butik-ve-aksesuar", "El yapımı çanta, takı ve günlük aksesuarlar"),
    ("Elektronik ve Aksesuar", "elektronik-ve-aksesuar", "Kablo, şarj, kulaklık ve küçük elektronikler"),
    ("Oyuncak ve Hobi", "oyuncak-ve-hobi", "Ahşap oyuncaklar, boyama ve hobi setleri"),
)

DEMO_STORES_SPEC: tuple[dict[str, object], ...] = (
    {
        "email": "esnaf.kirtasiye@pazarist.demo",
        "owner_name": "Kemal Kalemci",
        "name": "Kadıköy Kalem & Defter Evi",
        "slug": "kadikoy-kalem-defter",
        "cat_slug": "kirtasiye-ve-kitap",
        "highlights": ["Dolma Kalem", "Deri Kapaklı Defter", "Suluboya Seti", "Mimar Çizim"],
        "tagline": "Moda'da 28 yıllık çizim, kalem ve özel seri defter durağı",
        "city": "İstanbul",
        "district": "Kadıköy",
        "neighborhood": "Moda",
        "address": "Moda Cad. No: 42/A",
        "days_ago": 680,
        "views": 2480,
        "rating": Decimal("4.85"),
        "reviews": 42,
        "products": [
            ("İtalyan İplik Dikişli Çizgisiz Defter (A5)", "340.00", 14, "vitrin", 2),
            ("Pirinç Gövdeli Dolma Kalem + Şişe Mürekkep", "1450.00", 2, "arka_raf", 4),
            ("24'lü Profesyonel Aquarell Suluboya Seti", "980.00", 6, "vitrin", 10),
            ("Mimarlık Ölçekli Teknik Çizim Cetveli", "290.00", 0, "vitrin", 22),
            ("El Yapımı Eskitme Deri Kalemlik", "620.00", 5, "arka_raf", 5),
            ("Japon Jel Kalem Seti (12 Renk)", "410.00", 18, "vitrin", 3),
            ("Sanatçı Eskiz Bloğu 180gr (50 Yaprak)", "275.00", 9, "vitrin", 1),
            ("Ahşap Masaüstü Kalem Organizeri", "540.00", 2, "arka_raf", 50),
        ],
    },
    {
        "email": "esnaf.zuccaciye@pazarist.demo",
        "owner_name": "Ahmet Bakırcı",
        "name": "Ahmet Usta Bakır & Züccaciye",
        "slug": "ahmet-usta-bakir-zuccaciye",
        "cat_slug": "zuccaciye-ve-ev-esyasi",
        "highlights": ["El Dövmesi Bakır", "Kalaylı Cezve", "Toprak Güveç", "Çaydanlık"],
        "tagline": "35 yıllık el dövmesi bakır ve geleneksel mutfak ustalığı",
        "city": "İstanbul",
        "district": "Fatih",
        "neighborhood": "Süleymaniye",
        "address": "Bakırcılar Çarşısı No: 12",
        "days_ago": 720,
        "views": 3120,
        "rating": Decimal("4.92"),
        "reviews": 58,
        "products": [
            ("El Dövmesi Kalaylı Bakır Cezve (4 Fincan)", "780.00", 7, "arka_raf", 3),
            ("Ağır Tabanlı Bakır Sahan (20 cm)", "1290.00", 3, "vitrin", 6),
            ("İznik Desenli El Boyaması Seramik Kase", "390.00", 12, "vitrin", 8),
            ("Kapaklı Toprak Güveç Tencere (4 Kişilik)", "560.00", 2, "vitrin", 12),
            ("Bakır İşlemeli Türk Kahvesi Sunum Tepsisi", "1150.00", 4, "arka_raf", 5),
            ("Porselen Demlikli Çaydanlık Takımı", "1680.00", 0, "vitrin", 30),
            ("Zeytin Ağacı 3'lü Servis Kaşık Seti", "320.00", 15, "vitrin", 2),
            ("Cam Kapaklı Döküm Sos Tenceresi", "1950.00", 5, "arka_raf", 4),
        ],
    },
    {
        "email": "esnaf.tuhafiye@pazarist.demo",
        "owner_name": "Nevin Örgücü",
        "name": "Nevin Hanım Tuhafiye & Tekstil",
        "slug": "nevin-hanim-tuhafiye",
        "cat_slug": "tuhafiye-ve-tekstil",
        "highlights": ["Merinos Yün İp", "Organik Pamuk", "Nakış Seti", "El Dikimi Şal"],
        "tagline": "Kuzguncuk'ta doğal yün, keten kumaş ve el emeği tuhafiye",
        "city": "İstanbul",
        "district": "Üsküdar",
        "neighborhood": "Kuzguncuk",
        "address": "İcadiye Cad. No: 18",
        "days_ago": 410,
        "views": 1420,
        "rating": Decimal("4.78"),
        "reviews": 27,
        "products": [
            ("%100 Merinos Yün El Örgü İpi (100g)", "215.00", 24, "vitrin", 4),
            ("Bambu Şiş ve Tığ Seti (Keten Çantalı)", "680.00", 5, "arka_raf", 9),
            ("Doğal Keten Masa Örtüsü (160x220)", "1120.00", 2, "vitrin", 18),
            ("Başlangıç Kanaviçe & Nakış Kasnak Seti", "350.00", 11, "vitrin", 2),
            ("El Dokuması Pamuklu Peştamal", "440.00", 0, "vitrin", 7),
            ("Sedef Düğme Koleksiyon Paketi (24 Adet)", "195.00", 16, "arka_raf", 11),
            ("Organik Pamuk Bebek Battaniyesi İpi (3'lü)", "510.00", 8, "vitrin", 5),
            ("Terzi Makası Paslanmaz Çelik (23 cm)", "640.00", 3, "arka_raf", 48),
        ],
    },
    {
        "email": "esnaf.hirdavat@pazarist.demo",
        "owner_name": "Hasan Usta",
        "name": "Hasan Usta Hırdavat & Tamir",
        "slug": "hasan-usta-hirdavat",
        "cat_slug": "hirdavat-ve-nalbur",
        "highlights": ["El Aletleri", "Matkap Ucu", "Kapı Kilidi", "Tamir Malzemesi"],
        "tagline": "Evdeki her tamirat için sağlam el aletleri ve usta tavsiyesi",
        "city": "Ankara",
        "district": "Çankaya",
        "neighborhood": "Kızılay",
        "address": "Selanik Cad. No: 31",
        "days_ago": 520,
        "views": 1890,
        "rating": Decimal("4.72"),
        "reviews": 33,
        "products": [
            ("Krom Vanadyum 12 Parça Kombine Anahtar Seti", "1340.00", 6, "vitrin", 5),
            ("Mıknatıslı Hassas Tornavida Seti (24 Uç)", "490.00", 9, "vitrin", 3),
            ("Pirinç Silindirli Emniyet Kapı Kilidi", "820.00", 2, "arka_raf", 20),
            ("Çift Bileşenli Hızlı Epoksi Yapıştırıcı", "210.00", 19, "vitrin", 6),
            ("Ağır Hizmet Tipi Kurbağacık Anahtar", "610.00", 0, "vitrin", 12),
            ("Şerit Metre 5m Kauçuk Korumalı", "245.00", 14, "vitrin", 4),
            ("Ahşap Saplı Marangoz Çekici (500g)", "430.00", 7, "arka_raf", 8),
            ("Silikon Tabancası + 10 Adet Mum Çubuk", "360.00", 4, "vitrin", 2),
        ],
    },
    {
        "email": "esnaf.aktar@pazarist.demo",
        "owner_name": "Ayşe Zeytinci",
        "name": "Ege Aktar & Doğal Mahalle",
        "slug": "ege-aktar-dogal-mahalle",
        "cat_slug": "aktar-ve-dogal-urunler",
        "highlights": ["Soğuk Sıkım Zeytinyağı", "Çiçek Balı", "Bitki Çayları", "Doğal Sabun"],
        "tagline": "Urla'dan soğuk sıkım zeytinyağı, dağ kekiği ve katkısız ürünler",
        "city": "İzmir",
        "district": "Urla",
        "neighborhood": "İskele",
        "address": "Sanat Sokağı No: 7",
        "days_ago": 340,
        "views": 1760,
        "rating": Decimal("4.94"),
        "reviews": 45,
        "products": [
            ("Erken Hasat Soğuk Sıkım Zeytinyağı (1 L)", "690.00", 18, "vitrin", 1),
            ("Yayla Süzme Çiçek Balı (850g Cam Kavanoz)", "740.00", 10, "vitrin", 4),
            ("Zeytinyağlı Defne El Yapımı Sabun (3'lü)", "285.00", 22, "vitrin", 6),
            ("Kazdağları Dağ Kekiği & Adaçayı Paketi", "220.00", 2, "arka_raf", 9),
            ("Kırma Yeşil Domat Zeytin (1 kg)", "380.00", 11, "vitrin", 3),
            ("Soğuk Sıkım Çörek Otu Yağı (250 ml)", "460.00", 0, "arka_raf", 14),
            ("Ev Yapımı Tarhana (1 kg Keten Torba)", "310.00", 7, "vitrin", 5),
            ("Doğal Balmumundan El Dökümü Mum Çifti", "295.00", 5, "arka_raf", 2),
        ],
    },
    {
        "email": "esnaf.butik@pazarist.demo",
        "owner_name": "Selin Derici",
        "name": "Alsancak Deri & Butik Atölye",
        "slug": "alsancak-deri-butik",
        "cat_slug": "butik-ve-aksesuar",
        "highlights": ["El Dikimi Çanta", "Deri Cüzdan", "Gümüş Yüzük", "İpek Fular"],
        "tagline": "Küçük seri el dikimi bitkisel tabaklanmış deri ve gümüş takılar",
        "city": "İzmir",
        "district": "Konak",
        "neighborhood": "Alsancak",
        "address": "Kıbrıs Şehitleri Cad. No: 88",
        "days_ago": 210,
        "views": 980,
        "rating": Decimal("4.68"),
        "reviews": 18,
        "products": [
            ("El Dikimi Bitkisel Tabaklanmış Deri Kartlık", "580.00", 9, "vitrin", 3),
            ("Omuz Askılı Kanvas & Deri Postacı Çantası", "2150.00", 2, "arka_raf", 7),
            ("925 Ayar Gümüş El İşçiliği İnce Yüzük", "890.00", 5, "vitrin", 11),
            ("Saf İpek El Baskısı Fular (70x70 cm)", "1240.00", 4, "vitrin", 19),
            ("Pirinç Tokalı Hakiki Deri Kemer", "920.00", 0, "vitrin", 25),
            ("El Yapımı Seramik Broş (Kuş Figürlü)", "340.00", 8, "arka_raf", 4),
            ("Minimalist Deri Gözlük Kılıfı", "420.00", 12, "vitrin", 2),
            ("Doğal Taşlı Bakır Bileklik", "470.00", 6, "arka_raf", 8),
        ],
    },
    {
        "email": "esnaf.elektronik@pazarist.demo",
        "owner_name": "Emre Tekin",
        "name": "Beşiktaş Kablo & Aksesuar",
        "slug": "besiktas-kablo-aksesuar",
        "cat_slug": "elektronik-ve-aksesuar",
        "highlights": ["Örgü USB-C Kablo", "Hızlı Şarj", "Laptop Standı", "Kulaklık Pedi"],
        "tagline": "Cihazlarının ömrünü uzatan dayanıklı kablolar ve yedek aksesuarlar",
        "city": "İstanbul",
        "district": "Beşiktaş",
        "neighborhood": "Çarşı",
        "address": "Sinanpaşa Pasajı No: 24",
        "days_ago": 95,
        "views": 640,
        "rating": Decimal("4.55"),
        "reviews": 11,
        "products": [
            ("100W Örgü Tipi USB-C Hızlı Şarj Kablosu (2m)", "380.00", 20, "vitrin", 2),
            ("Katlanabilir Alüminyum Laptop Yükseltici Stand", "940.00", 3, "vitrin", 6),
            ("GaN 65W Çift Çıkışlı Hızlı Şarj Adaptörü", "1190.00", 5, "arka_raf", 10),
            ("Yedek Hafızalı Sünger Kulaklık Pedi Çifti", "320.00", 8, "arka_raf", 4),
            ("10.000 mAh PD Destekli Taşınabilir Şarj", "1350.00", 2, "vitrin", 16),
            ("Manyetik Araç İçi Telefon Tutucu", "410.00", 0, "vitrin", 33),
            ("USB-C 5'li Çoklayıcı Hub (HDMI + SD)", "860.00", 6, "vitrin", 5),
            ("Mekanik Klavye Temizleme Fırça & Tuş Sökücü", "230.00", 15, "arka_raf", 1),
        ],
    },
    {
        "email": "esnaf.oyuncak@pazarist.demo",
        "owner_name": "Zehra Oyuncakçı",
        "name": "Bostanlı Ahşap Oyuncak & Hobi",
        "slug": "bostanli-ahsap-oyuncak",
        "cat_slug": "oyuncak-ve-hobi",
        "highlights": ["Kayın Ahşap Blok", "Su Bazlı Boya", "Origami Seti", "Maket"],
        "tagline": "Pilsiz, doğal kayın ağacından eğitici oyuncaklar ve aile hobi kitleri",
        "city": "İzmir",
        "district": "Karşıyaka",
        "neighborhood": "Bostanlı",
        "address": "Cemal Gürsel Cad. No: 105",
        "days_ago": 14,
        "views": 290,
        "rating": Decimal("4.90"),
        "reviews": 4,
        "products": [
            ("Doğal Kayın 40 Parça Denge & Kule Blokları", "690.00", 10, "vitrin", 2),
            ("Ahşap Hayvan Figürleri Boyama Atölye Kiti", "440.00", 7, "vitrin", 3),
            ("Japon Origami 100 Yapraklı Desenli Kağıt Seti", "280.00", 12, "vitrin", 1),
            ("El Yapımı Kumaş Parmak Kukla Seti (5'li)", "390.00", 2, "arka_raf", 4),
            ("Çocuklar İçin Güvenli Ahşap Tamir Tezgahı", "1850.00", 3, "vitrin", 5),
            ("Su Bazlı 12'li Parmak Boyası Seti", "360.00", 0, "vitrin", 8),
            ("Ahşap Mekanik Yel Değirmeni Maket Seti", "540.00", 6, "arka_raf", 6),
            ("Bez Torbalı Alfabe & Sayı Küpleri", "590.00", 8, "vitrin", 2),
        ],
    },
)


def run_demo_seed() -> None:
    """Demo verisini güvenli ve tekrar çalıştırılabilir (idempotent) biçimde yükler."""
    settings = get_settings()
    if settings.app_env == "production":
        raise RuntimeError(
            "Güvenlik kuralı: `demo_seed` üretim (`APP_ENV=production`) ortamında çalıştırılamaz."
        )

    demo_password = settings.demo_password
    if not demo_password or len(demo_password) < 8:
        raise RuntimeError(
            "DEMO_PASSWORD ortam değişkeni (.env) tanımlı değil veya 8 karakterden kısa. "
            "Lütfen .env dosyasına DEMO_PASSWORD ekleyin."
        )

    engine = build_engine()
    Base.metadata.create_all(bind=engine)
    now = utc_now()
    pw_hash = hash_password(demo_password)

    with Session(bind=engine) as db:
        seed_turkey_locations(db)

        # 1. Admin & Demo Müşteri hesapları
        admin_user = db.scalars(
            select(User).where(User.email == "admin@pazarist.demo")
        ).first()
        if admin_user is None:
            admin_user = User(
                email="admin@pazarist.demo",
                password_hash=pw_hash,
                full_name="Pazarist Yönetici",
                role="admin",
                is_active=True,
            )
            db.add(admin_user)

        customer_1 = db.scalars(
            select(User).where(User.email == "musteri1@pazarist.demo")
        ).first()
        if customer_1 is None:
            customer_1 = User(
                email="musteri1@pazarist.demo",
                password_hash=pw_hash,
                full_name="Zeynep Komşu",
                role="musteri",
                is_active=True,
            )
            db.add(customer_1)

        customer_2 = db.scalars(
            select(User).where(User.email == "musteri2@pazarist.demo")
        ).first()
        if customer_2 is None:
            customer_2 = User(
                email="musteri2@pazarist.demo",
                password_hash=pw_hash,
                full_name="Mert Mahalleli",
                role="musteri",
                is_active=True,
            )
            db.add(customer_2)
        db.flush()

        # 2. Kategoriler
        cat_by_slug: dict[str, Category] = {}
        for idx, (cat_name, cat_slug, cat_desc) in enumerate(DEMO_CATEGORIES, start=1):
            cat = db.scalars(select(Category).where(Category.slug == cat_slug)).first()
            if cat is None:
                cat = Category(
                    name=cat_name,
                    slug=cat_slug,
                    description=cat_desc,
                    display_order=idx,
                    is_active=True,
                )
                db.add(cat)
                db.flush()
            cat_by_slug[cat_slug] = cat

        # 3. 8 Doğrulanmış Mağaza + 64 Ürün + Fiyat Geçmişi + Sipariş/Yorum
        created_stores = 0
        created_products = 0

        for s_idx, spec in enumerate(DEMO_STORES_SPEC, start=1):
            existing_store = db.scalars(
                select(Store).where(Store.slug == str(spec["slug"]))
            ).first()
            if existing_store is not None:
                continue

            owner = db.scalars(
                select(User).where(User.email == str(spec["email"]))
            ).first()
            if owner is None:
                owner = User(
                    email=str(spec["email"]),
                    password_hash=pw_hash,
                    full_name=str(spec["owner_name"]),
                    role="esnaf",
                    is_active=True,
                )
                db.add(owner)
                db.flush()

            cat = cat_by_slug[str(spec["cat_slug"])]
            created_at = now - timedelta(days=int(spec["days_ago"]))  # type: ignore[arg-type]
            store = Store(
                owner_id=owner.id,
                primary_category_id=cat.id,
                sale_highlights=list(spec["highlights"]),  # type: ignore[arg-type]
                name=str(spec["name"]),
                slug=str(spec["slug"]),
                tagline=str(spec["tagline"]),
                description=(
                    f"{spec['name']} — {spec['neighborhood']} mahallesinde yerel ve güvenilir esnaf."
                ),
                phone=f"0212 555 0{s_idx} 0{s_idx}",
                city=str(spec["city"]),
                district=str(spec["district"]),
                neighborhood=str(spec["neighborhood"]),
                address=str(spec["address"]),
                working_hours="Pzt–Cts 09:00–19:30",
                offers_pickup=True,
                offers_local_delivery=(s_idx % 2 == 1),
                verification_status="onaylandi",
                is_published=True,
                average_rating=spec["rating"],  # type: ignore[arg-type]
                review_count=int(spec["reviews"]),  # type: ignore[arg-type]
                view_count=int(spec["views"]),  # type: ignore[arg-type]
                created_at=created_at,
                updated_at=created_at,
            )
            db.add(store)
            db.flush()
            created_stores += 1

            db.add(
                StoreVerification(
                    store_id=store.id,
                    reviewed_by=admin_user.id,
                    status="onaylandi",
                    admin_note="Demo doğrulama onayı",
                    reviewed_at=created_at + timedelta(hours=2),
                    created_at=created_at,
                )
            )

            first_product: Product | None = None
            for p_idx, (p_name, p_price_str, p_stock, p_vis, p_age_days) in enumerate(
                spec["products"], start=1  # type: ignore[arg-type]
            ):
                p_price = Decimal(p_price_str)
                p_updated = now - timedelta(days=int(p_age_days))
                p_slug = f"{spec['slug']}-urun-{p_idx}"
                prod = Product(
                    store_id=store.id,
                    category_id=cat.id,
                    name=p_name,
                    slug=p_slug,
                    description=f"{store.name} güvencesiyle {p_name}.",
                    price=p_price,
                    price_updated_at=p_updated,
                    stock_quantity=int(p_stock),
                    low_stock_threshold=3,
                    visibility_status=str(p_vis),
                    shelf_note="Arka raftan özenle seçildi." if p_vis == "arka_raf" else None,
                    view_count=25 + p_idx * 11,
                    created_at=created_at + timedelta(days=1),
                    updated_at=p_updated,
                )
                db.add(prod)
                db.flush()
                created_products += 1
                if first_product is None:
                    first_product = prod

                # İlk birkaç ürüne gerçekçi fiyat düşüşü/artışı geçmişi ekle
                if p_idx in (1, 2):
                    earlier_price = (p_price * Decimal("1.12")).quantize(Decimal("0.01"))
                    db.add(
                        ProductPriceHistory(
                            product_id=prod.id,
                            old_price=earlier_price,
                            new_price=p_price,
                            changed_at=now - timedelta(days=5),
                        )
                    )
                    db.add(
                        PriceHistory(
                            product_id=prod.id,
                            price=earlier_price,
                            previous_price=None,
                            changed_at=now - timedelta(days=20),
                        )
                    )
                    db.add(
                        PriceHistory(
                            product_id=prod.id,
                            price=p_price,
                            previous_price=earlier_price,
                            changed_at=now - timedelta(days=5),
                        )
                    )

            # Örnek tamamlanmış siparişler (tekrar eden müşteri oranı & karne için)
            if first_product is not None:
                for o_idx, buyer in enumerate((customer_1, customer_1, customer_2), start=1):
                    order_num = f"PZR-DEMO-{store.id}-{o_idx}"
                    order = Order(
                        order_number=order_num,
                        user_id=buyer.id,
                        store_id=store.id,
                        delivery_method="magazadan_teslim",
                        total_amount=first_product.price,
                        status="tamamlandi",
                        created_at=now - timedelta(days=o_idx * 3),
                        updated_at=now - timedelta(days=o_idx * 3),
                    )
                    db.add(order)
                    db.flush()
                    db.add(
                        OrderItem(
                            order_id=order.id,
                            product_id=first_product.id,
                            product_name_snapshot=first_product.name,
                            visibility_snapshot=first_product.visibility_status,
                            unit_price_snapshot=first_product.price,
                            quantity=1,
                            line_total=first_product.price,
                        )
                    )
                    if o_idx == 1:
                        db.add(
                            Review(
                                order_id=order.id,
                                store_id=store.id,
                                user_id=buyer.id,
                                rating=5,
                                comment="Çok ilgili esnaf, ürün anlatıldığı gibi tertemizdi.",
                            )
                        )

        db.commit()
        print(
            f"Demo seed tamamlandı: {created_stores} yeni mağaza, {created_products} yeni ürün eklendi."
        )


if __name__ == "__main__":
    try:
        run_demo_seed()
    except Exception as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        sys.exit(1)
