"""Türkiye'nin 81 ili ve örnek ilçe/mahalle referans verilerini yükleyen seed modülü."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.location import Location

TURKEY_81_CITIES: tuple[tuple[str, str, str], ...] = (
    ("Adana", "Seyhan", "Reşatbey"),
    ("Adıyaman", "Merkez", "Yenimahalle"),
    ("Afyonkarahisar", "Merkez", "Cumhuriyet"),
    ("Ağrı", "Merkez", "Yavuz"),
    ("Aksaray", "Merkez", "Tacin"),
    ("Amasya", "Merkez", "Hızırpaşa"),
    ("Ankara", "Çankaya", "Kızılay"),
    ("Ankara", "Yenimahalle", "Batıkent"),
    ("Antalya", "Muratpaşa", "Kaleiçi"),
    ("Antalya", "Konyaaltı", "Liman"),
    ("Ardahan", "Merkez", "Karagöl"),
    ("Artvin", "Merkez", "Çarşı"),
    ("Aydın", "Efeler", "Kurtuluş"),
    ("Balıkesir", "Altıeylül", "Bahçelievler"),
    ("Bartın", "Merkez", "Kemerköprü"),
    ("Batman", "Merkez", "Gültepe"),
    ("Bayburt", "Merkez", "Şingah"),
    ("Bilecik", "Merkez", "İstiklal"),
    ("Bingöl", "Merkez", "Yenişehir"),
    ("Bitlis", "Merkez", "Hersan"),
    ("Bolu", "Merkez", "Tabaklar"),
    ("Burdur", "Merkez", "Konak"),
    ("Bursa", "Osmangazi", "Çekirge"),
    ("Bursa", "Nilüfer", "Görükle"),
    ("Çanakkale", "Merkez", "Cevatpaşa"),
    ("Çankırı", "Merkez", "Buğdaypazarı"),
    ("Çorum", "Merkez", "Bahçelievler"),
    ("Denizli", "Pamukkale", "Kınıklı"),
    ("Diyarbakır", "Yenişehir", "Ofis"),
    ("Düzce", "Merkez", "Cedidiye"),
    ("Edirne", "Merkez", "Saraçlar"),
    ("Elazığ", "Merkez", "Kültür"),
    ("Erzincan", "Merkez", "İnönü"),
    ("Erzurum", "Yakutiye", "Lalapaşa"),
    ("Eskişehir", "Odunpazarı", "Vişnelik"),
    ("Gaziantep", "Şahinbey", "Karataş"),
    ("Giresun", "Merkez", "Hacımiktat"),
    ("Gümüşhane", "Merkez", "Hasanbey"),
    ("Hakkari", "Merkez", "Bulak"),
    ("Hatay", "Antakya", "Köprübaşı"),
    ("Iğdır", "Merkez", "Bağlar"),
    ("Isparta", "Merkez", "Yayla"),
    ("İstanbul", "Fatih", "Süleymaniye"),
    ("İstanbul", "Kadıköy", "Moda"),
    ("İstanbul", "Üsküdar", "Kuzguncuk"),
    ("İstanbul", "Beşiktaş", "Çarşı"),
    ("İzmir", "Konak", "Alsancak"),
    ("İzmir", "Urla", "İskele"),
    ("İzmir", "Karşıyaka", "Bostanlı"),
    ("Kahramanmaraş", "Onikişubat", "Haydarbey"),
    ("Karabük", "Safranbolu", "Çarşı"),
    ("Karaman", "Merkez", "Tahsin Ünal"),
    ("Kars", "Merkez", "Ortakapı"),
    ("Kastamonu", "Merkez", "Hepkebirler"),
    ("Kayseri", "Melikgazi", "Hunat"),
    ("Kırıkkale", "Merkez", "Yenidoğan"),
    ("Kırklareli", "Merkez", "Karakaş"),
    ("Kırşehir", "Merkez", "Ahi Evran"),
    ("Kilis", "Merkez", "Cumhuriyet"),
    ("Kocaeli", "İzmit", "Fethiye"),
    ("Konya", "Selçuklu", "Bosna Hersek"),
    ("Kütahya", "Merkez", "Servi"),
    ("Malatya", "Battalgazi", "Çarşı"),
    ("Manisa", "Şehzadeler", "Çarşı"),
    ("Mardin", "Artuklu", "1. Cadde"),
    ("Mersin", "Yenişehir", "Pozcu"),
    ("Muğla", "Menteşe", "Orhaniye"),
    ("Muş", "Merkez", "Sunay"),
    ("Nevşehir", "Ürgüp", "Temenni"),
    ("Niğde", "Merkez", "Esentepe"),
    ("Ordu", "Altınordu", "Düz"),
    ("Osmaniye", "Merkez", "Alibeyli"),
    ("Rize", "Merkez", "Piriçelebi"),
    ("Sakarya", "Adapazarı", "Semerciler"),
    ("Samsun", "Atakum", "Cumhuriyet"),
    ("Siirt", "Merkez", "Bahçelievler"),
    ("Sinop", "Merkez", "Ada"),
    ("Sivas", "Merkez", "İstasyon"),
    ("Şanlıurfa", "Haliliye", "Bahçelievler"),
    ("Şırnak", "Merkez", "Yeni"),
    ("Tekirdağ", "Süleymanpaşa", "Ertuğrul"),
    ("Tokat", "Merkez", "Gazi Osman Paşa"),
    ("Trabzon", "Ortahisar", "Uzunsokak"),
    ("Tunceli", "Merkez", "Moğultay"),
    ("Uşak", "Merkez", "Kurtuluş"),
    ("Van", "İpekyolu", "Cumhuriyet"),
    ("Yalova", "Merkez", "Rüstempaşa"),
    ("Yozgat", "Merkez", "Aşağınohutlu"),
    ("Zonguldak", "Merkez", "Gazipaşa"),
)


def seed_turkey_locations(db: Session) -> int:
    """Eksik il/ilçe/mahalle kayıtlarını locations tablosuna ekler; eklenen sayıyı döndürür."""
    existing = set(
        db.execute(select(Location.city, Location.district, Location.neighborhood)).all()
    )
    added = 0
    for city, district, neighborhood in TURKEY_81_CITIES:
        if (city, district, neighborhood) not in existing:
            db.add(
                Location(
                    city=city,
                    district=district,
                    neighborhood=neighborhood,
                    is_active=True,
                )
            )
            added += 1
    if added:
        db.commit()
    return added
