"""KVKK uyumlu kişisel veri dışa aktarma ve güvenli hesap anonimleştirme servisi."""

from __future__ import annotations

from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, load_only, selectinload

from app.core.cache import invalidate_search_cache, invalidate_store_cache
from app.core.security import TokenPayload, hash_password, revoke_token, verify_password
from app.db.base import utc_now
from app.models.commerce import Cart, CartItem, Order, OrderItem
from app.models.engagement import FavoriteProduct, FavoriteStore, Question, Review, StockAlert
from app.models.security import ContentReport
from app.models.smart_filter import SmartFilterScore, WaitlistItem
from app.models.budget import SavingsGoal, UserBudget
from app.models.demand import DemandRequest
from app.models.store import Store
from app.models.user import PasswordReset, User
from app.schemas.security import (
    DeleteAccountRequest,
    DeleteAccountResponse,
    PrivacyDataExportResponse,
)
from app.services.audit_service import record_audit_log


def export_my_personal_data(
    db: Session,
    *,
    current_user: User,
    client_ip: str | None = None,
) -> PrivacyDataExportResponse:
    """Kullanıcının tüm kişisel verilerini parola/hassas alanlar hariç yapılandırılmış JSON olarak döndürür."""
    profile_data = {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "phone": current_user.phone,
        "role": current_user.role,
        "is_active": current_user.is_active,
        "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
        "updated_at": current_user.updated_at.isoformat() if current_user.updated_at else None,
    }

    stores = db.scalars(
        select(Store)
        .options(
            load_only(
                Store.id,
                Store.name,
                Store.slug,
                Store.city,
                Store.district,
                Store.neighborhood,
                Store.address,
                Store.phone,
                Store.verification_status,
                Store.is_published,
                Store.created_at,
            )
        )
        .where(Store.owner_id == current_user.id)
        .order_by(Store.id.asc())
    ).all()
    stores_data = [
        {
            "id": s.id,
            "name": s.name,
            "slug": s.slug,
            "city": s.city,
            "district": s.district,
            "neighborhood": s.neighborhood,
            "address": s.address,
            "phone": s.phone,
            "verification_status": s.verification_status,
            "is_published": s.is_published,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in stores
    ]

    orders = db.scalars(
        select(Order)
        .options(
            load_only(
                Order.id,
                Order.order_number,
                Order.store_id,
                Order.delivery_method,
                Order.delivery_address,
                Order.pickup_time_slot,
                Order.customer_note,
                Order.total_amount,
                Order.status,
                Order.created_at,
            ),
            selectinload(Order.items).load_only(
                OrderItem.id,
                OrderItem.product_id,
                OrderItem.product_name_snapshot,
                OrderItem.unit_price_snapshot,
                OrderItem.quantity,
                OrderItem.line_total,
            ),
        )
        .where(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
    ).all()
    orders_data = [
        {
            "id": o.id,
            "order_number": o.order_number,
            "store_id": o.store_id,
            "delivery_method": o.delivery_method,
            "delivery_address": o.delivery_address,
            "pickup_time_slot": o.pickup_time_slot,
            "customer_note": o.customer_note,
            "total_amount": float(o.total_amount),
            "status": o.status,
            "created_at": o.created_at.isoformat() if o.created_at else None,
            "items": [
                {
                    "product_id": item.product_id,
                    "product_name": item.product_name_snapshot,
                    "unit_price": float(item.unit_price_snapshot),
                    "quantity": item.quantity,
                    "line_total": float(item.line_total),
                }
                for item in o.items
            ],
        }
        for o in orders
    ]

    smart_filters = db.scalars(
        select(SmartFilterScore)
        .options(
            load_only(
                SmartFilterScore.id,
                SmartFilterScore.product_id,
                SmartFilterScore.need_level,
                SmartFilterScore.budget_fit,
                SmartFilterScore.usage_frequency,
                SmartFilterScore.score,
                SmartFilterScore.recommendation_level,
                SmartFilterScore.user_note,
                SmartFilterScore.created_at,
            )
        )
        .where(SmartFilterScore.user_id == current_user.id)
        .order_by(SmartFilterScore.created_at.desc())
    ).all()
    smart_filters_data = [
        {
            "id": sf.id,
            "product_id": sf.product_id,
            "need_level": sf.need_level,
            "budget_fit": sf.budget_fit,
            "usage_frequency": sf.usage_frequency,
            "score": sf.score,
            "recommendation_level": sf.recommendation_level,
            "user_note": sf.user_note,
            "created_at": sf.created_at.isoformat() if sf.created_at else None,
        }
        for sf in smart_filters
    ]

    waitlist_items = db.scalars(
        select(WaitlistItem)
        .options(
            load_only(
                WaitlistItem.id,
                WaitlistItem.product_id,
                WaitlistItem.initial_price,
                WaitlistItem.status,
                WaitlistItem.unlock_at,
                WaitlistItem.decided_at,
                WaitlistItem.created_at,
            )
        )
        .where(WaitlistItem.user_id == current_user.id)
        .order_by(WaitlistItem.created_at.desc())
    ).all()
    waitlist_data = [
        {
            "id": w.id,
            "product_id": w.product_id,
            "initial_price": float(w.initial_price),
            "status": w.status,
            "unlock_at": w.unlock_at.isoformat() if w.unlock_at else None,
            "decided_at": w.decided_at.isoformat() if w.decided_at else None,
            "created_at": w.created_at.isoformat() if w.created_at else None,
        }
        for w in waitlist_items
    ]

    questions = db.scalars(
        select(Question)
        .options(
            load_only(
                Question.id,
                Question.product_id,
                Question.store_id,
                Question.question_text,
                Question.answer_text,
                Question.status,
                Question.created_at,
            )
        )
        .where(Question.user_id == current_user.id)
        .order_by(Question.created_at.desc())
    ).all()
    questions_data = [
        {
            "id": q.id,
            "product_id": q.product_id,
            "store_id": q.store_id,
            "question_text": q.question_text,
            "answer_text": q.answer_text,
            "status": q.status,
            "created_at": q.created_at.isoformat() if q.created_at else None,
        }
        for q in questions
    ]

    reviews = db.scalars(
        select(Review)
        .options(
            load_only(
                Review.id,
                Review.order_id,
                Review.store_id,
                Review.rating,
                Review.comment,
                Review.is_visible,
                Review.created_at,
            )
        )
        .where(Review.user_id == current_user.id)
        .order_by(Review.created_at.desc())
    ).all()
    reviews_data = [
        {
            "id": r.id,
            "order_id": r.order_id,
            "store_id": r.store_id,
            "rating": r.rating,
            "comment": r.comment,
            "is_visible": r.is_visible,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in reviews
    ]

    reports = db.scalars(
        select(ContentReport)
        .options(
            load_only(
                ContentReport.id,
                ContentReport.target_type,
                ContentReport.target_id,
                ContentReport.reason_code,
                ContentReport.description,
                ContentReport.status,
                ContentReport.created_at,
            )
        )
        .where(ContentReport.reporter_id == current_user.id)
        .order_by(ContentReport.created_at.desc())
    ).all()
    reports_data = [
        {
            "id": rep.id,
            "target_type": rep.target_type,
            "target_id": rep.target_id,
            "reason_code": rep.reason_code,
            "description": rep.description,
            "status": rep.status,
            "created_at": rep.created_at.isoformat() if rep.created_at else None,
        }
        for rep in reports
    ]

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        action="privacy.data_exported",
        target_type="user",
        target_id=current_user.id,
        ip_address=client_ip,
    )
    db.commit()

    return PrivacyDataExportResponse(
        exported_at=utc_now(),
        profile=profile_data,
        stores=stores_data,
        orders=orders_data,
        smart_filters=smart_filters_data,
        waitlist_items=waitlist_data,
        questions=questions_data,
        reviews=reviews_data,
        reports=reports_data,
    )


def delete_and_anonymize_account(
    db: Session,
    *,
    current_user_id: int,
    access_payload: TokenPayload,
    payload: DeleteAccountRequest,
    client_ip: str | None = None,
) -> DeleteAccountResponse:
    """Parola teyidiyle kişisel verileri anonimleştirir, sipariş bütünlüğünü korur ve tüm token'ları iptal eder."""
    user = db.scalars(
        select(User)
        .options(
            load_only(
                User.id,
                User.email,
                User.password_hash,
                User.full_name,
                User.phone,
                User.role,
                User.is_active,
                User.token_version,
            )
        )
        .where(User.id == current_user_id)
    ).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kullanıcı hesabı bulunamadı.",
        )

    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mevcut parolanız hatalı. Hesap silme işlemi güvenlik nedeniyle iptal edildi.",
        )

    # Kişisel tanımlayıcı verileri güvenli biçimde anonimleştir (geçmiş sipariş bütünlüğü korunur)
    anon_suffix = uuid4().hex[:10]
    user.email = f"deleted_user_{user.id}_{anon_suffix}@anonymized.pazarist.com"
    user.full_name = "Anonim Kullanıcı"
    user.phone = None
    user.password_hash = hash_password(f"Deleted_{uuid4().hex}9!")
    user.is_active = False
    user.token_version += 1

    # Kullanıcının mağazaları varsa yayından kaldır ve iletişim bilgilerini anonimleştir
    owned_stores = db.scalars(
        select(Store)
        .options(load_only(Store.id, Store.slug, Store.is_published, Store.phone, Store.address))
        .where(Store.owner_id == user.id)
    ).all()
    slugs_to_invalidate: list[str] = []
    for store in owned_stores:
        store.is_published = False
        store.phone = None
        store.address = "Anonimleştirilmiş adres"
        slugs_to_invalidate.append(store.slug)

    # Aktif sepeti temizle
    cart_id = db.scalar(select(Cart.id).where(Cart.user_id == user.id))
    if cart_id is not None:
        db.execute(delete(CartItem).where(CartItem.cart_id == cart_id))

    # Kişiye özel kayıtları sil, açık taleplerini kapat
    for personal in (FavoriteStore, FavoriteProduct, StockAlert, SavingsGoal, UserBudget, PasswordReset):
        db.execute(
            delete(personal)
            .where(personal.user_id == user.id)
            .execution_options(synchronize_session=False)
        )
    db.execute(
        update(DemandRequest)
        .where(DemandRequest.user_id == user.id, DemandRequest.status == "acik")
        .values(status="kapali")
        .execution_options(synchronize_session=False)
    )

    # Mevcut erişim anahtarını iptal listesine ekle (token_version artışı tüm eski JWT'leri geçersiz kılar)
    revoke_token(db, payload=access_payload, reason="account_deleted")

    record_audit_log(
        db,
        actor_user_id=user.id,
        action="privacy.account_deleted",
        target_type="user",
        target_id=user.id,
        ip_address=client_ip,
        metadata={"anonymized": True, "tokens_revoked": True},
    )
    db.commit()

    if slugs_to_invalidate:
        invalidate_store_cache(*slugs_to_invalidate)
        invalidate_search_cache()

    return DeleteAccountResponse(
        user_id=user.id,
        anonymized=True,
        tokens_revoked=True,
        message=(
            "Hesabınız KVKK kapsamında güvenli biçimde anonimleştirildi ve "
            "tüm aktif oturumlarınız sonlandırıldı."
        ),
    )
