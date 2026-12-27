"""Sunum için örnek dükkânlar, ürünler, siparişler ve hesaplar (yalnızca geliştirme ortamı).

Kullanım:
    cd backend
    python -m app.db.demo
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import utc_now
from app.db.seed import seed_database
from app.db.session import get_session_factory
from app.models.catalog import Category, Product
from app.models.commerce import Order, OrderItem
from app.models.budget import SavingsGoal, UserBudget
from app.models.community import CollectionItem, CommunityCollection, SuspendedItem
from app.models.demand import DemandRequest, MerchantOffer
from app.models.engagement import ContactMessage, FavoriteStore, Notification, Question, Review
from app.models.promotions import Bundle, BundleItem, Coupon, PriceHistory
from app.models.repair import RepairService
from app.models.smart_filter import WaitlistItem
from app.models.store import Store
from app.models.story import CraftStory
from app.models.user import User
from app.utils.slug import slugify_tr

DEMO_PASSWORD = "Pazarist123"
DEMO_CUSTOMER = "musteri@pazarist.com"
DEMO_MERCHANT = "esnaf@pazarist.com"

MODA = ("İstanbul", "Kadıköy", "Moda")
ALSANCAK = ("İzmir", "Konak", "Alsancak")
KIZILAY = ("Ankara", "Çankaya", "Kızılay")

# (ad, kategori, konum, adres, açılış, kapanış, günler, adrese teslim, slogan, tanıtım, ürünler)
# ürün: (ad, fiyat, stok, raf, açıklama)
STORES = [
    ("Hasan Usta Bakırcılık", "zuccaciye-ve-ev-esyasi", MODA, "Moda Caddesi 42", "09:00", "19:00", "1111110", True,
     "Kırk yıllık çekiç sesi", "Bakır cezve, tepsi ve sahanları dükkânın arkasındaki atölyede elle dövüyoruz. Kalay tazelemek için de uğrayabilirsin.", [
        ("El dövmesi bakır cezve", "450.00", 12, "vitrin", "İki fincanlık, içi kalaylı, ahşap saplı."),
        ("Bakır tepsi 40 cm", "890.00", 5, "vitrin", "Kenarı işlemeli servis tepsisi."),
        ("Bakır sahan", "520.00", 7, "vitrin", "Menemen ve yumurta için kapaklı sahan."),
        ("Eski tip kahve değirmeni", "740.00", 2, "arka_raf", "Pirinç gövdeli, elle çevrilen değirmen."),
        ("Lokumluk", "260.00", 9, "arka_raf", "Kapaklı, küçük boy bakır lokumluk."),
     ]),
    ("Nane Aktar", "aktar-ve-dogal-urunler", MODA, "Moda Bostanı Sokak 7", "08:30", "20:00", "1111111", True,
     "Baharatın tazesi", "Baharatları küçük partiler hâlinde alıp dükkânda öğütüyoruz. Ne pişireceğini söyle, karışımını hazırlayalım.", [
        ("Çiçek balı 850 g", "320.00", 14, "vitrin", "Yayla çiçeklerinden süzme bal."),
        ("Ihlamur 100 g", "95.00", 22, "vitrin", "Gölgede kurutulmuş ihlamur."),
        ("Pul biber 250 g", "85.00", 30, "vitrin", "Orta acı, taze çekim."),
        ("Köfte baharatı 100 g", "60.00", 3, "vitrin", "Dükkânın kendi karışımı."),
     ]),
    ("Defne Kırtasiye", "kirtasiye-ve-kitap", MODA, "Dr. Esat Işık Caddesi 18", "09:30", "19:30", "1111110", False,
     "Kalem kokusu sevenlere", "Defterden dolma kaleme, okul listesinden ikinci el romana kadar her şey üç raf ötede.", [
        ("Çizgili defter A5", "60.00", 40, "vitrin", "96 yaprak, dikişli cilt."),
        ("Dolma kalem", "380.00", 6, "vitrin", "Orta uç, mavi mürekkep hediyeli."),
        ("Suluboya takımı", "210.00", 8, "vitrin", "12 renk, fırçası içinde."),
        ("İkinci el roman seçkisi", "150.00", 1, "arka_raf", "Üç kitaplık sürpriz paket."),
     ]),
    ("Yumak Tuhafiye", "tuhafiye-ve-tekstil", MODA, "Bahariye Caddesi 61", "10:00", "19:00", "1111110", True,
     "İlmek ilmek mahalle", "İplik, düğme, fermuar ve kurdele. Örgüde takılırsan şişini al gel, birlikte çözelim.", [
        ("Merino yün yumak", "140.00", 35, "vitrin", "50 gram, 18 renk seçeneği."),
        ("Bambu örgü şişi", "110.00", 16, "vitrin", "4 mm, 35 cm."),
        ("Ahşap düğme (10 adet)", "45.00", 0, "vitrin", "Zeytin ağacından, 20 mm."),
        ("Dantel örtü", "650.00", 1, "arka_raf", "Elde örülmüş, 60 cm çapında."),
     ]),
    ("Tık Tık Nalbur", "hirdavat-ve-nalbur", MODA, "Sakız Sokak 3", "08:00", "18:30", "1111110", True,
     "Bir vida için bile gel", "Evde bozulan ne varsa bir çözümü vardır. Doğru parçayı birlikte buluruz.", [
        ("Tornavida seti", "275.00", 11, "vitrin", "Altı parça, mıknatıslı uç."),
        ("Su bazlı duvar boyası 2,5 L", "590.00", 9, "vitrin", "Mat beyaz, silinebilir."),
        ("Musluk tamir takımı", "120.00", 18, "vitrin", "Conta, bant ve anahtar bir arada."),
     ]),
    ("Pabuç Butik", "butik-ve-aksesuar", MODA, "Moda Caddesi 88", "11:00", "21:00", "0111111", False,
     "Az ama öz", "Mahalledeki atölyelerin diktiği çanta ve aksesuarları satıyoruz. Her modelden birkaç tane var.", [
        ("Bez omuz çantası", "390.00", 10, "vitrin", "Kalın pamuklu kumaş, iç cepli."),
        ("El yapımı gümüş küpe", "560.00", 4, "vitrin", "925 ayar, minik yaprak."),
        ("Yün atkı", "430.00", 7, "vitrin", "Kiremit rengi, 180 cm."),
     ]),
    ("Kordon Oyuncak", "oyuncak-ve-hobi", ALSANCAK, "Kıbrıs Şehitleri Caddesi 112", "10:00", "20:00", "1111111", True,
     "Pilsiz oyuncakların evi", "Ahşap oyuncaklar, yapbozlar ve maketler. Dükkânda denemek serbest.", [
        ("Ahşap tren seti", "680.00", 6, "vitrin", "24 parça, raylı."),
        ("1000 parça yapboz", "340.00", 9, "vitrin", "İzmir Saat Kulesi çizimi."),
        ("Topaç", "75.00", 25, "vitrin", "Kiraz ağacından, ipli."),
     ]),
    ("Devre Elektronik", "elektronik-ve-aksesuar", KIZILAY, "İzmir Caddesi 24", "09:00", "19:00", "1111110", True,
     "Atma, tamir et", "Kablo, adaptör ve yedek parça. Bozulan cihazını getir, önce tamirini deneyelim.", [
        ("USB-C hızlı şarj adaptörü", "420.00", 15, "vitrin", "30 W, iki yıl garantili."),
        ("Masa lambası", "510.00", 5, "vitrin", "Üç kademeli LED."),
        ("Örgülü şarj kablosu 2 m", "160.00", 28, "vitrin", "Kopmaya dayanıklı."),
     ]),
]
OWNERS = ["Hasan Demir", "Nane Yıldız", "Defne Aksoy", "Sevgi Kurt", "Rıza Çelik", "Ece Tunç", "Murat Ege", "Oya Şahin"]
CUSTOMERS = ["Ayşe Kaya", "Can Yılmaz", "Zeynep Arslan", "Emre Doğan"]
REVIEWS = [
    (5, "Cezve harika, kahvenin köpüğü bile değişti."),
    (5, "Çok ilgiliydi, aradığımı hemen buldu."),
    (4, "Ürün güzel, paket biraz daha özenli olabilirdi."),
    (5, "Mahallede böyle bir dükkân olması büyük şans."),
    (4, "Tarif ettiği gibi çıktı, yine gelirim."),
    (5, "Teslim almaya gittim, çay bile ikram etti."),
]


def seed_demo(db: Session) -> bool:
    """Örnek içeriği bir kez ekler; daha önce eklendiyse hiçbir şeye dokunmaz."""
    if get_settings().app_env == "production":
        raise RuntimeError("Örnek veriler canlı ortama yüklenemez: parolaları herkes bilir.")
    if db.scalar(select(User.id).where(User.email.in_((DEMO_CUSTOMER, DEMO_MERCHANT)))) is not None:
        return False

    seed_database(db)
    now = utc_now()
    joined = now - timedelta(days=60)
    password_hash = hash_password(DEMO_PASSWORD)

    def user(email: str, name: str, role: str) -> User:
        row = User(email=email, password_hash=password_hash, full_name=name, role=role, terms_accepted_at=joined, created_at=joined)
        db.add(row)
        return row

    customers = [
        user(DEMO_CUSTOMER if i == 0 else f"musteri{i + 1}@pazarist.com", name, "musteri")
        for i, name in enumerate(CUSTOMERS)
    ]
    owners = [
        user(DEMO_MERCHANT if i == 0 else f"esnaf{i + 1}@pazarist.com", name, "esnaf")
        for i, name in enumerate(OWNERS)
    ]
    applicant = user("basvuru@pazarist.com", "Selin Koç", "esnaf")
    db.flush()

    categories = {slug: cid for slug, cid in db.execute(select(Category.slug, Category.id))}
    stores, shelves = _add_stores(db, owners, categories, now)
    ayse = customers[0]
    _add_orders(db, customers, stores, shelves, now)
    _add_extras(db, customers, stores, shelves, categories, now)
    _add_neighborhood(db, customers, stores, shelves, categories, now)

    # Yöneticinin onaylayacağı bir başvuru
    city, district, neighborhood = MODA
    db.add(
        Store(
            owner_id=applicant.id, name="Selin Seramik", slug=_free_slug(db, "Selin Seramik"),
            tagline="Çamurdan sofraya", description="Elde şekillendirilen kupa, tabak ve saksılar.",
            city=city, district=district, neighborhood=neighborhood, address="Mühürdar Caddesi 30",
            primary_category_id=categories["zuccaciye-ve-ev-esyasi"],
            opens_at="10:00", closes_at="18:00", open_days="1111110",
        )
    )
    db.add(
        ContactMessage(
            full_name="Burak Şen", email="burak@ornek.com",
            message="Merhaba, Bostanlı'da bir fırınım var. Kategoriler arasında fırın göremedim, eklenebilir mi?",
        )
    )
    db.add(
        Notification(
            user_id=ayse.id, notification_type="sistem", title="Pazarist'e hoş geldin",
            message="Mahalle sokağını gez, beğendiğin dükkânları favorilerine ekle.", target_url="./sokak.html",
        )
    )
    db.commit()
    return True


def _free_slug(db: Session, name: str) -> str:
    base = slugify_tr(name)
    slug, n = base, 2
    while db.scalar(select(Store.id).where(Store.slug == slug)) is not None:
        slug, n = f"{base}-{n}", n + 1
    return slug


def _add_stores(
    db: Session, owners: list[User], categories: dict[str, int], now: datetime
) -> tuple[list[Store], list[list[Product]]]:
    stores: list[Store] = []
    shelves: list[list[Product]] = []
    for i, (owner, row) in enumerate(zip(owners, STORES, strict=True)):
        name, category, (city, district, neighborhood), address, opens, closes, days, delivers, tagline, about, goods = row
        store = Store(
            owner_id=owner.id, name=name, slug=_free_slug(db, name), tagline=tagline, description=about,
            city=city, district=district, neighborhood=neighborhood, address=address,
            primary_category_id=categories[category], sale_highlights=[g[0] for g in goods[:3]], opens_at=opens, closes_at=closes, open_days=days,
            offers_pickup=True, offers_local_delivery=delivers,
            verification_status="onaylandi", is_published=True, view_count=180 - i * 17,
            created_at=now - timedelta(days=58 - i),
        )
        db.add(store)
        db.flush()
        shelf = [
            Product(
                store_id=store.id, category_id=categories[category], name=title, slug=slugify_tr(title),
                description=text, price=Decimal(price), stock_quantity=stock, visibility_status=place,
                shelf_note="Depodan çıktı" if place == "arka_raf" else None,
                # Dükkânlar sırayla ürün eklemiş gibi: yeni ürünler tek dükkândan görünmez
                created_at=now - timedelta(days=20 + n * 5, hours=i), price_updated_at=now - timedelta(days=3 + n * 4),
                is_suspendable=n < 2 and place == "vitrin",
            )
            for n, (title, price, stock, place, text) in enumerate(goods)
        ]
        db.add_all(shelf)
        stores.append(store)
        shelves.append(shelf)
    db.flush()
    return stores, shelves


def _add_orders(
    db: Session, customers: list[User], stores: list[Store], shelves: list[list[Product]], now: datetime
) -> None:
    # (müşteri, dükkân, kaç gün önce, durum, [(ürün sırası, adet)])
    plan = [
        (0, 0, 13, "tamamlandi", [(0, 1)]), (1, 0, 11, "tamamlandi", [(1, 1)]),
        (2, 0, 9, "tamamlandi", [(0, 2)]), (3, 0, 7, "tamamlandi", [(2, 1), (4, 1)]),
        (1, 0, 5, "tamamlandi", [(0, 1)]), (2, 0, 4, "tamamlandi", [(4, 2)]),
        (3, 0, 2, "tamamlandi", [(0, 1), (2, 1)]), (1, 0, 1, "hazirlaniyor", [(1, 1)]),
        (0, 0, 0, "beklemede", [(2, 1)]), (2, 0, 0, "beklemede", [(0, 1)]),
        (0, 1, 6, "tamamlandi", [(0, 1), (1, 2)]), (3, 1, 3, "tamamlandi", [(2, 1)]),
        (0, 2, 1, "teslime_hazir", [(0, 3)]), (1, 2, 8, "tamamlandi", [(1, 1)]),
        (2, 3, 6, "tamamlandi", [(0, 4)]), (3, 5, 5, "tamamlandi", [(0, 1)]),
        (1, 6, 10, "tamamlandi", [(0, 1)]), (2, 7, 4, "tamamlandi", [(0, 1)]),
    ]
    ratings: dict[int, list[int]] = {}
    for n, (who, where, days_ago, state, lines) in enumerate(plan):
        store = stores[where]
        placed = now - timedelta(days=days_ago, minutes=17 * (n % 5) + 5)
        items = [
            OrderItem(
                product_id=(p := shelves[where][index]).id, product_name_snapshot=p.name,
                visibility_snapshot=p.visibility_status, unit_price_snapshot=p.price, quantity=qty,
                line_total=p.price * qty,
            )
            for index, qty in lines
        ]
        order = Order(
            order_number=f"PZR-ORNEK-{n + 1:04d}", user_id=customers[who].id, store_id=store.id,
            delivery_method="magazadan_teslim", pickup_code=f"PZR-{4100 + n * 37}",
            payment_method="kart" if n % 3 == 0 else "nakit",
            total_amount=sum((item.line_total for item in items), Decimal("0.00")),
            subtotal_amount=sum((item.line_total for item in items), Decimal("0.00")),
            status=state, items=items, created_at=placed, updated_at=placed,
        )
        db.add(order)
        db.flush()
        # İlk siparişin değerlendirmesi boş kalır: sunumda canlı yorum yazılabilsin
        if state == "tamamlandi" and n != 0:
            rating, comment = REVIEWS[n % len(REVIEWS)] if where == 0 else REVIEWS[1 + n % (len(REVIEWS) - 1)]
            db.add(
                Review(
                    order_id=order.id, store_id=store.id, user_id=order.user_id, rating=rating,
                    comment=comment, created_at=placed + timedelta(hours=6),
                )
            )
            ratings.setdefault(where, []).append(rating)
    for where, values in ratings.items():
        stores[where].review_count = len(values)
        stores[where].average_rating = (Decimal(sum(values)) / len(values)).quantize(Decimal("0.01"))


def _add_extras(
    db: Session, customers: list[User], stores: list[Store], shelves: list[list[Product]],
    categories: dict[str, int], now: datetime,
) -> None:
    ayse, can, zeynep, emre = customers
    for customer, where in ((ayse, 0), (ayse, 1), (can, 0), (zeynep, 0), (emre, 3), (zeynep, 2)):
        db.add(FavoriteStore(user_id=customer.id, store_id=stores[where].id))

    cezve = shelves[0][0]
    db.add_all([
        Question(
            product_id=cezve.id, store_id=stores[0].id, user_id=can.id, status="yanitlandi", is_public=True,
            question_text="İndüksiyonlu ocakta kullanılıyor mu?",
            answer_text="Tek başına çalışmaz, altına küçük bir indüksiyon plakası koyman gerekir. Dükkânda var.",
            answered_at=now - timedelta(days=2), created_at=now - timedelta(days=3),
        ),
        Question(
            product_id=cezve.id, store_id=stores[0].id, user_id=zeynep.id,
            question_text="Üzerine isim yazdırabilir miyim?", created_at=now - timedelta(hours=5),
        ),
    ])

    # Kumbara: vazgeçilen iki ürün, bir bekleyen ve bir hedef
    for product, days in ((shelves[5][1], 6), (shelves[7][1], 2)):
        db.add(
            WaitlistItem(
                user_id=ayse.id, product_id=product.id, initial_price=product.price, status="vazgecildi",
                created_at=now - timedelta(days=days + 3), unlock_at=now - timedelta(days=days),
                decided_at=now - timedelta(days=days),
            )
        )
    db.add(
        WaitlistItem(
            user_id=ayse.id, product_id=shelves[2][1].id, initial_price=shelves[2][1].price,
            created_at=now - timedelta(hours=20), unlock_at=now + timedelta(hours=52),
        )
    )
    db.add(SavingsGoal(user_id=ayse.id, title="Bisiklet", target_amount=Decimal("4000.00")))

    city, district, neighborhood = MODA
    place = {"city": city, "district": district, "neighborhood": neighborhood}
    asked = DemandRequest(
        user_id=ayse.id, category_id=categories["zuccaciye-ve-ev-esyasi"], title="Pirinç kahve değirmeni",
        description="Babaannemdeki gibi elle çevrilen, eski tip olsun.", max_budget=Decimal("800.00"),
        created_at=now - timedelta(hours=9), expires_at=now + timedelta(hours=60), **place,
    )
    db.add_all([
        asked,
        DemandRequest(
            user_id=can.id, category_id=categories["tuhafiye-ve-tekstil"], title="Lacivert palto düğmesi",
            description="Dört delikli, 25 mm, altı tane lazım.", created_at=now - timedelta(hours=4), expires_at=now + timedelta(hours=60), **place,
        ),
        DemandRequest(
            user_id=emre.id, category_id=categories["hirdavat-ve-nalbur"], title="Eski kapı kolu yedeği",
            max_budget=Decimal("300.00"), created_at=now - timedelta(days=1), expires_at=now + timedelta(hours=60), **place,
        ),
    ])
    db.flush()
    db.add(
        MerchantOffer(
            demand_id=asked.id, store_id=stores[0].id, offered_price=Decimal("740.00"), pickup_ready_minutes=30,
            note="Elimde iki tane var, cumartesiye kadar ayırırım.",
        )
    )



def _add_neighborhood(
    db: Session, customers: list[User], stores: list[Store], shelves: list[list[Product]],
    categories: dict[str, int], now: datetime,
) -> None:
    """Faz 12-20 bölümleri boş görünmesin: tamir, askıda ürün, usta hikâyesi, kupon, paket, seçki."""
    ayse, can, zeynep, _emre = customers
    for where, category, title, low, high, days, text in (
        (0, "zuccaciye-ve-ev-esyasi", "Bakır kalaylama", "150", "400", 3, "Cezve, tencere ve tepsilerin kalayını yeniliyoruz."),
        (4, "hirdavat-ve-nalbur", "Musluk ve batarya tamiri", "200", "450", 1, "Damlatan musluğu değiştirmeden önce contasına bakalım."),
        (7, "elektronik-ve-aksesuar", "Küçük ev aleti tamiri", "250", "900", 4, "Su ısıtıcısı, tost makinesi, lamba. Önce arızayı bulur, fiyatı söyleriz."),
        (3, "tuhafiye-ve-tekstil", "Fermuar ve astar değişimi", "120", "350", 2, "Mont, çanta ve pantolon fermuarı."),
    ):
        db.add(
            RepairService(
                store_id=stores[where].id, category_id=categories[category], title=title, description=text,
                estimated_min_price=Decimal(low), estimated_max_price=Decimal(high), turnaround_days=days,
            )
        )
    for where, index, title, years, text, tip in (
        (0, 0, "Bir cezve, dört yüz çekiç", 40, "Bakırı ustamdan öğrendim. Her cezve önce düz bir levhadır; çekiç vurdukça sertleşir, sertleştikçe sesi değişir. O ses oturunca bilirim ki olmuş.", "Bulaşık makinesine koyma, limon ve tuzla ov."),
        (3, 0, "Rafta on sekiz renk", 22, "Annemin dükkânıydı. Yumakları hâlâ onun dizdiği sırayla koyuyorum, müşteri rengi eliyle bulsun diye.", "Merinosu soğuk suda, sıkmadan yıka."),
        (6, 2, "Kiraz ağacından topaç", 15, "Budanan dalları topluyorum. Her topacın damarı farklı, o yüzden ikisi aynı dönmez.", "Kuru bezle sil, güneşte bırakma."),
    ):
        db.add(
            CraftStory(
                store_id=stores[where].id, product_id=shelves[where][index].id, title=title, story_text=text,
                care_tip=tip, years_of_craft=years, is_published=True,
            )
        )
    for where, index, donor, count, hidden in ((1, 1, can, 3, True), (2, 0, zeynep, 5, False), (3, 0, can, 2, True)):
        db.add(
            SuspendedItem(
                store_id=stores[where].id, product_id=shelves[where][index].id, donor_user_id=donor.id,
                is_anonymous=hidden, quantity_total=count, quantity_remaining=count,
            )
        )
    db.add(
        Coupon(
            store_id=stores[0].id, code="KOMSU10", title="Komşuya yüzde 10", discount_type="yuzde",
            discount_value=Decimal("10.00"), min_cart_amount=Decimal("300.00"), per_user_limit=1,
            starts_at=now - timedelta(days=1), expires_at=now + timedelta(days=90),
        )
    )
    db.add(
        Bundle(
            store_id=stores[0].id, title="Kahve köşesi", description="Cezve ve lokumluk bir arada.",
            bundle_price=Decimal("620.00"),
            items=[BundleItem(product_id=shelves[0][0].id), BundleItem(product_id=shelves[0][4].id)],
        )
    )
    # Gerçek indirim örneği: fiyat geçmişi son 30 günde düşüşü gösterir
    tray = shelves[0][1]
    for shelf in shelves:
        for product in shelf:
            first_price = Decimal("990.00") if product is tray else product.price
            db.add(PriceHistory(product_id=product.id, price=first_price, changed_at=product.created_at))
    db.add(
        PriceHistory(
            product_id=tray.id, price=tray.price, previous_price=Decimal("990.00"), changed_at=now - timedelta(days=3)
        )
    )
    local = now + timedelta(hours=3)
    db.add(UserBudget(user_id=ayse.id, year_month=f"{local:%Y-%m}", monthly_limit=Decimal("3000.00")))

    editor = db.scalar(select(User.id).where(User.role == "admin").order_by(User.id))
    if editor is not None:
        db.add(
            CommunityCollection(
                title="Kış akşamı seçkisi", slug="kis-aksami-seckisi", created_by_admin_id=editor,
                description="Ihlamur, yün ve bakır: evde geçen akşamlar için mahalleden seçtiklerimiz.",
                items=[
                    CollectionItem(product_id=shelves[w][n].id, editor_note=note, display_order=order)
                    for order, (w, n, note) in enumerate(
                        ((1, 1, "Gölgede kurutulmuş"), (3, 0, "Bir atkıya iki yumak yeter"), (0, 0, "Köpüğü bol olur"))
                    )
                ],
            )
        )


def main() -> None:
    with get_session_factory()() as db:
        added = seed_demo(db)
        total = db.scalar(select(func.count(Store.id)))
    print("Örnek veriler eklendi." if added else "Örnek veriler zaten var.", f"Dükkân sayısı: {total}")


if __name__ == "__main__":
    main()
