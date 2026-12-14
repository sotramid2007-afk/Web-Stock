from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Category, Item, Sale, StockMovement, User
from app.routers.movements import serialize_movement
from app.routers.sales import build_sales_payment_summary
from app.schemas import (
    CategoryDistributionPoint,
    DashboardKPIs,
    DashboardOverviewOut,
    TrendPoint,
)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewOut)
def get_dashboard_overview(
    days: int = Query(default=30, ge=7, le=90),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = db.execute(select(Item).where(Item.is_active.is_(True))).scalars().all()

    total_skus = len(items)
    total_units = sum(item.quantity for item in items)
    total_inventory_value = round(sum(float(item.cost_price) * item.quantity for item in items), 2)
    total_retail_value = round(sum(float(item.selling_price) * item.quantity for item in items), 2)
    out_of_stock_count = sum(1 for item in items if item.quantity <= 0)
    low_stock_count = sum(1 for item in items if 0 < item.quantity <= item.reorder_level)
    in_stock_count = sum(1 for item in items if item.quantity > item.reorder_level)

    kpis = DashboardKPIs(
        total_skus=total_skus,
        total_units=total_units,
        total_inventory_value=total_inventory_value,
        total_retail_value=total_retail_value,
        low_stock_count=low_stock_count,
        out_of_stock_count=out_of_stock_count,
        in_stock_count=in_stock_count,
    )

    cat_rows = db.execute(
        select(
            Category.id,
            Category.name,
            func.count(Item.id),
            func.coalesce(func.sum(Item.quantity), 0),
            func.coalesce(func.sum(Item.quantity * Item.cost_price), 0),
        )
        .outerjoin(Item, (Item.category_id == Category.id) & (Item.is_active.is_(True)))
        .group_by(Category.id, Category.name)
        .order_by(func.coalesce(func.sum(Item.quantity), 0).desc(), Category.name.asc())
    ).all()

    category_distribution = [
        CategoryDistributionPoint(
            category_id=cat_id,
            category_name=cat_name,
            item_count=int(item_count or 0),
            total_units=int(cat_units or 0),
            total_value=round(float(cat_val or 0.0), 2),
        )
        for cat_id, cat_name, item_count, cat_units, cat_val in cat_rows
    ]

    today = datetime.now(timezone.utc).date()
    start_day = today - timedelta(days=days - 1)
    start_dt = datetime(start_day.year, start_day.month, start_day.day, tzinfo=timezone.utc)

    trend_movements = (
        db.execute(
            select(StockMovement).where(StockMovement.created_at >= start_dt)
        )
        .scalars()
        .all()
    )

    buckets = defaultdict(lambda: {"stock_in": 0, "stock_out": 0, "adjustments": 0})
    for m in trend_movements:
        day_key = m.created_at.strftime("%Y-%m-%d")
        if m.movement_type == "stock_in":
            buckets[day_key]["stock_in"] += abs(m.quantity_change)
        elif m.movement_type == "stock_out":
            buckets[day_key]["stock_out"] += abs(m.quantity_change)
        else:
            buckets[day_key]["adjustments"] += m.quantity_change

    stock_trends_30d = []
    for offset in range(days):
        current_day = start_day + timedelta(days=offset)
        key = current_day.strftime("%Y-%m-%d")
        stock_trends_30d.append(
            TrendPoint(
                date=key,
                stock_in=buckets[key]["stock_in"],
                stock_out=buckets[key]["stock_out"],
                adjustments=buckets[key]["adjustments"],
            )
        )

    recent = (
        db.execute(
            select(StockMovement)
            .options(
                joinedload(StockMovement.item),
                joinedload(StockMovement.user),
                joinedload(StockMovement.sale),
            )
            .order_by(desc(StockMovement.created_at), desc(StockMovement.id))
            .limit(10)
        )
        .scalars()
        .all()
    )

    all_sales = (
        db.execute(select(Sale).options(selectinload(Sale.items)))
        .scalars()
        .all()
    )
    sales_summary = build_sales_payment_summary(all_sales)

    return DashboardOverviewOut(
        kpis=kpis,
        category_distribution=category_distribution,
        stock_trends_30d=stock_trends_30d,
        recent_movements=[serialize_movement(m) for m in recent],
        sales_summary=sales_summary,
    )
