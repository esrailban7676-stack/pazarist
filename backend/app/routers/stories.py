"""Ustanın Hikâyesi / Zanaat Kartları FastAPI yönlendiricileri."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PaginationParams
from app.schemas.story import (
    CraftStoryCreateRequest,
    CraftStoryListResponse,
    CraftStoryResponse,
    CraftStoryUpdateRequest,
)
from app.services.story_service import (
    create_craft_story,
    delete_craft_story,
    list_featured_stories,
    list_merchant_stories,
    list_public_store_stories,
    update_craft_story,
    upload_craft_story_image,
)

merchant_stories_router = APIRouter(
    prefix="/api/v1/stores/me/stories",
    tags=["Ustanın Hikâyesi (Esnaf)"],
)

public_store_stories_router = APIRouter(
    prefix="/api/v1/stores",
    tags=["Ustanın Hikâyesi (Vitrin)"],
)

public_stories_router = APIRouter(
    prefix="/api/v1/stories",
    tags=["Ustanın Hikâyesi (Vitrin)"],
)


@merchant_stories_router.post(
    "",
    response_model=ApiResponse[CraftStoryResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Esnafın mağazasına yeni bir zanaat hikâyesi kartı ekler",
)
def create_my_story_endpoint(
    payload: CraftStoryCreateRequest,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[CraftStoryResponse]:
    story = create_craft_story(db, current_user=current_user, payload=payload)
    return ApiResponse[CraftStoryResponse](
        success=True,
        message="Zanaat hikâyeniz başarıyla eklendi.",
        data=story,
    )


@merchant_stories_router.get(
    "",
    response_model=CraftStoryListResponse,
    summary="Esnafın kendi mağazasındaki zanaat hikâyelerini listeler",
)
def list_my_stories_endpoint(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> CraftStoryListResponse:
    items, meta = list_merchant_stories(
        db, current_user=current_user, pagination=pagination
    )
    message = (
        "Mağazanıza ait zanaat hikâyeleri listelendi."
        if items
        else "Henüz bir zanaat hikâyesi eklemediniz."
    )
    return CraftStoryListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@merchant_stories_router.patch(
    "/{story_id}",
    response_model=ApiResponse[CraftStoryResponse],
    summary="Esnafın kendi zanaat hikâyesini günceller",
)
def update_my_story_endpoint(
    story_id: int,
    payload: CraftStoryUpdateRequest,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[CraftStoryResponse]:
    story = update_craft_story(
        db, current_user=current_user, story_id=story_id, payload=payload
    )
    return ApiResponse[CraftStoryResponse](
        success=True,
        message="Zanaat hikâyeniz güncellendi.",
        data=story,
    )


@merchant_stories_router.delete(
    "/{story_id}",
    response_model=ApiResponse[None],
    summary="Esnafın kendi zanaat hikâyesini siler",
)
def delete_my_story_endpoint(
    story_id: int,
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[None]:
    delete_craft_story(db, current_user=current_user, story_id=story_id)
    return ApiResponse[None](
        success=True,
        message="Zanaat hikâyesi silindi.",
        data=None,
    )


@merchant_stories_router.post(
    "/{story_id}/image",
    response_model=ApiResponse[CraftStoryResponse],
    summary="Zanaat hikâyesi kartına güvenli WebP görsel yükler",
)
async def upload_my_story_image_endpoint(
    story_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("esnaf")),
    db: Session = Depends(get_db),
) -> ApiResponse[CraftStoryResponse]:
    story = await upload_craft_story_image(
        db, current_user=current_user, story_id=story_id, upload_file=file
    )
    return ApiResponse[CraftStoryResponse](
        success=True,
        message="Hikâye görseli güvenli biçimde yüklendi ve WebP formatına dönüştürüldü.",
        data=story,
    )


@public_store_stories_router.get(
    "/{slug}/stories",
    response_model=CraftStoryListResponse,
    summary="Mağazanın herkese açık zanaat hikâyelerini TTL önbellekli ve sayfalı listeler",
)
def list_public_store_stories_endpoint(
    slug: str,
    pagination: PaginationParams = Depends(),
    db: Session = Depends(get_db),
) -> CraftStoryListResponse:
    items, meta = list_public_store_stories(db, slug=slug, pagination=pagination)
    message = (
        "Dükkânın zanaat hikâyeleri listelendi."
        if items
        else "Bu mağaza henüz bir zanaat hikâyesi paylaşmamış."
    )
    return CraftStoryListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )


@public_stories_router.get(
    "/featured",
    response_model=CraftStoryListResponse,
    summary="Öne çıkan zanaat hikâyelerini TTL önbellekli ve sayfalı listeler",
)
def list_featured_stories_endpoint(
    pagination: PaginationParams = Depends(),
    db: Session = Depends(get_db),
) -> CraftStoryListResponse:
    items, meta = list_featured_stories(db, pagination=pagination)
    message = (
        "Öne çıkan zanaat hikâyeleri listelendi."
        if items
        else "Henüz yayınlanmış bir zanaat hikâyesi bulunmuyor."
    )
    return CraftStoryListResponse(
        success=True,
        message=message,
        items=items,
        pagination=meta,
    )
