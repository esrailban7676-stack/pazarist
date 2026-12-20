"""Reklamsız, manipülasyonsuz Bilinçli Komşu Profili Pydantic 2.10.3 yanıt şemaları."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class NeighborBadgeResponse(BaseModel):
    """Tekil Bilinçli Komşu rozet kartı."""

    model_config = ConfigDict(from_attributes=True)

    badge_code: str
    badge_name: str
    description: str
    criteria_note: str
    progress_current: int
    progress_target: int
    is_earned: bool
    earned_at: datetime | None = None


class NeighborSummaryStats(BaseModel):
    """Kullanıcının bilinçli ve yerel davranış istatistikleri."""

    waitlist_total: int
    waitlist_abandoned: int
    estimated_saved_amount: Decimal
    pickup_orders_count: int
    local_delivery_orders_count: int
    repair_preference_count: int
    solidarity_contribution_count: int


class NeighborProfileSummaryResponse(BaseModel):
    """Bilinçli Komşu Profili tam özet yanıtı."""

    user_id: int
    full_name: str
    role: str
    earned_badges_count: int
    total_badges_count: int
    neighbor_manifesto: str
    stats: NeighborSummaryStats
    badges: list[NeighborBadgeResponse]
