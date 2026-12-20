"""Değiştirilemez denetim kayıtları (`audit_logs`) servis katmanı."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, load_only

from app.models.security import AuditLog
from app.models.user import User
from app.schemas.common import PaginationMeta, PaginationParams
from app.schemas.security import AuditLogItemResponse


def record_audit_log(
    db: Session,
    *,
    actor_user_id: int | None,
    action: str,
    target_type: str | None = None,
    target_id: int | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Denetim kaydını mevcut veritabanı oturumuna ekler (commit çağıran tarafından yönetilir)."""
    serialized_meta = (
        json.dumps(metadata, ensure_ascii=False, separators=(",", ":"))
        if metadata
        else None
    )
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        ip_address=ip_address,
        metadata_json=serialized_meta,
    )
    db.add(entry)
    return entry


def _parse_metadata(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def list_audit_logs_for_admin(
    db: Session,
    *,
    pagination: PaginationParams,
    action: str | None = None,
    actor_user_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[list[AuditLogItemResponse], PaginationMeta]:
    """Admin için filtrelenebilir ve sayfalı denetim kayıtlarını döndürür."""
    filters = []
    if action:
        filters.append(AuditLog.action == action.strip())
    if actor_user_id is not None:
        filters.append(AuditLog.actor_user_id == actor_user_id)
    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        filters.append(AuditLog.created_at >= start_dt)
    if date_to is not None:
        end_dt = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        filters.append(AuditLog.created_at <= end_dt)

    count_stmt = select(func.count(AuditLog.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total_items = int(db.scalar(count_stmt) or 0)

    items_stmt = (
        select(AuditLog)
        .options(
            load_only(
                AuditLog.id,
                AuditLog.actor_user_id,
                AuditLog.action,
                AuditLog.target_type,
                AuditLog.target_id,
                AuditLog.ip_address,
                AuditLog.metadata_json,
                AuditLog.created_at,
            )
        )
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    if filters:
        items_stmt = items_stmt.where(*filters)

    logs = db.scalars(items_stmt).all()

    actor_ids = {log.actor_user_id for log in logs if log.actor_user_id is not None}
    actor_emails: dict[int, str] = {}
    if actor_ids:
        rows = db.execute(
            select(User.id, User.email).where(User.id.in_(actor_ids))
        ).all()
        actor_emails = {int(row[0]): str(row[1]) for row in rows}

    items = [
        AuditLogItemResponse(
            id=log.id,
            actor_user_id=log.actor_user_id,
            actor_email=(
                actor_emails.get(log.actor_user_id)
                if log.actor_user_id is not None
                else None
            ),
            action=log.action,
            target_type=log.target_type,
            target_id=log.target_id,
            ip_address=log.ip_address,
            metadata=_parse_metadata(log.metadata_json),
            created_at=log.created_at,
        )
        for log in logs
    ]

    meta = PaginationMeta.from_query(
        page=pagination.page,
        limit=pagination.limit,
        total_items=total_items,
    )
    return items, meta
