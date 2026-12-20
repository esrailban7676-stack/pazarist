"""Sürdürülebilirlik ve Yerel Ekonomi Etki Kartı hesaplama ve TTL önbellek servisleri."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, load_only

from app.core.cache import impact_cache
from app.models.catalog import Product
from app.models.commerce import Order, OrderItem
from app.models.repair import RepairAppointment
from app.models.smart_filter import WaitlistItem
from app.models.store import Store
from app.models.user import User
from app.schemas.impact import CustomerImpactResponse, MerchantImpactResponse

# Tahmini çevresel tasarruf katsayıları:
# - Her Gel-Al siparişi ortalama 1.85 kg CO2 kargo/paketleme emisyonunu önler.
# - Her tamamlanan tamir işlemi ortalama 3.40 kg CO2 üretim/kargo ayak izini önler.
CO2_SAVED_PER_PICKUP_ORDER_KG = 1.85
CO2_SAVED_PER_REPAIR_KG = 3.40


def _resolve_customer_badge(
    *,
    pickup_count: int,
    repaired_count: int,
    waitlist_prevented_count: int,
) -> tuple[str, str]:
    total_actions = pickup_count + (repaired_count * 2) + waitlist_prevented_count
    if total_actions >= 6:
        return (
            "Mahalle Eko-Kahramanı",
            "Gel-Al tercihleriniz, tamir kültürünüz ve bilinçli bekleme kararlarınızla mahalle ekonomisine güçlü katkı sağlıyorsunuz.",
        )
    if total_actions >= 2:
        return (
            "Bilinçli Mahalle Dostu",
            "Yerel esnafı destekleyip gereksiz kargo ve tüketimi azaltarak sürdürülebilir bir iz bırakıyorsunuz.",
        )
    return (
        "Yeşil Adım Başlangıcı",
        "İlk Gel-Al siparişiniz, tamir randevunuz veya 72 saatlik bekleme kararınızla etkinizi büyütmeye başlayabilirsiniz.",
    )


def _resolve_merchant_badge(
    *,
    rescued_units: int,
    completed_repairs: int,
    pickup_ratio: float,
) -> str:
    if rescued_units + completed_repairs >= 5 or pickup_ratio >= 70.0:
        return "Döngüsel Mahalle Ustası"
    if rescued_units + completed_repairs >= 1:
        return "Sürdürülebilir Yerel Esnaf"
    return "Yerel Vitrin Destekçisi"


def get_customer_impact(db: Session, *, current_user: User) -> CustomerImpactResponse:
    """Müşterinin Gel-Al, tamir ve 72 saat bekleme listesi kaynaklı etki kartını döndürür."""
    cache_key = f"impact:user:{current_user.id}"
    cached = impact_cache.get(cache_key)
    if cached is not None:
        return CustomerImpactResponse(**cached)

    order_stats = db.execute(
        select(
            func.coalesce(
                func.sum(
                    case((Order.delivery_method == "magazadan_teslim", 1), else_=0)
                ),
                0,
            ).label("pickup_orders_count"),
            func.coalesce(func.sum(Order.total_amount), 0).label("local_spend_tl"),
        ).where(
            Order.user_id == current_user.id,
            Order.status != "iptal",
        )
    ).first()

    pickup_orders_count = int(order_stats.pickup_orders_count or 0) if order_stats else 0
    local_spend_tl = round(float(order_stats.local_spend_tl or 0), 2) if order_stats else 0.0

    repaired_items_count = int(
        db.scalar(
            select(func.count(RepairAppointment.id)).where(
                RepairAppointment.user_id == current_user.id,
                RepairAppointment.status == "tamamlandi",
            )
        )
        or 0
    )

    waitlist_stats = db.execute(
        select(
            func.count(WaitlistItem.id).label("prevented_count"),
            func.coalesce(func.sum(WaitlistItem.initial_price), 0).label("saved_tl"),
        ).where(
            WaitlistItem.user_id == current_user.id,
            WaitlistItem.status == "vazgecildi",
        )
    ).first()

    waitlist_prevented_count = int(waitlist_stats.prevented_count or 0) if waitlist_stats else 0
    waitlist_saved_tl = round(float(waitlist_stats.saved_tl or 0), 2) if waitlist_stats else 0.0

    prevented_cargo_co2_kg = round(
        (pickup_orders_count * CO2_SAVED_PER_PICKUP_ORDER_KG)
        + (repaired_items_count * CO2_SAVED_PER_REPAIR_KG),
        2,
    )

    badge, summary_message = _resolve_customer_badge(
        pickup_count=pickup_orders_count,
        repaired_count=repaired_items_count,
        waitlist_prevented_count=waitlist_prevented_count,
    )

    response = CustomerImpactResponse(
        pickup_orders_count=pickup_orders_count,
        prevented_cargo_co2_kg=prevented_cargo_co2_kg,
        local_spend_tl=local_spend_tl,
        repaired_items_count=repaired_items_count,
        waitlist_prevented_count=waitlist_prevented_count,
        waitlist_saved_tl=waitlist_saved_tl,
        impact_badge=badge,
        summary_message=summary_message,
    )
    impact_cache.set(cache_key, response.model_dump(mode="json"))
    return response


def get_merchant_impact(db: Session, *, current_user: User) -> MerchantImpactResponse:
    """Esnafın kurtardığı arka raf ürünleri, tamamladığı tamirler ve Gel-Al katkı özetini döndürür."""
    store = db.scalars(
        select(Store)
        .options(load_only(Store.id, Store.name))
        .where(Store.owner_id == current_user.id)
    ).first()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Etki kartı görüntülemek için önce mağazanızı oluşturmalısınız.",
        )

    cache_key = f"impact:store:{store.id}"
    cached = impact_cache.get(cache_key)
    if cached is not None:
        return MerchantImpactResponse(**cached)

    order_stats = db.execute(
        select(
            func.count(Order.id).label("total_valid_orders"),
            func.coalesce(
                func.sum(
                    case((Order.delivery_method == "magazadan_teslim", 1), else_=0)
                ),
                0,
            ).label("pickup_orders"),
            func.coalesce(func.sum(Order.total_amount), 0).label("local_revenue_tl"),
        ).where(
            Order.store_id == store.id,
            Order.status != "iptal",
        )
    ).first()

    total_valid_orders = int(order_stats.total_valid_orders or 0) if order_stats else 0
    pickup_orders = int(order_stats.pickup_orders or 0) if order_stats else 0
    local_revenue_tl = round(float(order_stats.local_revenue_tl or 0), 2) if order_stats else 0.0
    pickup_ratio_percent = (
        round((pickup_orders / total_valid_orders) * 100.0, 1) if total_valid_orders > 0 else 0.0
    )

    rescued_back_shelf_units = int(
        db.scalar(
            select(func.coalesce(func.sum(OrderItem.quantity), 0))
            .select_from(OrderItem)
            .join(Order, Order.id == OrderItem.order_id)
            .where(
                Order.store_id == store.id,
                Order.status != "iptal",
                OrderItem.visibility_snapshot == "arka_raf",
            )
        )
        or 0
    )

    active_back_shelf_count = int(
        db.scalar(
            select(func.count(Product.id)).where(
                Product.store_id == store.id,
                Product.visibility_status == "arka_raf",
                Product.is_deleted.is_(False),
            )
        )
        or 0
    )

    completed_repairs_count = int(
        db.scalar(
            select(func.count(RepairAppointment.id)).where(
                RepairAppointment.store_id == store.id,
                RepairAppointment.status == "tamamlandi",
            )
        )
        or 0
    )

    prevented_cargo_co2_kg = round(
        (pickup_orders * CO2_SAVED_PER_PICKUP_ORDER_KG)
        + (completed_repairs_count * CO2_SAVED_PER_REPAIR_KG),
        2,
    )

    badge = _resolve_merchant_badge(
        rescued_units=rescued_back_shelf_units,
        completed_repairs=completed_repairs_count,
        pickup_ratio=pickup_ratio_percent,
    )
    summary_message = (
        f"Mağazanız {rescued_back_shelf_units} adet arka raf ürününü ekonomiye kazandırdı, "
        f"{completed_repairs_count} tamir işlemi tamamladı ve %{pickup_ratio_percent:.1f} Gel-Al oranıyla "
        f"yaklaşık {prevented_cargo_co2_kg:.2f} kg CO₂ salımını önledi."
    )

    response = MerchantImpactResponse(
        store_id=store.id,
        store_name=store.name,
        rescued_back_shelf_units=rescued_back_shelf_units,
        active_back_shelf_count=active_back_shelf_count,
        completed_repairs_count=completed_repairs_count,
        total_valid_orders_count=total_valid_orders,
        pickup_orders_count=pickup_orders,
        pickup_ratio_percent=pickup_ratio_percent,
        prevented_cargo_co2_kg=prevented_cargo_co2_kg,
        local_revenue_tl=local_revenue_tl,
        impact_badge=badge,
        summary_message=summary_message,
    )
    impact_cache.set(cache_key, response.model_dump(mode="json"))
    return response
