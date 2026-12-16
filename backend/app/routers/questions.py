"""Esnaf-Müşteri ürün soru-cevap uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationParams
from app.schemas.engagement import (
    QuestionAnswerRequest,
    QuestionCreateRequest,
    QuestionResponse,
    QuestionStatus,
)
from app.services.question_service import (
    answer_merchant_question,
    create_product_question,
    list_customer_questions,
    list_merchant_store_questions,
    list_public_product_questions,
)

product_questions_router = APIRouter(
    prefix="/api/v1/products",
    tags=["Ürün Soru-Cevap"],
)
merchant_questions_router = APIRouter(
    prefix="/api/v1/stores/me/questions",
    tags=["Esnaf Soru Yönetimi"],
)
customer_questions_router = APIRouter(
    prefix="/api/v1/questions",
    tags=["Müşteri Soruları"],
)


@product_questions_router.post(
    "/{product_id}/questions",
    response_model=ApiResponse[QuestionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Müşteri tarafından ürün veya arka raf detayı hakkında esnafa soru gönderir",
)
def create_product_question_endpoint(
    payload: QuestionCreateRequest,
    product_id: int = Path(..., ge=1, description="Soru sorulacak ürün kimliği"),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> ApiResponse[QuestionResponse]:
    question = create_product_question(
        db,
        current_user=current_user,
        product_id=product_id,
        payload=payload,
    )
    return ApiResponse[QuestionResponse](
        success=True,
        message="Sorunuz esnafa iletildi. Yanıtlandığında bildirim alacaksınız.",
        data=question,
    )


@product_questions_router.get(
    "/{product_id}/questions",
    response_model=PaginatedResponse[QuestionResponse],
    summary="Ürüne ait yanıtlanmış ve herkese açık soruları sayfalı listeler",
)
def list_public_product_questions_endpoint(
    product_id: int = Path(..., ge=1, description="Ürün kimliği"),
    pagination: PaginationParams = Depends(),
    db: Session = Depends(get_db),
) -> PaginatedResponse[QuestionResponse]:
    items, meta = list_public_product_questions(
        db,
        product_id=product_id,
        pagination=pagination,
    )
    message = (
        "Ürün soruları başarıyla listelendi."
        if items
        else "Bu ürün için henüz herkese açık yanıtlanmış soru bulunmuyor."
    )
    return PaginatedResponse[QuestionResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_questions_router.get(
    "",
    response_model=PaginatedResponse[QuestionResponse],
    summary="Esnafın mağazasına gelen soruları durum filtresiyle sayfalı listeler",
)
def list_merchant_questions_endpoint(
    status_filter: QuestionStatus | None = Query(
        default=None,
        alias="status",
        description="Durum filtresi: yanit_bekleyen | yanitlandi",
    ),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[QuestionResponse]:
    items, meta = list_merchant_store_questions(
        db,
        current_user=current_user,
        pagination=pagination,
        status_filter=status_filter,
    )
    message = (
        "Mağazanıza gelen sorular listelendi."
        if items
        else "Seçilen kritere uygun ürün sorusu bulunmuyor."
    )
    return PaginatedResponse[QuestionResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_questions_router.patch(
    "/{question_id}/answer",
    response_model=ApiResponse[QuestionResponse],
    summary="Esnaf tarafından ürün sorusunu yanıtlar",
)
def answer_merchant_question_endpoint(
    payload: QuestionAnswerRequest,
    question_id: int = Path(..., ge=1, description="Yanıtlanacak soru kimliği"),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[QuestionResponse]:
    question = answer_merchant_question(
        db,
        current_user=current_user,
        question_id=question_id,
        payload=payload,
    )
    return ApiResponse[QuestionResponse](
        success=True,
        message="Soruya yanıtınız kaydedildi ve müşteriye bildirim gönderildi.",
        data=question,
    )


@customer_questions_router.get(
    "/me",
    response_model=PaginatedResponse[QuestionResponse],
    summary="Müşterinin sorduğu tüm soruları ve esnaf yanıtlarını sayfalı listeler",
)
def list_customer_questions_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("musteri")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[QuestionResponse]:
    items, meta = list_customer_questions(
        db,
        current_user=current_user,
        pagination=pagination,
    )
    message = (
        "Sorduğunuz sorular başarıyla listelendi."
        if items
        else "Henüz hiçbir ürün hakkında soru sormadınız."
    )
    return PaginatedResponse[QuestionResponse](
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )
