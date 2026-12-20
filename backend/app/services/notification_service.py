"""Merkezi bildirim üreticisi, olay tetikleyicileri ve kullanıcı bildirim servisleri."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, load_only

from app.core.dependencies import verify_ownership
from app.db.base import utc_now
from app.models.engagement import FavoriteProduct, Notification, StockAlert
from app.models.smart_filter import WaitlistItem
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.engagement import NotificationResponse

# Bildirim tipi -> (kategori, ikon) eşlemesi
NOTIFICATION_META: dict[str, tuple[str, str]] = {
    "order_created": ("order", "shopping-bag"),
    "order_cancelled": ("order", "x-circle"),
    "order_status_updated": ("order", "truck"),
    "low_stock": ("stock", "alert-triangle"),
    "question_created": ("question", "help-circle"),
    "question_answered": ("question", "message-circle"),
    "store_verified": ("store", "shield-check"),
    "store_verification_rejected": ("store", "shield-alert"),
    "waitlist_unlocked": ("waitlist", "clock"),
    "product_restocked": ("stock", "package-check"),
    "price_drop": ("price", "trending-down"),
    "demand_nearby": ("demand", "map-pin"),
    "demand_offer_created": ("demand", "tag"),
    "demand_offer_accepted": ("demand", "check-circle"),
    "repair_appointment_created": ("repair", "wrench"),
    "repair_appointment_updated": ("repair", "check-circle"),
}


def _resolve_notification_meta(notification_type: str) -> tuple[str, str]:
    return NOTIFICATION_META.get(notification_type, ("general", "bell"))


def format_relative_time_tr(created_at: datetime, *, now: datetime | None = None) -> str:
    """Bildirim zamanını Türkçe göreli zaman damgasına dönüştürür."""
    ref = now or utc_now()
    if created_at.tzinfo is None:
        created_utc = created_at.replace(tzinfo=timezone.utc)
    else:
        created_utc = created_at.astimezone(timezone.utc)
    ref_utc = ref.replace(tzinfo=timezone.utc) if ref.tzinfo is None else ref.astimezone(timezone.utc)

    diff_seconds = max(0, int((ref_utc - created_utc).total_seconds()))
    if diff_seconds < 60:
        return "Az önce"
    minutes = diff_seconds // 60
    if minutes < 60:
        return f"{minutes} dk önce"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} saat önce"
    days = hours // 24
    if days < 30:
        return f"{days} gün önce"
    months = days // 30
    if months < 12:
        return f"{months} ay önce"
    years = months // 12
    return f"{years} yıl önce"


def _to_notification_response(
    notif: Notification,
    *,
    now: datetime | None = None,
) -> NotificationResponse:
    category, icon = _resolve_notification_meta(notif.notification_type)
    return NotificationResponse(
        id=notif.id,
        notification_type=notif.notification_type,
        category=category,
        icon=icon,
        title=notif.title,
        message=notif.message,
        target_url=notif.target_url,
        is_read=notif.is_read,
        relative_time=format_relative_time_tr(notif.created_at, now=now),
        created_at=notif.created_at,
    )


def create_notification(
    db: Session,
    *,
    user_id: int,
    notification_type: str,
    title: str,
    message: str,
    target_url: str | None = None,
) -> Notification:
    """Merkezi bildirim kaydı oluşturur (çağıran transaction içinde)."""
    notif = Notification(
        user_id=user_id,
        notification_type=notification_type[:40],
        title=title[:120],
        message=message[:350],
        target_url=target_url[:255] if target_url else None,
        is_read=False,
    )
    db.add(notif)
    return notif


# ---------------------------------------------------------------------------
# Platform Olay Bildirim Üreticileri
# ---------------------------------------------------------------------------


def notify_new_order(
    db: Session,
    *,
    merchant_user_id: int,
    order_id: int,
    order_number: str,
    delivery_text: str,
    total_amount: object,
) -> Notification:
    """Yeni sipariş geldiğinde esnafa bildirim üretir."""
    return create_notification(
        db,
        user_id=merchant_user_id,
        notification_type="order_created",
        title="Yeni siparişiniz var!",
        message=(
            f"{order_number} numaralı yeni {delivery_text} siparişi alındı. "
            f"Toplam tutar: {total_amount} TL."
        ),
        target_url=f"/esnaf/siparisler/{order_id}",
    )


def notify_order_cancelled_by_customer(
    db: Session,
    *,
    merchant_user_id: int,
    order_id: int,
    order_number: str,
) -> Notification:
    """Müşteri siparişi iptal ettiğinde esnafa bildirim üretir."""
    return create_notification(
        db,
        user_id=merchant_user_id,
        notification_type="order_cancelled",
        title="Bir sipariş müşteri tarafından iptal edildi",
        message=f"{order_number} numaralı sipariş müşteri tarafından iptal edildi.",
        target_url=f"/esnaf/siparisler/{order_id}",
    )


def notify_order_status_updated(
    db: Session,
    *,
    customer_user_id: int,
    order_id: int,
    order_number: str,
    status_label: str,
) -> Notification:
    """Sipariş durumu güncellendiğinde müşteriye bildirim üretir."""
    return create_notification(
        db,
        user_id=customer_user_id,
        notification_type="order_status_updated",
        title=f"Siparişiniz güncellendi: {status_label}",
        message=(
            f"{order_number} numaralı siparişinizin durumu "
            f"'{status_label}' olarak güncellendi."
        ),
        target_url=f"/siparislerim/{order_id}",
    )


def notify_low_stock(
    db: Session,
    *,
    merchant_user_id: int,
    product_id: int,
    product_name: str,
    stock_quantity: int,
    low_stock_threshold: int,
) -> Notification:
    """Ürün kritik stok eşiğine düştüğünde esnafa bildirim üretir."""
    if stock_quantity <= 0:
        title = "Ürün stoğu tükendi!"
        message = (
            f"'{product_name}' ürününüzün stoğu tükendi (0 adet). "
            "Vitrin güncelliği için stok yenilemesi yapmanız önerilir."
        )
    else:
        title = "Kritik stok uyarısı"
        message = (
            f"'{product_name}' ürününüzün stoğu {stock_quantity} adede düştü "
            f"(kritik eşik: {low_stock_threshold} adet)."
        )
    return create_notification(
        db,
        user_id=merchant_user_id,
        notification_type="low_stock",
        title=title,
        message=message,
        target_url=f"/esnaf/urunler/{product_id}",
    )


def notify_question_created(
    db: Session,
    *,
    merchant_user_id: int,
    question_id: int,
    product_name: str,
) -> Notification:
    """Ürün sorusu geldiğinde esnafa bildirim üretir."""
    return create_notification(
        db,
        user_id=merchant_user_id,
        notification_type="question_created",
        title="Ürününüz için yeni soru var",
        message=f"'{product_name}' ürünü hakkında bir müşteri yeni soru sordu.",
        target_url=f"/esnaf/sorular?highlight={question_id}",
    )


def notify_question_answered(
    db: Session,
    *,
    customer_user_id: int,
    product_id: int,
    product_slug: str,
    product_name: str,
) -> Notification:
    """Esnaf soruyu yanıtladığında müşteriye bildirim üretir."""
    return create_notification(
        db,
        user_id=customer_user_id,
        notification_type="question_answered",
        title="Sorunuz yanıtlandı!",
        message=f"'{product_name}' ürünü hakkındaki sorunuz esnaf tarafından yanıtlandı.",
        target_url=f"/urun/{product_slug}?product_id={product_id}",
    )


def notify_nearby_demand(
    db: Session,
    *,
    merchant_user_id: int,
    demand_id: int,
    demand_title: str,
    neighborhood: str,
    district: str,
) -> Notification:
    """Aynı konumdaki ilgili kategoride doğrulanmış esnaflara yeni ihtiyaç talebi bildirimi üretir."""
    return create_notification(
        db,
        user_id=merchant_user_id,
        notification_type="demand_nearby",
        title="Mahallenizde yeni ürün talebi!",
        message=(
            f"{neighborhood} ({district}) bölgesinden '{demand_title}' talebi açıldı. "
            "Arka rafınızdaki ürünle hemen teklif verebilirsiniz."
        ),
        target_url=f"./esnaf-panel.html?tab=demands&demand_id={demand_id}",
    )


def notify_demand_offer_created(
    db: Session,
    *,
    customer_user_id: int,
    demand_id: int,
    demand_title: str,
    store_name: str,
    offered_price: object,
) -> Notification:
    """Esnaf ihtiyaç talebine teklif gönderdiğinde müşteriye bildirim üretir."""
    return create_notification(
        db,
        user_id=customer_user_id,
        notification_type="demand_offer_created",
        title="Talebinize yeni esnaf teklifi geldi!",
        message=f"{store_name}, '{demand_title}' talebiniz için {offered_price} TL teklif sundu.",
        target_url=f"./mahallede-var-mi.html?demand_id={demand_id}",
    )


def notify_demand_offer_accepted(
    db: Session,
    *,
    merchant_user_id: int,
    demand_id: int,
    demand_title: str,
    offered_price: object,
) -> Notification:
    """Müşteri teklifi onayladığında esnafa bildirim üretir."""
    return create_notification(
        db,
        user_id=merchant_user_id,
        notification_type="demand_offer_accepted",
        title="Teklifiniz müşteri tarafından onaylandı!",
        message=(
            f"'{demand_title}' talebi için sunduğunuz {offered_price} TL tutarındaki teklif kabul edildi."
        ),
        target_url=f"./esnaf-panel.html?tab=demands&demand_id={demand_id}",
    )


def notify_store_verification(
    db: Session,
    *,
    merchant_user_id: int,
    store_name: str,
    store_slug: str,
    approved: bool,
    rejection_reason: str | None = None,
) -> Notification:
    """Mağaza doğrulaması onaylandığında veya reddedildiğinde esnafa bildirim üretir."""
    if approved:
        return create_notification(
            db,
            user_id=merchant_user_id,
            notification_type="store_verified",
            title="Mağazanız doğrulandı!",
            message=(
                f"'{store_name}' mağazanız yönetici tarafından onaylandı. "
                "'Doğrulanmış Esnaf' rozetiniz aktif edildi ve dijital vitrininiz yayına alındı."
            ),
            target_url=f"/magaza/{store_slug}",
        )
    return create_notification(
        db,
        user_id=merchant_user_id,
        notification_type="store_verification_rejected",
        title="Mağaza doğrulama başvurunuz güncellenmeli",
        message=(
            f"'{store_name}' mağazanızın doğrulama başvurusu reddedildi. "
            f"Açıklama: {rejection_reason or 'Belirtilmedi'}"
        ),
        target_url=f"/magaza/{store_slug}",
    )


def notify_waitlist_unlocked(
    db: Session,
    *,
    customer_user_id: int,
    waitlist_item_id: int,
    product_name: str,
) -> Notification:
    """72 Saat Bekleme Listesi süresi dolduğunda müşteriye hatırlatma bildirimi üretir."""
    return create_notification(
        db,
        user_id=customer_user_id,
        notification_type="waitlist_unlocked",
        title="72 Saat Bekleme süreniz doldu!",
        message=(
            f"'{product_name}' ürünü için 72 saatlik düşünme süreniz tamamlandı. "
            "Şimdi sakin bir değerlendirmeyle karar verebilirsiniz."
        ),
        target_url=f"/bekleme-listesi/{waitlist_item_id}",
    )


def sync_expired_waitlist_notifications(db: Session, *, user_id: int) -> int:
    """Kullanıcının süresi dolmuş bekleme listesi kayıtları için eksik hatırlatma bildirimlerini üretir."""
    now = utc_now()
    from app.models.catalog import Product

    rows = db.execute(
        select(
            WaitlistItem.id,
            WaitlistItem.status,
            Product.name.label("product_name"),
        )
        .join(Product, Product.id == WaitlistItem.product_id)
        .where(
            WaitlistItem.user_id == user_id,
            (
                (WaitlistItem.status == "sure_doldu")
                | ((WaitlistItem.status == "beklemede") & (WaitlistItem.unlock_at <= now))
            ),
        )
    ).all()

    if not rows:
        return 0

    expected_urls = [f"/bekleme-listesi/{row.id}" for row in rows]
    existing_urls = set(
        db.scalars(
            select(Notification.target_url).where(
                Notification.user_id == user_id,
                Notification.notification_type == "waitlist_unlocked",
                Notification.target_url.in_(expected_urls),
            )
        ).all()
    )

    created = 0
    item_ids_to_unlock: list[int] = []
    for row in rows:
        target_url = f"/bekleme-listesi/{row.id}"
        if row.status == "beklemede":
            item_ids_to_unlock.append(row.id)
        if target_url not in existing_urls:
            notify_waitlist_unlocked(
                db,
                customer_user_id=user_id,
                waitlist_item_id=row.id,
                product_name=row.product_name,
            )
            created += 1

    if item_ids_to_unlock:
        db.execute(
            update(WaitlistItem)
            .where(WaitlistItem.id.in_(item_ids_to_unlock))
            .values(status="sure_doldu")
        )

    if created > 0 or item_ids_to_unlock:
        db.commit()

    return created


# ---------------------------------------------------------------------------
# Kullanıcı Bildirim Sorgu ve Yönetim Servisleri
# ---------------------------------------------------------------------------


def list_user_notifications(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
    unread_only: bool = False,
) -> tuple[list[NotificationResponse], PaginationMeta]:
    """Oturumdaki kullanıcının bildirimlerini sayfalı olarak döndürür."""
    sync_expired_waitlist_notifications(db, user_id=current_user.id)

    filters = [Notification.user_id == current_user.id]
    if unread_only:
        filters.append(Notification.is_read.is_(False))

    total_items = int(
        db.scalar(select(func.count(Notification.id)).where(*filters)) or 0
    )

    rows = db.scalars(
        select(Notification)
        .options(
            load_only(
                Notification.id,
                Notification.user_id,
                Notification.notification_type,
                Notification.title,
                Notification.message,
                Notification.target_url,
                Notification.is_read,
                Notification.created_at,
            )
        )
        .where(*filters)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    now = utc_now()
    items = [_to_notification_response(row, now=now) for row in rows]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def get_unread_notification_count(db: Session, *, current_user: User) -> int:
    """Oturumdaki kullanıcının okunmamış bildirim sayısını döndürür."""
    sync_expired_waitlist_notifications(db, user_id=current_user.id)
    count = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == current_user.id,
            Notification.is_read.is_(False),
        )
    )
    return int(count or 0)


def mark_notification_read(
    db: Session,
    *,
    current_user: User,
    notification_id: int,
) -> NotificationResponse:
    """Tekil bildirimi sahiplik doğrulamasıyla okundu olarak işaretler."""
    notif = db.scalars(
        select(Notification)
        .options(
            load_only(
                Notification.id,
                Notification.user_id,
                Notification.notification_type,
                Notification.title,
                Notification.message,
                Notification.target_url,
                Notification.is_read,
                Notification.created_at,
            )
        )
        .where(Notification.id == notification_id)
    ).first()
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Okundu işaretlenmek istenen bildirim bulunamadı.",
        )

    verify_ownership(
        resource_owner_id=notif.user_id,
        current_user=current_user,
        allow_admin=False,
        resource_label="bildirim",
    )

    if not notif.is_read:
        notif.is_read = True
        db.commit()
        db.refresh(notif)

    return _to_notification_response(notif)


def mark_all_notifications_read(db: Session, *, current_user: User) -> int:
    """Oturumdaki kullanıcının tüm okunmamış bildirimlerini okundu işaretler."""
    result = db.execute(
        update(Notification)
        .where(
            Notification.user_id == current_user.id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    db.commit()
    return int(result.rowcount or 0)


def notify_product_restocked(
    db: Session,
    *,
    product_id: int,
    product_name: str,
    store_name: str,
    store_slug: str,
    new_stock: int,
) -> int:
    """Stok 0'dan pozitif değere çıktığında stok uyarısı ve favori takipçilere bildirim üretir."""
    alert_user_ids = list(
        db.scalars(
            select(StockAlert.user_id).where(
                StockAlert.product_id == product_id,
                StockAlert.is_active.is_(True),
            )
        ).all()
    )
    fav_user_ids = list(
        db.scalars(
            select(FavoriteProduct.user_id).where(FavoriteProduct.product_id == product_id)
        ).all()
    )
    recipient_ids = list(dict.fromkeys([*alert_user_ids, *fav_user_ids]))
    if not recipient_ids:
        return 0

    for uid in recipient_ids:
        create_notification(
            db,
            user_id=uid,
            notification_type="product_restocked",
            title="Ürün Tekrar Stokta",
            message=(
                f"{store_name} mağazasındaki '{product_name}' ürünü tekrar stokta "
                f"({new_stock} adet)."
            ),
            target_url=f"/magaza/{store_slug}?urun={product_id}",
        )

    if alert_user_ids:
        db.execute(
            update(StockAlert)
            .where(StockAlert.product_id == product_id, StockAlert.is_active.is_(True))
            .values(is_active=False, notified_at=utc_now())
        )
    return len(recipient_ids)


def notify_product_price_drop(
    db: Session,
    *,
    product_id: int,
    product_name: str,
    store_name: str,
    store_slug: str,
    old_price: Decimal,
    new_price: Decimal,
) -> int:
    """Fiyat en az %5 düştüğünde ürünü favorileyen müşterilere bildirim üretir."""
    if old_price <= 0 or new_price >= old_price:
        return 0

    fav_user_ids = list(
        db.scalars(
            select(FavoriteProduct.user_id).where(FavoriteProduct.product_id == product_id)
        ).all()
    )
    if not fav_user_ids:
        return 0

    discount_pct = int(((old_price - new_price) * Decimal("100")) / old_price)
    for uid in fav_user_ids:
        create_notification(
            db,
            user_id=uid,
            notification_type="price_drop",
            title="Fiyat Düşüşü Fırsatı",
            message=(
                f"Favorinizdeki '{product_name}' ({store_name}) ürününün fiyatı "
                f"%{discount_pct} düşerek {new_price:.2f} TL oldu."
            ),
            target_url=f"/magaza/{store_slug}?urun={product_id}",
        )
    return len(fav_user_ids)
def notify_repair_appointment_created(
    db: Session,
    *,
    merchant_user_id: int,
    service_title: str,
    preferred_date_str: str,
) -> Notification:
    """Esnafa yeni tamir randevusu talebi geldiğinde bildirim oluşturur."""
    return create_notification(
        db,
        user_id=merchant_user_id,
        notification_type="repair_appointment_created",
        title="Yeni tamir randevusu talebi",
        message=f"'{service_title}' hizmetiniz için {preferred_date_str} tarihli yeni bir tamir randevusu talebi var.",
        target_url="./esnaf-panel.html",
    )


def notify_repair_appointment_updated(
    db: Session,
    *,
    customer_user_id: int,
    store_name: str,
    service_title: str,
    new_status: str,
) -> Notification:
    """Müşteriye tamir randevusu durumu güncellendiğinde bildirim oluşturur."""
    status_labels = {
        "onaylandi": "onaylandı",
        "tamamlandi": "tamamlandı",
        "iptal_edildi": "iptal edildi",
    }
    status_tr = status_labels.get(new_status, new_status)
    return create_notification(
        db,
        user_id=customer_user_id,
        notification_type="repair_appointment_updated",
        title=f"Tamir randevunuz {status_tr}",
        message=f"{store_name} mağazasındaki '{service_title}' tamir randevunuz '{status_tr}' olarak güncellendi.",
        target_url="./tamir-rehberi.html",
    )
