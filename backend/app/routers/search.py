"""Konum Referansları, Konum Bazlı Esnaf Keşfi ve Çok Kriterli Ürün Arama uç noktaları."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.schemas.search import (
    LocationCityItem,
    LocationDistrictItem,
    LocationNeighborhoodItem,
    ProductSearchQuery,
    ProductSearchResponse,
    StoreDiscoverQuery,
    StoreDiscoverResponse,
)
from app.services.search_service import (
    discover_stores,
    list_cities,
    list_districts,
    list_neighborhoods,
    search_products,
)

locations_router = APIRouter(prefix="/api/v1/locations", tags=["Konum Referansları"])
discover_router = APIRouter(prefix="/api/v1/discover", tags=["Esnaf Keşfi"])
search_router = APIRouter(prefix="/api/v1/search", tags=["Ürün Arama ve Filtreleme"])


# ---------------------------------------------------------------------------
# 1. Konum Referans Uç Noktaları (İl / İlçe / Mahalle)
# ---------------------------------------------------------------------------


@locations_router.get(
    "/cities",
    response_model=ApiResponse[list[LocationCityItem]],
    summary="Aktif illeri ve aktif yerel esnaf sayılarını TTL önbellekle listeler",
)
def list_cities_endpoint(
    db: Session = Depends(get_db),
) -> ApiResponse[list[LocationCityItem]]:
    items = list_cities(db)
    message = (
        "Aktif iller başarıyla listelendi."
        if items
        else "Henüz kayıtlı il bilgisi bulunmuyor."
    )
    return ApiResponse[list[LocationCityItem]](
        success=True,
        message=message,
        data=items,
    )


@locations_router.get(
    "/districts",
    response_model=ApiResponse[list[LocationDistrictItem]],
    summary="Seçilen ile bağlı ilçeleri TTL önbellekle listeler",
)
def list_districts_endpoint(
    city: str = Query(
        ...,
        min_length=2,
        max_length=60,
        description="İlçeleri listelenecek il adı",
    ),
    db: Session = Depends(get_db),
) -> ApiResponse[list[LocationDistrictItem]]:
    items = list_districts(db, city=city)
    message = (
        f"{city.strip()} ili için ilçeler başarıyla listelendi."
        if items
        else f"{city.strip()} ili için kayıtlı ilçe bulunamadı."
    )
    return ApiResponse[list[LocationDistrictItem]](
        success=True,
        message=message,
        data=items,
    )


@locations_router.get(
    "/neighborhoods",
    response_model=ApiResponse[list[LocationNeighborhoodItem]],
    summary="Seçilen il ve ilçeye bağlı mahalleleri TTL önbellekle listeler",
)
def list_neighborhoods_endpoint(
    city: str = Query(
        ...,
        min_length=2,
        max_length=60,
        description="İl adı",
    ),
    district: str = Query(
        ...,
        min_length=2,
        max_length=60,
        description="İlçe adı",
    ),
    db: Session = Depends(get_db),
) -> ApiResponse[list[LocationNeighborhoodItem]]:
    items = list_neighborhoods(db, city=city, district=district)
    message = (
        f"{district.strip()} / {city.strip()} için mahalleler başarıyla listelendi."
        if items
        else f"{district.strip()} / {city.strip()} için kayıtlı mahalle bulunamadı."
    )
    return ApiResponse[list[LocationNeighborhoodItem]](
        success=True,
        message=message,
        data=items,
    )


# ---------------------------------------------------------------------------
# 2. Konum Bazlı Esnaf Keşfi Uç Noktası
# ---------------------------------------------------------------------------


@discover_router.get(
    "/stores",
    response_model=StoreDiscoverResponse,
    summary="İl/İlçe/Mahalle, teslimat türü ve anahtar kelimeye göre aktif yerel esnafları keşfeder",
)
def discover_stores_endpoint(
    query: Annotated[StoreDiscoverQuery, Query()],
    db: Session = Depends(get_db),
) -> StoreDiscoverResponse:
    return discover_stores(db, query=query)


# ---------------------------------------------------------------------------
# 3. Çok Kriterli Ürün Arama ve Filtreleme Uç Noktası
# ---------------------------------------------------------------------------


@search_router.get(
    "/products",
    response_model=ProductSearchResponse,
    summary="Anahtar kelime, konum, kategori, fiyat aralığı, görünürlük ve stok kriterleriyle ürünleri arar",
)
def search_products_endpoint(
    query: Annotated[ProductSearchQuery, Query()],
    db: Session = Depends(get_db),
) -> ProductSearchResponse:
    return search_products(db, query=query)
