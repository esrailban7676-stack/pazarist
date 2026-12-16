"""MySQL 8.0 / MariaDB 10.4.32 ve SQLite üzerinde Faz 5 arama sorguları için EXPLAIN analiz aracı.

Kullanım:
    cd backend
    python -m app.db.explain_search
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import ClauseElement, Executable

from app.db.session import get_session_factory
from app.schemas.search import ProductSearchQuery, StoreDiscoverQuery
from app.services.search_service import (
    build_discover_stores_statement,
    build_product_search_statement,
)


class Explain(Executable, ClauseElement):
    """SQLAlchemy 2.0 uyumlu, tam parametreli EXPLAIN / EXPLAIN QUERY PLAN ifadesi."""

    inherit_cache = False

    def __init__(self, statement: Any) -> None:
        self.statement = statement


@compiles(Explain, "sqlite")
def _compile_sqlite_explain(element: Explain, compiler: Any, **kw: Any) -> str:
    return "EXPLAIN QUERY PLAN " + compiler.process(element.statement, **kw)


@compiles(Explain)
def _compile_default_explain(element: Explain, compiler: Any, **kw: Any) -> str:
    return "EXPLAIN " + compiler.process(element.statement, **kw)


def run_explain_analysis(
    db: Session,
    *,
    category_id: int = 1,
) -> dict[str, list[dict[str, object]]]:
    """Keşif ve çok kriterli ürün arama sorguları için veritabanı EXPLAIN çıktısını döndürür."""
    discover_stmt = build_discover_stores_statement(
        StoreDiscoverQuery(
            city="İstanbul",
            district="Kadıköy",
            neighborhood="Caferağa",
            verified_only=True,
        )
    )
    product_category_stmt = build_product_search_statement(
        db,
        query=ProductSearchQuery(
            category_id=category_id,
            visibility="vitrin",
            min_price=Decimal("50.00"),
            max_price=Decimal("500.00"),
            in_stock_only=True,
            sort="price_asc",
        ),
    )
    product_combined_stmt = build_product_search_statement(
        db,
        query=ProductSearchQuery(
            category_id=category_id,
            visibility="vitrin",
            min_price=Decimal("50.00"),
            max_price=Decimal("500.00"),
            in_stock_only=True,
            city="İstanbul",
            district="Kadıköy",
            neighborhood="Caferağa",
            sort="price_asc",
        ),
    )

    results: dict[str, list[dict[str, object]]] = {}
    for label, stmt in (
        ("discover_stores", discover_stmt),
        ("search_products_catalog", product_category_stmt),
        ("search_products_combined", product_combined_stmt),
    ):
        rows = db.execute(Explain(stmt)).mappings().all()
        results[label] = [dict(row) for row in rows]

    return results


def main() -> None:
    session_local = get_session_factory()
    with session_local() as db:
        report = run_explain_analysis(db)
        for query_name, rows in report.items():
            print(f"\n=== EXPLAIN: {query_name} ===")
            for row in rows:
                print(row)


if __name__ == "__main__":
    main()
