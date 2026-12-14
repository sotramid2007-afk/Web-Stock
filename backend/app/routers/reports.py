import csv
import io
from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Customer, Item, Sale, SaleItem, StockMovement, User
from app.routers.items import _csv_safe, serialize_item
from app.routers.movements import _parse_date_bounds, serialize_movement
from app.routers.sales import (
    _apply_sales_filters,
    _parse_date_range,
    build_sales_payment_summary,
    serialize_sale,
)
from app.schemas import (
    AlertsSummaryOut,
    LowStockAlertItem,
    MovementReportOut,
    MovementReportSummary,
    SalesReportOut,
    TrendPoint,
    ValuationCategoryRow,
    ValuationReportOut,
)

router = APIRouter(prefix="/api/reports", tags=["Alerts & Reports"])


@router.get("/alerts", response_model=AlertsSummaryOut)
def get_low_stock_alerts(
    severity: Optional[str] = Query(default=None, pattern="^(out_of_stock|low_stock)$"),
    category_id: Optional[int] = Query(default=None),
    supplier_id: Optional[int] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Item)
        .options(joinedload(Item.category), joinedload(Item.supplier))
        .where(Item.is_active.is_(True), Item.quantity <= Item.reorder_level)
        .order_by(Item.quantity.asc(), (Item.reorder_level - Item.quantity).desc())
    )
    if severity == "out_of_stock":
        stmt = stmt.where(Item.quantity <= 0)
    elif severity == "low_stock":
        stmt = stmt.where(Item.quantity > 0, Item.quantity <= Item.reorder_level)
    if category_id is not None:
        stmt = stmt.where(Item.category_id == category_id)
    if supplier_id is not None:
        stmt = stmt.where(Item.supplier_id == supplier_id)

    items = db.execute(stmt).scalars().all()

    alert_items = []
    out_of_stock_count = 0
    low_stock_count = 0
    estimated_total_restock_cost = 0.0

    for item in items:
        if item.quantity <= 0:
            out_of_stock_count += 1
        else:
            low_stock_count += 1

        deficit = max(0, item.reorder_level - item.quantity)
        # Suggested reorder brings inventory comfortably to 2x reorder level (min 10)
        target_stock = max(item.reorder_level * 2, item.reorder_level + 10)
        suggested_qty = max(1, target_stock - item.quantity)
        cost = float(item.cost_price)
        restock_cost = round(suggested_qty * cost, 2)
        estimated_total_restock_cost += restock_cost

        alert_items.append(
            LowStockAlertItem(
                id=item.id,
                sku=item.sku,
                name=item.name,
                category_id=item.category_id,
                category_name=item.category.name if item.category else "Uncategorized",
                supplier_id=item.supplier_id,
                supplier_name=item.supplier.name if item.supplier else "Unknown",
                supplier_contact=item.supplier.contact_name if item.supplier else "",
                supplier_phone=item.supplier.phone if item.supplier else None,
                supplier_email=item.supplier.email if item.supplier else None,
                quantity=item.quantity,
                reorder_level=item.reorder_level,
                deficit=deficit,
                suggested_reorder_qty=suggested_qty,
                unit=item.unit,
                cost_price=round(cost, 2),
                estimated_restock_cost=restock_cost,
                image_url=item.image_url,
                stock_status=item.stock_status,
                updated_at=item.updated_at,
            )
        )

    return AlertsSummaryOut(
        total_alerts=len(alert_items),
        out_of_stock_count=out_of_stock_count,
        low_stock_count=low_stock_count,
        estimated_total_restock_cost=round(estimated_total_restock_cost, 2),
        items=alert_items,
    )


def _query_valuation_items(
    db: Session,
    category_id: Optional[int],
    supplier_id: Optional[int],
    stock_status: Optional[str],
    start_date: Optional[str],
    end_date: Optional[str],
    include_archived: bool = False,
):
    start_dt, end_dt = _parse_date_bounds(start_date, end_date)
    stmt = (
        select(Item)
        .options(joinedload(Item.category), joinedload(Item.supplier))
        .order_by((Item.quantity * Item.cost_price).desc(), Item.name.asc())
    )
    if not include_archived:
        stmt = stmt.where(Item.is_active.is_(True))
    if category_id is not None:
        stmt = stmt.where(Item.category_id == category_id)
    if supplier_id is not None:
        stmt = stmt.where(Item.supplier_id == supplier_id)
    if stock_status == "out_of_stock":
        stmt = stmt.where(Item.quantity <= 0)
    elif stock_status == "low_stock":
        stmt = stmt.where(Item.quantity > 0, Item.quantity <= Item.reorder_level)
    elif stock_status == "in_stock":
        stmt = stmt.where(Item.quantity > Item.reorder_level)
    if start_dt is not None:
        stmt = stmt.where(Item.updated_at >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(Item.updated_at <= end_dt)
    return db.execute(stmt).scalars().all()


@router.get("/valuation", response_model=ValuationReportOut)
def get_valuation_report(
    category_id: Optional[int] = Query(default=None),
    supplier_id: Optional[int] = Query(default=None),
    stock_status: Optional[str] = Query(
        default=None, pattern="^(in_stock|low_stock|out_of_stock)$"
    ),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = _query_valuation_items(
        db, category_id, supplier_id, stock_status, start_date, end_date
    )

    cat_agg = defaultdict(
        lambda: {
            "category_name": "",
            "sku_count": 0,
            "total_units": 0,
            "cost_value": 0.0,
            "retail_value": 0.0,
        }
    )

    total_units = 0
    total_cost = 0.0
    total_retail = 0.0

    for item in items:
        cost_val = float(item.cost_price) * item.quantity
        retail_val = float(item.selling_price) * item.quantity
        total_units += item.quantity
        total_cost += cost_val
        total_retail += retail_val

        bucket = cat_agg[item.category_id]
        bucket["category_name"] = item.category.name if item.category else "Uncategorized"
        bucket["sku_count"] += 1
        bucket["total_units"] += item.quantity
        bucket["cost_value"] += cost_val
        bucket["retail_value"] += retail_val

    by_category = []
    for cid, data in sorted(cat_agg.items(), key=lambda pair: pair[1]["cost_value"], reverse=True):
        profit = data["retail_value"] - data["cost_value"]
        margin = (profit / data["retail_value"] * 100.0) if data["retail_value"] > 0 else 0.0
        by_category.append(
            ValuationCategoryRow(
                category_id=cid,
                category_name=data["category_name"],
                sku_count=data["sku_count"],
                total_units=data["total_units"],
                cost_value=round(data["cost_value"], 2),
                retail_value=round(data["retail_value"], 2),
                potential_profit=round(profit, 2),
                margin_percent=round(margin, 1),
            )
        )

    total_profit = total_retail - total_cost
    avg_margin = (total_profit / total_retail * 100.0) if total_retail > 0 else 0.0

    return ValuationReportOut(
        generated_at=datetime.now(timezone.utc),
        total_skus=len(items),
        total_units=total_units,
        total_cost_value=round(total_cost, 2),
        total_retail_value=round(total_retail, 2),
        total_potential_profit=round(total_profit, 2),
        average_margin_percent=round(avg_margin, 1),
        by_category=by_category,
        items=[serialize_item(item) for item in items],
    )


@router.get("/valuation/csv")
def export_valuation_csv(
    category_id: Optional[int] = Query(default=None),
    supplier_id: Optional[int] = Query(default=None),
    stock_status: Optional[str] = Query(
        default=None, pattern="^(in_stock|low_stock|out_of_stock)$"
    ),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = _query_valuation_items(
        db, category_id, supplier_id, stock_status, start_date, end_date
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "SKU",
            "Item Name",
            "Category",
            "Supplier",
            "Quantity",
            "Unit",
            "Cost Price",
            "Selling Price",
            "Cost Valuation",
            "Retail Valuation",
            "Potential Profit",
            "Margin %",
        ]
    )
    for item in items:
        cost = float(item.cost_price)
        sell = float(item.selling_price)
        cost_val = cost * item.quantity
        retail_val = sell * item.quantity
        profit = retail_val - cost_val
        margin = (profit / retail_val * 100.0) if retail_val > 0 else 0.0
        writer.writerow(
            [
                _csv_safe(item.sku),
                _csv_safe(item.name),
                _csv_safe(item.category.name if item.category else ""),
                _csv_safe(item.supplier.name if item.supplier else ""),
                item.quantity,
                _csv_safe(item.unit),
                f"{cost:.2f}",
                f"{sell:.2f}",
                f"{cost_val:.2f}",
                f"{retail_val:.2f}",
                f"{profit:.2f}",
                f"{margin:.1f}%",
            ]
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="doudi-valuation-report.csv"'},
    )


def _query_report_movements(
    db: Session,
    start_date: Optional[str],
    end_date: Optional[str],
    movement_type: Optional[str],
    category_id: Optional[int],
    item_id: Optional[int],
):
    start_dt, end_dt = _parse_date_bounds(start_date, end_date)
    stmt = (
        select(StockMovement)
        .join(Item, StockMovement.item_id == Item.id)
        .options(
            joinedload(StockMovement.item),
            joinedload(StockMovement.user),
            joinedload(StockMovement.sale),
        )
        .order_by(desc(StockMovement.created_at), desc(StockMovement.id))
    )
    if start_dt is not None:
        stmt = stmt.where(StockMovement.created_at >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(StockMovement.created_at <= end_dt)
    if movement_type is not None:
        stmt = stmt.where(StockMovement.movement_type == movement_type)
    if category_id is not None:
        stmt = stmt.where(Item.category_id == category_id)
    if item_id is not None:
        stmt = stmt.where(StockMovement.item_id == item_id)
    return db.execute(stmt).scalars().all()


@router.get("/movements", response_model=MovementReportOut)
def get_movement_report(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    movement_type: Optional[str] = Query(
        default=None, pattern="^(stock_in|stock_out|adjustment)$"
    ),
    category_id: Optional[int] = Query(default=None),
    item_id: Optional[int] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    movements = _query_report_movements(
        db, start_date, end_date, movement_type, category_id, item_id
    )

    total_in = 0
    total_out = 0
    net_adj = 0
    daily = defaultdict(lambda: {"stock_in": 0, "stock_out": 0, "adjustments": 0})

    for m in movements:
        day_key = m.created_at.strftime("%Y-%m-%d")
        if m.movement_type == "stock_in":
            val = abs(m.quantity_change)
            total_in += val
            daily[day_key]["stock_in"] += val
        elif m.movement_type == "stock_out":
            val = abs(m.quantity_change)
            total_out += val
            daily[day_key]["stock_out"] += val
        else:
            net_adj += m.quantity_change
            daily[day_key]["adjustments"] += m.quantity_change

    daily_breakdown = [
        TrendPoint(
            date=day,
            stock_in=vals["stock_in"],
            stock_out=vals["stock_out"],
            adjustments=vals["adjustments"],
        )
        for day, vals in sorted(daily.items())
    ]

    summary = MovementReportSummary(
        total_transactions=len(movements),
        total_stock_in=total_in,
        total_stock_out=total_out,
        net_adjustment=net_adj,
        net_change=total_in - total_out + net_adj,
    )

    return MovementReportOut(
        start_date=start_date,
        end_date=end_date,
        summary=summary,
        daily_breakdown=daily_breakdown,
        movements=[serialize_movement(m) for m in movements],
    )


@router.get("/movements/csv")
def export_movement_report_csv(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    movement_type: Optional[str] = Query(
        default=None, pattern="^(stock_in|stock_out|adjustment)$"
    ),
    category_id: Optional[int] = Query(default=None),
    item_id: Optional[int] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    movements = _query_report_movements(
        db, start_date, end_date, movement_type, category_id, item_id
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["ID", "Timestamp (UTC)", "SKU", "Item Name", "Type", "Quantity Delta", "User", "Note"]
    )
    for m in movements:
        writer.writerow(
            [
                m.id,
                m.created_at.isoformat() if m.created_at else "",
                _csv_safe(m.item.sku if m.item else ""),
                _csv_safe(m.item.name if m.item else ""),
                m.movement_type,
                m.quantity_change,
                _csv_safe(m.user.username if m.user else ""),
                _csv_safe(m.note or ""),
            ]
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="doudi-movement-history.csv"'},
    )


def _query_report_sales(
    db: Session,
    date_from: Optional[str],
    date_to: Optional[str],
    payment_method: Optional[str],
    payment_status: Optional[str],
    has_discount: Optional[bool],
    customer_id: Optional[int],
    delivery_by: Optional[str] = None,
    delivery_status: Optional[str] = None,
    item_id: Optional[int] = None,
    search: Optional[str] = None,
):
    start_dt, end_dt = _parse_date_range(date_from, date_to)
    stmt = _apply_sales_filters(
        select(Sale).options(
            joinedload(Sale.customer),
            joinedload(Sale.user),
            selectinload(Sale.items).joinedload(SaleItem.item),
        ),
        customer_id=customer_id,
        walk_in_only=(customer_id == 0),
        item_id=item_id,
        payment_method=payment_method,
        has_discount=has_discount,
        payment_status=payment_status,
        delivery_by=delivery_by,
        delivery_status=delivery_status,
        start_dt=start_dt,
        end_dt=end_dt,
        search=search,
    )
    return db.execute(stmt.order_by(desc(Sale.created_at), desc(Sale.id))).scalars().all()


@router.get("/sales", response_model=SalesReportOut)
def get_sales_payment_report(
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    payment_method: Optional[str] = Query(default=None),
    payment_status: Optional[str] = Query(
        default=None, pattern="^(paid|unpaid|partial)$"
    ),
    has_discount: Optional[bool] = Query(default=None),
    customer_id: Optional[int] = Query(default=None, ge=0),
    delivery_by: Optional[str] = Query(default=None),
    delivery_status: Optional[str] = Query(
        default=None, pattern="^(picked_up|pending|shipped|delivered|cancelled)$"
    ),
    item_id: Optional[int] = Query(default=None, gt=0),
    search: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_from = date_from or start_date
    effective_to = date_to or end_date
    sales = _query_report_sales(
        db,
        effective_from,
        effective_to,
        payment_method,
        payment_status,
        has_discount,
        customer_id,
        delivery_by,
        delivery_status,
        item_id,
        search,
    )
    summary = build_sales_payment_summary(sales)

    customer_label = "All Customers"
    if customer_id == 0:
        customer_label = "Walk-in Customers"
    elif customer_id is not None:
        cust = db.get(Customer, customer_id)
        customer_label = cust.name if cust else f"Customer #{customer_id}"

    delivery_status_labels = {
        "picked_up": "Picked Up",
        "pending": "Pending",
        "shipped": "Shipped",
        "delivered": "Delivered",
        "cancelled": "Cancelled",
    }

    applied_filters = {
        "search": search.strip() if search and search.strip() else "None",
        "customer": customer_label,
        "payment_method": payment_method.strip() if payment_method and payment_method.strip() else "All Methods",
        "payment_status": payment_status.capitalize() if payment_status else "All Statuses",
        "has_discount": (
            "Has Discount" if has_discount is True else ("No Discount" if has_discount is False else "All")
        ),
        "delivery_by": delivery_by.strip() if delivery_by and delivery_by.strip() else "All Delivery",
        "delivery_status": delivery_status_labels.get(delivery_status, "All Delivery Statuses"),
        "date_range": (
            f"{effective_from or '...'} to {effective_to or '...'}"
            if (effective_from or effective_to)
            else "All Dates"
        ),
    }

    return SalesReportOut(
        generated_at=datetime.now(timezone.utc),
        applied_filters=applied_filters,
        summary=summary,
        sales=[serialize_sale(s) for s in sales],
    )


@router.get("/sales/csv")
def export_sales_report_csv(
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    payment_method: Optional[str] = Query(default=None),
    payment_status: Optional[str] = Query(
        default=None, pattern="^(paid|unpaid|partial)$"
    ),
    has_discount: Optional[bool] = Query(default=None),
    customer_id: Optional[int] = Query(default=None, ge=0),
    delivery_by: Optional[str] = Query(default=None),
    delivery_status: Optional[str] = Query(
        default=None, pattern="^(picked_up|pending|shipped|delivered|cancelled)$"
    ),
    item_id: Optional[int] = Query(default=None, gt=0),
    search: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_from = date_from or start_date
    effective_to = date_to or end_date
    sales = _query_report_sales(
        db,
        effective_from,
        effective_to,
        payment_method,
        payment_status,
        has_discount,
        customer_id,
        delivery_by,
        delivery_status,
        item_id,
        search,
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Invoice No",
            "Sold At (UTC)",
            "Customer Name",
            "Customer Phone",
            "Products",
            "Subtotal",
            "Has Discount",
            "Discount Type",
            "Discount Value",
            "Discount Amount",
            "Delivery By",
            "Delivery Contact",
            "Tracking No",
            "Delivery Address",
            "Delivery Fee",
            "Delivery Fee Paid By",
            "Delivery Status",
            "Delivered At (UTC)",
            "Total Amount",
            "Payment Method",
            "Payment Status",
            "Paid At (UTC)",
            "Payment Reference",
            "Recorded By",
            "Note",
        ]
    )
    for s in sales:
        products_desc = "; ".join(
            f"{si.item.name if si.item else 'Item'} x{si.quantity}"
            for si in (s.items or [])
        )
        writer.writerow(
            [
                _csv_safe(s.invoice_no),
                s.created_at.isoformat() if s.created_at else "",
                _csv_safe(s.customer.name if s.customer else "Walk-in Customer"),
                _csv_safe(s.customer.phone if s.customer and s.customer.phone else ""),
                _csv_safe(products_desc),
                f"{float(s.subtotal):.2f}",
                "Yes" if s.has_discount else "No",
                s.discount_type,
                f"{float(s.discount_value):.2f}",
                f"{float(s.discount_amount):.2f}",
                _csv_safe(s.delivery_by or "Self Pickup"),
                _csv_safe(s.delivery_contact or ""),
                _csv_safe(s.delivery_tracking_no or ""),
                _csv_safe(s.delivery_address or ""),
                f"{float(s.delivery_fee or 0):.2f}",
                s.delivery_fee_paid_by or "customer",
                s.delivery_status or "picked_up",
                s.delivered_at.isoformat() if s.delivered_at else "",
                f"{float(s.total_amount):.2f}",
                _csv_safe(s.payment_method),
                s.payment_status,
                s.paid_at.isoformat() if s.paid_at else "",
                _csv_safe(s.payment_reference or ""),
                _csv_safe(s.user.username if s.user else ""),
                _csv_safe(s.note or ""),
            ]
        )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="doudi-sales-report.csv"'},
    )
