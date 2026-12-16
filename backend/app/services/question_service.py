"""Esnaf-Müşteri ürün soru-cevap servisleri."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.db.base import utc_now
from app.models.catalog import Product
from app.models.engagement import Question
from app.models.store import Store
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.engagement import (
    QuestionAnswerRequest,
    QuestionCreateRequest,
    QuestionResponse,
    QuestionStatus,
)
from app.services.notification_service import (
    notify_question_answered,
    notify_question_created,
)

PUBLIC_PRODUCT_VISIBILITIES: tuple[str, ...] = ("vitrin", "arka_raf")


def _row_to_question_response(row: object) -> QuestionResponse:
    q_status: QuestionStatus = (
        "yanitlandi" if getattr(row, "status") == "yanitlandi" else "yanit_bekleyen"
    )
    return QuestionResponse(
        id=row.id,
        product_id=row.product_id,
        product_name=row.product_name,
        product_slug=row.product_slug,
        store_id=row.store_id,
        store_name=row.store_name,
        store_slug=row.store_slug,
        user_id=row.user_id,
        customer_name=row.customer_name,
        question_text=row.question_text,
        answer_text=row.answer_text,
        is_public=row.is_public,
        status=q_status,
        answered_at=row.answered_at,
        created_at=row.created_at,
    )


def _fetch_question_detail_by_id(db: Session, *, question_id: int) -> QuestionResponse:
    row = db.execute(
        select(
            Question.id,
            Question.product_id,
            Product.name.label("product_name"),
            Product.slug.label("product_slug"),
            Question.store_id,
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
            Question.user_id,
            User.full_name.label("customer_name"),
            Question.question_text,
            Question.answer_text,
            Question.is_public,
            Question.status,
            Question.answered_at,
            Question.created_at,
        )
        .join(Product, Product.id == Question.product_id)
        .join(Store, Store.id == Question.store_id)
        .join(User, User.id == Question.user_id)
        .where(Question.id == question_id)
    ).first()
    assert row is not None
    return _row_to_question_response(row)


def _list_questions_by_filters(
    db: Session,
    *,
    filters: list[object],
    pagination: PaginationParams,
) -> tuple[list[QuestionResponse], PaginationMeta]:
    total_items = int(
        db.scalar(select(func.count(Question.id)).where(*filters)) or 0
    )

    rows = db.execute(
        select(
            Question.id,
            Question.product_id,
            Product.name.label("product_name"),
            Product.slug.label("product_slug"),
            Question.store_id,
            Store.name.label("store_name"),
            Store.slug.label("store_slug"),
            Question.user_id,
            User.full_name.label("customer_name"),
            Question.question_text,
            Question.answer_text,
            Question.is_public,
            Question.status,
            Question.answered_at,
            Question.created_at,
        )
        .join(Product, Product.id == Question.product_id)
        .join(Store, Store.id == Question.store_id)
        .join(User, User.id == Question.user_id)
        .where(*filters)
        .order_by(Question.created_at.desc(), Question.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    ).all()

    items = [_row_to_question_response(row) for row in rows]
    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta


def create_product_question(
    db: Session,
    *,
    current_user: User,
    product_id: int,
    payload: QuestionCreateRequest,
) -> QuestionResponse:
    """Müşterinin ürün veya arka raf detayı hakkında esnafa soru göndermesini sağlar."""
    product_row = db.execute(
        select(
            Product.id,
            Product.name,
            Product.store_id,
            Product.visibility_status,
            Product.is_deleted,
            Store.owner_id.label("store_owner_id"),
            Store.is_published,
            Store.verification_status,
        )
        .join(Store, Store.id == Product.store_id)
        .where(Product.id == product_id)
    ).first()

    if (
        product_row is None
        or product_row.is_deleted
        or product_row.visibility_status not in PUBLIC_PRODUCT_VISIBILITIES
        or not product_row.is_published
        or product_row.verification_status != "onaylandi"
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Soru sormak istediğiniz ürün bulunamadı veya şu anda satışa açık değil.",
        )

    question = Question(
        product_id=product_row.id,
        store_id=product_row.store_id,
        user_id=current_user.id,
        question_text=payload.question_text,
        answer_text=None,
        is_public=False,
        status="yanit_bekleyen",
        answered_at=None,
    )
    db.add(question)
    db.flush()

    notify_question_created(
        db,
        merchant_user_id=product_row.store_owner_id,
        question_id=question.id,
        product_name=product_row.name,
    )
    db.commit()

    return _fetch_question_detail_by_id(db, question_id=question.id)


def list_public_product_questions(
    db: Session,
    *,
    product_id: int,
    pagination: PaginationParams,
) -> tuple[list[QuestionResponse], PaginationMeta]:
    """Ürünün yalnızca esnaf tarafından yanıtlanıp herkese açık işaretlenen sorularını listeler."""
    product_exists = db.scalar(
        select(Product.id)
        .join(Store, Store.id == Product.store_id)
        .where(
            Product.id == product_id,
            Product.is_deleted.is_(False),
            Product.visibility_status.in_(PUBLIC_PRODUCT_VISIBILITIES),
            Store.is_published.is_(True),
            Store.verification_status == "onaylandi",
        )
    )
    if product_exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Soruları listelenecek ürün bulunamadı.",
        )

    return _list_questions_by_filters(
        db,
        filters=[
            Question.product_id == product_id,
            Question.status == "yanitlandi",
            Question.is_public.is_(True),
        ],
        pagination=pagination,
    )


def _get_owned_store_id(db: Session, *, current_user: User) -> int:
    store_id = db.scalar(select(Store.id).where(Store.owner_id == current_user.id))
    if store_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Henüz bir mağaza profiliniz bulunmuyor.",
        )
    return int(store_id)


def list_merchant_store_questions(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
    status_filter: QuestionStatus | None = None,
) -> tuple[list[QuestionResponse], PaginationMeta]:
    """Esnafın mağazasına gelen soruları durum filtresiyle sayfalı olarak listeler."""
    store_id = _get_owned_store_id(db, current_user=current_user)
    filters: list[object] = [Question.store_id == store_id]
    if status_filter is not None:
        filters.append(Question.status == status_filter)
    return _list_questions_by_filters(db, filters=filters, pagination=pagination)


def answer_merchant_question(
    db: Session,
    *,
    current_user: User,
    question_id: int,
    payload: QuestionAnswerRequest,
) -> QuestionResponse:
    """Esnafın kendi mağazasına ait bir soruyu yanıtlamasını ve müşteriye bildirim gitmesini sağlar."""
    store_id = _get_owned_store_id(db, current_user=current_user)
    question = db.scalars(
        select(Question)
        .options(
            load_only(
                Question.id,
                Question.product_id,
                Question.store_id,
                Question.user_id,
                Question.answer_text,
                Question.is_public,
                Question.status,
                Question.answered_at,
            )
        )
        .where(Question.id == question_id)
    ).first()

    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Yanıtlamak istediğiniz soru kaydı bulunamadı.",
        )

    if question.store_id != store_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Başka bir mağazaya ait soruyu yanıtlama yetkiniz bulunmuyor.",
        )

    product_info = db.execute(
        select(Product.name, Product.slug).where(Product.id == question.product_id)
    ).first()

    question.answer_text = payload.answer_text
    question.is_public = payload.is_public
    question.status = "yanitlandi"
    question.answered_at = utc_now()

    if product_info is not None:
        notify_question_answered(
            db,
            customer_user_id=question.user_id,
            product_id=question.product_id,
            product_slug=product_info.slug,
            product_name=product_info.name,
        )

    db.commit()
    return _fetch_question_detail_by_id(db, question_id=question.id)


def list_customer_questions(
    db: Session,
    *,
    current_user: User,
    pagination: PaginationParams,
) -> tuple[list[QuestionResponse], PaginationMeta]:
    """Müşterinin sorduğu tüm soruları ve esnaf yanıtlarını sayfalı olarak listeler."""
    return _list_questions_by_filters(
        db,
        filters=[Question.user_id == current_user.id],
        pagination=pagination,
    )
