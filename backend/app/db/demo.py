"""Sunum için örnek dükkânlar, ürünler, siparişler ve hesaplar (yerel deneme ve sunum).

Kullanım:
    cd backend
    python -m app.db.demo            (yerel deneme)
    python -m app.db.demo --canli    (canlı sunucu: rastgele parola)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
import secrets
import sys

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
    ("Koza Tuhafiye", "tuhafiye-ve-tekstil", ("Bursa", "Osmangazi", "Çekirge"), "Çekirge Caddesi 54", "09:30", "19:00", "1111110", True,
     "İpeğin memleketinden", "İpek iplik, eşarp ve nakış malzemesi. Renk tutturmak istersen kumaşını yanında getir.", [
        ("İpek nakış ipliği", "85.00", 40, "vitrin", "8 metre, 60 renk seçeneği."),
        ("İpek eşarp", "980.00", 6, "vitrin", "90 x 90 cm, elde kıvrılmış kenar."),
        ("Nakış kasnağı", "120.00", 13, "vitrin", "Kayın ağacı, 20 cm."),
     ]),
    ("Portakal Oyuncak", "oyuncak-ve-hobi", ("Antalya", "Muratpaşa", "Kılınçarslan"), "Hesapçı Sokak 19", "10:00", "21:00", "1111111", False,
     "Oyun hiç bitmesin", "Kutu oyunları, uçurtma ve boyama setleri. Cumartesileri dükkânın önünde oyun masası kuruyoruz.", [
        ("Mangala", "360.00", 8, "vitrin", "Ceviz görünümlü, taşları içinde."),
        ("Uçurtma", "190.00", 15, "vitrin", "Bez gövdeli, 100 metre ipli."),
        ("Ahşap boyama seti", "240.00", 10, "vitrin", "Altı figür, 12 renk boya."),
     ]),
    ("Yayla Kitabevi", "kirtasiye-ve-kitap", ("Trabzon", "Ortahisar", "Kemerkaya"), "Kahramanmaraş Caddesi 37", "09:00", "20:00", "1111110", True,
     "Yağmurlu günlerin durağı", "Karadeniz üzerine kitaplar, defterler ve harita. Aradığın baskı yoksa senin için soruştururuz.", [
        ("Karadeniz gezi defteri", "130.00", 20, "vitrin", "Kraft kapak, 120 yaprak."),
        ("Çocuk masalları seçkisi", "175.00", 9, "vitrin", "Resimli, sert kapak."),
        ("Eski Trabzon kartpostalları", "90.00", 4, "arka_raf", "On adet, tıpkıbasım."),
     ]),
    ("Beyaz Taş", "butik-ve-aksesuar", ("Eskişehir", "Odunpazarı", "Paşa"), "Türkmen Hoca Sokak 11", "10:00", "19:00", "0111111", True,
     "Lületaşından takılar", "Lületaşını atölyede ıslakken oyuyor, kuruyunca parlatıyoruz. Her parça elde yapıldığı için tek.", [
        ("Lületaşı kolye", "480.00", 7, "vitrin", "Gümüş zincirli, damla biçimli."),
        ("Lületaşı küpe", "340.00", 9, "vitrin", "Hafif, günlük kullanıma uygun."),
        ("Lületaşı tespih", "890.00", 2, "arka_raf", "33 taneli, elde tornalanmış."),
     ]),
    ("Volt Tamir", "elektronik-ve-aksesuar", ("Konya", "Selçuklu", "Nişantaş"), "Nişantaş Sokak 8", "09:00", "19:30", "1111110", True,
     "Küçük parça, uzun ömür", "Pil, kumanda, kulaklık ve küçük ev aletlerinin yedek parçası. Bozulanı atmadan önce bir uğra.", [
        ("Kablolu kulaklık", "290.00", 18, "vitrin", "Mikrofonlu, örgü kablolu."),
        ("Şarjlı pil (4 adet)", "320.00", 21, "vitrin", "AA boy, 2000 mAh."),
        ("Masa radyosu", "760.00", 3, "arka_raf", "FM, pille ve fişle çalışır."),
     ]),
    ("Telkâri Dilek", "butik-ve-aksesuar", ("Mardin", "Artuklu", "Ulucami"), "1. Cadde 126", "09:30", "19:30", "1111111", True,
     "Gümüşü ip gibi örenler", "Telkâri yüzük, kolye ve bileklikleri tezgâhta kendimiz örüyoruz. Ölçüne göre yapmak bir hafta sürer.", [
        ("Telkâri kolye", "1250.00", 4, "vitrin", "925 ayar gümüş, elde örülmüş."),
        ("Telkâri bileklik", "980.00", 5, "vitrin", "Ayarlanabilir kilitli."),
        ("Telkâri yüzük", "640.00", 8, "vitrin", "Ölçüne göre büyütülür."),
     ]),
    ("Sur Hırdavat", "hirdavat-ve-nalbur", ("Diyarbakır", "Sur", "Cami Kebir"), "Gazi Caddesi 73", "08:00", "18:30", "1111110", False,
     "Ustaların uğradığı yer", "El aleti, menteşe, kilit ve boya. Yaptığın işi anlat, doğru malzemeyi birlikte seçelim.", [
        ("Dövme demir kapı kolu", "350.00", 9, "vitrin", "Siyah, vidaları içinde."),
        ("Çekiç", "230.00", 14, "vitrin", "500 gram, ahşap saplı."),
        ("Şerit metre 5 m", "110.00", 26, "vitrin", "Kilitli, kemer klipsli."),
     ]),
    ("Bostanlı Kitabevi", "kirtasiye-ve-kitap", ("İzmir", "Karşıyaka", "Bostanlı"), "Cemal Gürsel Caddesi 210", "10:00", "21:00", "1111111", True,
     "Kahveni al, rafı karıştır", "Yeni ve ikinci el kitap, dergi, defter. Okuduğun kitabı getir, yenisinden düşelim.", [
        ("Ciltli not defteri", "165.00", 17, "vitrin", "Lastikli, 160 yaprak."),
        ("Kitap ayracı seti", "70.00", 33, "vitrin", "Beş farklı desen."),
        ("İkinci el polisiye paketi", "180.00", 2, "arka_raf", "Üç kitap, temiz durumda."),
     ]),
    ("Boğaz Seramik", "zuccaciye-ve-ev-esyasi", ("Çanakkale", "Merkez", "Kemalpaşa"), "Çarşı Caddesi 28", "09:30", "19:00", "1111110", True,
     "Çamurdan sofraya", "Geleneksel Çanakkale seramiğinden kâse, sürahi ve tabak. Hepsi dükkânın fırınından çıkıyor.", [
        ("Seramik kâse", "280.00", 16, "vitrin", "El boyaması, 14 cm."),
        ("Seramik sürahi", "620.00", 5, "vitrin", "1 litre, sırlı."),
        ("Servis tabağı", "450.00", 7, "vitrin", "28 cm, mavi çiçekli."),
     ]),
    ("Antep Baharat", "aktar-ve-dogal-urunler", ("Gaziantep", "Şahinbey", "Bey"), "Eski Saray Caddesi 45", "08:30", "19:30", "1111110", True,
     "Güneşte kuruyan lezzet", "Kurutmalık, salça ve baharat. Hepsini Antep köylerinden, tanıdığımız üreticiden alıyoruz.", [
        ("Antep fıstığı 250 g", "390.00", 24, "vitrin", "Kavrulmuş, az tuzlu."),
        ("Biber salçası 700 g", "210.00", 19, "vitrin", "Güneşte kurutulmuş, orta acı."),
        ("Kurutmalık patlıcan", "150.00", 12, "vitrin", "50 adet, ipe dizili."),
     ]),
]
OWNERS = ["Hasan Demir", "Nane Yıldız", "Defne Aksoy", "Sevgi Kurt", "Rıza Çelik", "Ece Tunç", "Murat Ege", "Oya Şahin",
          "İpek Uysal", "Kerem Aydın", "Temel Uzun", "Gül Sezer", "Halil Koçak", "Dilek Aslan", "Baran Toprak",
          "Nehir Özkan", "Suna Er", "Mehmet Polat"]
CUSTOMERS = ["Ayşe Kaya", "Can Yılmaz", "Zeynep Arslan", "Emre Doğan"]

# (müşteri, dükkân, kaç gün önce, durum, [(ürün sırası, adet)])
ORDERS = [
    (0, 0, 13, "tamamlandi", [(0, 1)]), (1, 0, 11, "tamamlandi", [(1, 1)]),
    (2, 0, 9, "tamamlandi", [(0, 2)]), (3, 0, 7, "tamamlandi", [(2, 1), (4, 1)]),
    (1, 0, 5, "tamamlandi", [(0, 1)]), (2, 0, 4, "tamamlandi", [(4, 2)]),
    (3, 0, 2, "tamamlandi", [(0, 1), (2, 1)]), (1, 0, 1, "hazirlaniyor", [(1, 1)]),
    (0, 0, 0, "beklemede", [(2, 1)]), (2, 0, 0, "beklemede", [(0, 1)]),
    (0, 1, 6, "tamamlandi", [(0, 1), (1, 2)]), (3, 1, 3, "tamamlandi", [(2, 1)]),
    (0, 2, 1, "teslime_hazir", [(0, 3)]), (1, 2, 8, "tamamlandi", [(1, 1)]),
    (2, 3, 6, "tamamlandi", [(0, 4)]), (3, 5, 5, "tamamlandi", [(0, 1)]),
    (1, 6, 10, "tamamlandi", [(0, 1)]), (2, 7, 4, "tamamlandi", [(0, 1)]),
    (1, 8, 9, "tamamlandi", [(0, 3)]), (2, 9, 12, "tamamlandi", [(0, 1)]),
    (3, 10, 7, "tamamlandi", [(0, 1)]), (2, 11, 15, "tamamlandi", [(1, 1)]),
    (1, 12, 6, "tamamlandi", [(1, 2)]), (3, 13, 14, "tamamlandi", [(0, 1)]),
    (1, 13, 8, "tamamlandi", [(2, 1)]), (3, 14, 5, "tamamlandi", [(1, 1)]),
    (2, 15, 3, "tamamlandi", [(0, 1), (1, 2)]), (1, 16, 11, "tamamlandi", [(0, 2)]),
    (2, 17, 4, "tamamlandi", [(0, 1)]), (3, 17, 2, "tamamlandi", [(1, 2)]),
]

REVIEWS = [
    (5, "Cezve harika, kahvenin köpüğü bile değişti."),
    (5, "Çok ilgiliydi, aradığımı hemen buldu."),
    (4, "Ürün güzel, paket biraz daha özenli olabilirdi."),
    (5, "Mahallede böyle bir dükkân olması büyük şans."),
    (4, "Tarif ettiği gibi çıktı, yine gelirim."),
    (5, "Teslim almaya gittim, çay bile ikram etti."),
]


def seed_demo(db: Session, *, password: str = DEMO_PASSWORD) -> bool:
    """Örnek içeriği bir kez ekler; daha önce eklendiyse yalnızca sonradan yazılan örnek dükkânları tamamlar."""
    if get_settings().app_env == "production" and password == DEMO_PASSWORD:
        raise RuntimeError("Canlıda örnek hesaplar herkesin bildiği parolayla açılamaz: --canli ile çalıştır.")
    now = utc_now()
    if db.scalar(select(User.id).where(User.email.in_((DEMO_CUSTOMER, DEMO_MERCHANT)))) is not None:
        # `or` kullanılmaz: ikinci iş, ilki bir şey eklese de çalışmalı
        changes = [_add_later_stores(db, now, password), _add_store_life(db, now), _refresh_demands(db, now)]
        return any(changes[:2])

    seed_database(db)
    joined = now - timedelta(days=60)
    password_hash = hash_password(password)

    def user(email: str, name: str, role: str) -> User:
        row = User(email=email, password_hash=password_hash, full_name=name, role=role, terms_accepted_at=joined, created_at=joined)
        db.add(row)
        return row

    customers = [
        user(_customer_email(i), name, "musteri")
        for i, name in enumerate(CUSTOMERS)
    ]
    owners = [
        user(_owner_email(i), name, "esnaf")
        for i, name in enumerate(OWNERS)
    ]
    applicant = user("basvuru@pazarist.com", "Selin Koç", "esnaf")
    db.flush()

    categories = {slug: cid for slug, cid in db.execute(select(Category.slug, Category.id))}
    stores, shelves = _add_stores(db, dict(enumerate(owners)), categories, now)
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
    _add_store_life(db, now)
    return True


def _customer_email(index: int) -> str:
    return DEMO_CUSTOMER if index == 0 else f"musteri{index + 1}@pazarist.com"


def _owner_email(index: int) -> str:
    return DEMO_MERCHANT if index == 0 else f"esnaf{index + 1}@pazarist.com"


def _demo_customers(users: dict[str, User]) -> list[User]:
    """Örnek müşteriler sırasıyla; hesabı silinmiş olanın yerine kalanlardan biri geçer."""
    found = [users.get(_customer_email(i)) for i in range(len(CUSTOMERS))]
    spare = next((user for user in found if user is not None), None)
    return [user or spare for user in found] if spare is not None else []


def _add_later_stores(db: Session, now: datetime, password: str) -> bool:
    """Veritabanı eski bir sürümle hazırlandıysa listeye sonradan giren dükkânları ekler."""
    known = {
        user.email: user
        for user in db.scalars(select(User).where(User.email.like("%@pazarist.com")))
    }
    customers = _demo_customers(known)
    missing = [i for i in range(len(OWNERS)) if _owner_email(i) not in known]
    if not missing or not customers:
        return False
    joined = now - timedelta(days=60)
    password_hash = hash_password(password)
    owners = {
        i: User(
            email=_owner_email(i), password_hash=password_hash, full_name=OWNERS[i], role="esnaf",
            terms_accepted_at=joined, created_at=joined,
        )
        for i in missing
    }
    db.add_all(owners.values())
    db.flush()
    categories = {slug: cid for slug, cid in db.execute(select(Category.slug, Category.id))}
    stores, shelves = _add_stores(db, owners, categories, now)
    _add_orders(db, customers, stores, shelves, now)
    db.add_all(
        PriceHistory(product_id=product.id, price=product.price, changed_at=product.created_at)
        for shelf in shelves.values()
        for product in shelf
    )
    db.commit()
    return True


# Diğer illerdeki dükkânların tamir işleri, hikâyeleri, askıdaki ürünleri ve soruları (ürün adıyla bağlanır)
LATER_REPAIRS = [
    (8, "tuhafiye-ve-tekstil", "Kumaş ve nakış onarımı", "180", "500", 4, "Sökülen nakışı ve yırtılan ipeği aynı renkle örüyoruz."),
    (11, "butik-ve-aksesuar", "Takı temizliği ve kilit değişimi", "100", "300", 2, "Kararan gümüşü parlatır, kopan zinciri ekleriz."),
    (12, "elektronik-ve-aksesuar", "Radyo ve kulaklık tamiri", "150", "600", 3, "Önce ücretsiz bakarız, değmezse söyleriz."),
    (14, "hirdavat-ve-nalbur", "Kilit ve menteşe tamiri", "120", "400", 1, "Zorlanan kilidi yağlar, gerekirse göbeğini değiştiririz."),
    (16, "zuccaciye-ve-ev-esyasi", "Kırık seramik yapıştırma", "150", "450", 5, "Parçaları topla getir, izi görünmeyecek kadar ince birleştiririz."),
]
LATER_STORIES = [
    (8, "İpek nakış ipliği", "Kozadan ipliğe", 26, "Bursa'da çocukken kozaların kaynayan suda çözülüşünü izlerdim. İpliği hâlâ aynı ustadan alıyorum, rengini ışığa tutup seçiyorum.", "Işıkta solmasın, kapalı kutuda sakla."),
    (11, "Lületaşı kolye", "Islakken yumuşak, kuruyunca taş", 18, "Lületaşı topraktan ıslak çıkar, sabun gibi oyulur. Acele edersen çatlar. Bir kolye üç gün gölgede bekler.", "Parfümden uzak tut, kuru bezle sil."),
    (13, "Telkâri kolye", "Gümüşü ip gibi örmek", 31, "Dedemden kalan tezgâhta teli saç inceliğine çekiyoruz. Bir çiçeğin yaprağı on beş dakika, bütün kolye iki gün sürer.", "Kararırsa karbonatlı suyla ov."),
    (16, "Seramik kâse", "Çamur acele sevmez", 22, "Çark dönerken elini bir an kaçırırsan kâse yamulur. Yamulanları atmam, dükkânda çay içtiğim kâseler onlardır.", "Mikrodalgaya koyma, elde yıka."),
    (17, "Kurutmalık patlıcan", "Ağustosta kurur, kışın pişer", 35, "Patlıcanı ağustos güneşinde ipe diziyoruz. Üç gün rüzgâr alırsa rengi kararmaz, kışın dolması mis gibi olur.", "Bez torbada, serin yerde sakla."),
]
LATER_SUSPENDED = [(10, "Çocuk masalları seçkisi", 1, 4, False), (17, "Biber salçası 700 g", 2, 3, True), (15, "Kitap ayracı seti", 3, 6, False)]
LATER_QUESTIONS = [
    (13, "Telkâri yüzük", 1, "Parmak ölçümü nasıl alacağım?", "Bir ipi parmağına dola, boyunu cetvelle ölç, bize yaz. Olmazsa ücretsiz büyütürüz."),
    (12, "Masa radyosu", 3, "Yanında pil geliyor mu?", "Evet, dört pili içinde veriyoruz."),
    (17, "Antep fıstığı 250 g", 2, "Bu yılın ürünü mü?", "Evet, eylül hasadı."),
    (9, "Mangala", 1, "Kaç yaşından itibaren oynanır?", "Altı yaşından büyük çocuklar kolayca öğreniyor. Kuralları kutunun içinde yazılı."),
]
LATER_DEMANDS = [
    (3, 13, "butik-ve-aksesuar", "Kopan gümüş kolyeye zincir", "50 cm, ince örgü olsun.", "400.00", 7),
    (2, 17, "aktar-ve-dogal-urunler", "Ev yapımı biber salçası", "Üç kavanoz lazım, az tuzlu.", "700.00", 14),
]


def _add_store_life(db: Session, now: datetime) -> bool:
    """Sonradan eklenen dükkânların bölümlerini bir kez doldurur; silinen ürün ya da dükkân atlanır."""
    first_later = LATER_REPAIRS[0][0]
    people = {user.email: user for user in db.scalars(select(User).where(User.email.like("%@pazarist.com")))}
    customers = _demo_customers(people)
    owners = {people[_owner_email(i)].id: i for i in range(first_later, len(OWNERS)) if _owner_email(i) in people}
    stores = {owners[s.owner_id]: s for s in db.scalars(select(Store).where(Store.owner_id.in_(owners)))}
    ids = [store.id for store in stores.values()]
    if not stores or not customers or db.scalar(select(CraftStory.id).where(CraftStory.store_id.in_(ids)).limit(1)):
        return False
    products = {(p.store_id, p.name): p for p in db.scalars(select(Product).where(Product.store_id.in_(ids)))}
    categories = {slug: cid for slug, cid in db.execute(select(Category.slug, Category.id))}

    def product_of(where: int, name: str) -> Product | None:
        return products.get((stores[where].id, name)) if where in stores else None

    for where, category, title, low, high, days, text in LATER_REPAIRS:
        if where in stores:
            db.add(
                RepairService(
                    store_id=stores[where].id, category_id=categories[category], title=title, description=text,
                    estimated_min_price=Decimal(low), estimated_max_price=Decimal(high), turnaround_days=days,
                )
            )
    for where, name, title, years, text, tip in LATER_STORIES:
        if (product := product_of(where, name)) is not None:
            db.add(
                CraftStory(
                    store_id=product.store_id, product_id=product.id, title=title, story_text=text,
                    care_tip=tip, years_of_craft=years, is_published=True,
                )
            )
    for where, name, donor, count, hidden in LATER_SUSPENDED:
        if (product := product_of(where, name)) is not None:
            db.add(
                SuspendedItem(
                    store_id=product.store_id, product_id=product.id, donor_user_id=customers[donor].id,
                    is_anonymous=hidden, quantity_total=count, quantity_remaining=count,
                )
            )
    for n, (where, name, who, question, answer) in enumerate(LATER_QUESTIONS):
        if (product := product_of(where, name)) is not None:
            asked = now - timedelta(days=n + 2)
            db.add(
                Question(
                    product_id=product.id, store_id=product.store_id, user_id=customers[who].id, status="yanitlandi",
                    is_public=True, question_text=question, answer_text=answer,
                    answered_at=asked + timedelta(hours=5), created_at=asked,
                )
            )
    for who, where, category, title, text, budget, hours in LATER_DEMANDS:
        if (store := stores.get(where)) is not None:
            db.add(
                DemandRequest(
                    user_id=customers[who].id, category_id=categories[category], title=title, description=text,
                    max_budget=Decimal(budget), created_at=now - timedelta(hours=hours), expires_at=now + timedelta(hours=60),
                    city=store.city, district=store.district, neighborhood=store.neighborhood,
                )
            )
    db.commit()
    return True


def _refresh_demands(db: Session, now: datetime) -> bool:
    """Panodaki örnek istekler üç günde kapanır; sunum günü pano boş kalmasın diye yeniden açar."""
    emails = [_customer_email(i) for i in range(len(CUSTOMERS))]
    demands = db.scalars(
        select(DemandRequest).where(
            DemandRequest.user_id.in_(select(User.id).where(User.email.in_(emails))),
            DemandRequest.status.in_(("acik", "suresi_doldu")),
            DemandRequest.expires_at < now,
        )
    ).all()
    for n, demand in enumerate(demands):
        demand.status = "acik"
        demand.created_at = now - timedelta(hours=3 + n * 4)
        demand.expires_at = now + timedelta(hours=60)
    db.commit()
    return bool(demands)


def _free_slug(db: Session, name: str) -> str:
    base = slugify_tr(name)
    slug, n = base, 2
    while db.scalar(select(Store.id).where(Store.slug == slug)) is not None:
        slug, n = f"{base}-{n}", n + 1
    return slug


def _add_stores(
    db: Session, owners: dict[int, User], categories: dict[str, int], now: datetime
) -> tuple[dict[int, Store], dict[int, list[Product]]]:
    """Sahibi verilen örnek dükkânları açar; anahtarlar STORES sırasıdır."""
    stores: dict[int, Store] = {}
    shelves: dict[int, list[Product]] = {}
    for i, owner in owners.items():
        row = STORES[i]
        name, category, (city, district, neighborhood), address, opens, closes, days, delivers, tagline, about, goods = row
        store = Store(
            owner_id=owner.id, name=name, slug=_free_slug(db, name), tagline=tagline, description=about,
            city=city, district=district, neighborhood=neighborhood, address=address,
            primary_category_id=categories[category], sale_highlights=[g[0] for g in goods[:3]], opens_at=opens, closes_at=closes, open_days=days,
            offers_pickup=True, offers_local_delivery=delivers,
            verification_status="onaylandi", is_published=True, view_count=max(180 - i * 17, 24 + i),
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
        stores[i] = store
        shelves[i] = shelf
    db.flush()
    return stores, shelves


def _add_orders(
    db: Session, customers: list[User], stores: dict[int, Store], shelves: dict[int, list[Product]], now: datetime
) -> None:
    ratings: dict[int, list[int]] = {}
    for n, (who, where, days_ago, state, lines) in enumerate(ORDERS):
        if where not in stores:
            continue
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
    db: Session, customers: list[User], stores: dict[int, Store], shelves: dict[int, list[Product]],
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
    db: Session, customers: list[User], stores: dict[int, Store], shelves: dict[int, list[Product]],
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
    for shelf in shelves.values():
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
    # Canlı sunucuda örnek hesaplar her kurulumda rastgele, yalnızca bir kez gösterilen parolayla açılır
    live = "--canli" in sys.argv
    password = f"{secrets.token_urlsafe(12)}7a" if live else DEMO_PASSWORD
    with get_session_factory()() as db:
        added = seed_demo(db, password=password)
        total = db.scalar(select(func.count(Store.id)))
    print("Örnek veriler eklendi." if added else "Örnek veriler zaten var.", f"Dükkân sayısı: {total}")
    if added and live:
        print(f"Örnek hesaplar: {DEMO_CUSTOMER} ve {DEMO_MERCHANT}\nParolaları (bir daha gösterilmez): {password}")


if __name__ == "__main__":
    main()
