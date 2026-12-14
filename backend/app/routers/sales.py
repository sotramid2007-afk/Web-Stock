import math
import uuid
from collections import defaultdict
from datetime import datetime, time, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Customer, Item, Sale, SaleItem, StockMovement, User, utc_now
from app.schemas import (
    PaginatedSalesOut,
    PaymentMethodTotalOut,
    SaleCreate,
    SaleDeliveryUpdateRequest,
    SaleItemOut,
    SaleMarkPaidRequest,
    SaleOut,
    SalesPaymentSummaryOut,
    SalesReportOut,
)

router = APIRouter(prefix="/api/sales", tags=["Sales & Payments"])

STANDARD_PAYMENT_METHODS = ("ABA", "Wing", "ACLEDA", "KHQR", "Cash", "Other")
STANDARD_CORE_LOWER = {"aba", "wing", "acleda", "khqr", "cash"}
STANDARD_CANONICAL = {m.lower(): m for m in STANDARD_PAYMENT_METHODS}
STANDARD_DELIVERY_PROVIDERS = (
    "Self Pickup",
    "In-House Driver",
    "Virak Buntham (VET)",
    "J&T Express",
    "GrabExpress",
    "Nham24",
    "CE Express",
    "Larryta",
    "Other",
)
STANDARD_DELIVERY_CORE_LOWER = {
    p.lower() for p in STANDARD_DELIVERY_PROVIDERS if p != "Other"
}
STANDARD_DELIVERY_CANONICAL = {p.lower(): p for p in STANDARD_DELIVERY_PROVIDERS}
TWO_DP = Decimal("0.01")


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _round_money(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _normalize_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _canonical_payment_method(raw: str) -> str:
    cleaned = raw.strip()
    return STANDARD_CANONICAL.get(cleaned.lower(), cleaned)


def _canonical_delivery_by(raw: str) -> str:
    cleaned = raw.strip()
    return STANDARD_DELIVERY_CANONICAL.get(cleaned.lower(), cleaned)


def _parse_date_range(
    date_from: Optional[str], date_to: Optional[str]
) -> Tuple[Optional[datetime], Optional[datetime]]:
    start_dt = None
    end_dt = None
    if date_from and date_from.strip():
        try:
            d = datetime.strptime(date_from.strip(), "%Y-%m-%d").date()
            start_dt = datetime.combine(d, time.min, tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date_from format. Expected YYYY-MM-DD.",
            )
    if date_to and date_to.strip():
        try:
            d = datetime.strptime(date_to.strip(), "%Y-%m-%d").date()
            end_dt = datetime.combine(d, time.max, tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date_to format. Expected YYYY-MM-DD.",
            )
    if start_dt and end_dt and start_dt > end_dt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="date_from cannot be later than date_to.",
        )
    return start_dt, end_dt


def serialize_sale_item(si: SaleItem) -> SaleItemOut:
    return SaleItemOut(
        id=si.id,
        sale_id=si.sale_id,
        item_id=si.item_id,
        item_sku=si.item.sku if si.item else "",
        item_name=si.item.name if si.item else "Deleted Item",
        item_unit=si.item.unit if si.item else "pcs",
        quantity=si.quantity,
        unit_price=round(float(si.unit_price), 2),
        item_discount=round(float(si.item_discount), 2),
        line_total=round(float(si.line_total), 2),
    )


def serialize_sale(sale: Sale) -> SaleOut:
    return SaleOut(
        id=sale.id,
        invoice_no=sale.invoice_no,
        customer_id=sale.customer_id,
        customer_name=sale.customer.name if sale.customer else "Walk-in Customer",
        customer_phone=sale.customer.phone if sale.customer else None,
        user_id=sale.user_id,
        username=sale.user.username if sale.user else "system",
        subtotal=round(float(sale.subtotal), 2),
        has_discount=bool(sale.has_discount),
        discount_type=sale.discount_type,
        discount_value=round(float(sale.discount_value), 2),
        discount_amount=round(float(sale.discount_amount), 2),
        total_amount=round(float(sale.total_amount), 2),
        payment_method=sale.payment_method,
        payment_status=sale.payment_status,
        paid_at=sale.paid_at,
        payment_reference=sale.payment_reference,
        delivery_by=sale.delivery_by or "Self Pickup",
        delivery_contact=sale.delivery_contact,
        delivery_tracking_no=sale.delivery_tracking_no,
        delivery_address=sale.delivery_address,
        delivery_fee=round(float(sale.delivery_fee or 0), 2),
        delivery_fee_paid_by=sale.delivery_fee_paid_by or "customer",
        delivery_status=sale.delivery_status or "picked_up",
        delivered_at=sale.delivered_at,
        note=sale.note,
        created_at=sale.created_at,
        items=[serialize_sale_item(si) for si in (sale.items or [])],
    )


def build_sales_payment_summary(sales: List[Sale]) -> SalesPaymentSummaryOut:
    buckets: Dict[str, dict] = {
        method: {
            "sales_count": 0,
            "paid_count": 0,
            "unpaid_count": 0,
            "total_amount": Decimal("0.00"),
            "paid_amount": Decimal("0.00"),
            "discount_amount": Decimal("0.00"),
        }
        for method in STANDARD_PAYMENT_METHODS
    }

    total_revenue = Decimal("0.00")
    total_paid_revenue = Decimal("0.00")
    total_unpaid_amount = Decimal("0.00")
    total_discounts_given = Decimal("0.00")
    total_delivery_fees = Decimal("0.00")
    customer_delivery_fees = Decimal("0.00")
    shop_free_delivery_fees = Decimal("0.00")
    paid_count = 0
    unpaid_count = 0
    partial_count = 0
    discounted_count = 0

    for sale in sales:
        method_key = _canonical_payment_method(sale.payment_method or "Other")
        if method_key not in buckets:
            buckets[method_key] = {
                "sales_count": 0,
                "paid_count": 0,
                "unpaid_count": 0,
                "total_amount": Decimal("0.00"),
                "paid_amount": Decimal("0.00"),
                "discount_amount": Decimal("0.00"),
            }

        amt = Decimal(sale.total_amount or 0)
        line_disc = sum((Decimal(si.item_discount or 0) for si in (sale.items or [])), Decimal("0.00"))
        sale_disc = Decimal(sale.discount_amount or 0) + line_disc
        deliv_fee = Decimal(sale.delivery_fee or 0)

        total_revenue += amt
        total_discounts_given += sale_disc
        total_delivery_fees += deliv_fee
        if (sale.delivery_fee_paid_by or "customer") == "shop_free":
            shop_free_delivery_fees += deliv_fee
        else:
            customer_delivery_fees += deliv_fee
        if sale.has_discount or sale_disc > 0:
            discounted_count += 1

        b = buckets[method_key]
        b["sales_count"] += 1
        b["total_amount"] += amt
        b["discount_amount"] += sale_disc

        if sale.payment_status == "paid":
            paid_count += 1
            total_paid_revenue += amt
            b["paid_count"] += 1
            b["paid_amount"] += amt
        elif sale.payment_status == "partial":
            partial_count += 1
            total_unpaid_amount += amt
            b["unpaid_count"] += 1
        else:
            unpaid_count += 1
            total_unpaid_amount += amt
            b["unpaid_count"] += 1

    ordered_keys = list(STANDARD_PAYMENT_METHODS) + sorted(
        k for k in buckets.keys() if k not in STANDARD_PAYMENT_METHODS
    )
    by_payment_method = [
        PaymentMethodTotalOut(
            payment_method=key,
            sales_count=buckets[key]["sales_count"],
            paid_count=buckets[key]["paid_count"],
            unpaid_count=buckets[key]["unpaid_count"],
            total_amount=round(float(buckets[key]["total_amount"]), 2),
            paid_amount=round(float(buckets[key]["paid_amount"]), 2),
            discount_amount=round(float(buckets[key]["discount_amount"]), 2),
        )
        for key in ordered_keys
    ]
    payment_totals = {row.payment_method: row.total_amount for row in by_payment_method}

    return SalesPaymentSummaryOut(
        total_sales_count=len(sales),
        paid_sales_count=paid_count,
        unpaid_sales_count=unpaid_count,
        partial_sales_count=partial_count,
        total_revenue=round(float(total_revenue), 2),
        total_paid_revenue=round(float(total_paid_revenue), 2),
        total_unpaid_amount=round(float(total_unpaid_amount), 2),
        total_discounts_given=round(float(total_discounts_given), 2),
        discounted_sales_count=discounted_count,
        total_delivery_fees=round(float(total_delivery_fees), 2),
        customer_delivery_fees=round(float(customer_delivery_fees), 2),
        shop_free_delivery_fees=round(float(shop_free_delivery_fees), 2),
        payment_totals=payment_totals,
        by_payment_method=by_payment_method,
    )


def _apply_sales_filters(
    stmt,
    *,
    customer_id: Optional[int],
    walk_in_only: bool,
    item_id: Optional[int],
    payment_method: Optional[str],
    has_discount: Optional[bool],
    payment_status: Optional[str],
    delivery_by: Optional[str] = None,
    delivery_status: Optional[str] = None,
    start_dt: Optional[datetime],
    end_dt: Optional[datetime],
    search: Optional[str],
):
    if walk_in_only or customer_id == 0:
        stmt = stmt.where(Sale.customer_id.is_(None))
    elif customer_id is not None:
        stmt = stmt.where(Sale.customer_id == customer_id)

    if item_id is not None:
        stmt = stmt.where(
            Sale.id.in_(select(SaleItem.sale_id).where(SaleItem.item_id == item_id))
        )

    if payment_method and payment_method.strip():
        pm_clean = payment_method.strip().lower()
        if pm_clean == "other":
            stmt = stmt.where(
                or_(
                    func.lower(Sale.payment_method) == "other",
                    func.lower(Sale.payment_method).notin_(list(STANDARD_CORE_LOWER)),
                )
            )
        else:
            stmt = stmt.where(func.lower(Sale.payment_method) == pm_clean)

    if has_discount is not None:
        stmt = stmt.where(Sale.has_discount.is_(has_discount))

    if payment_status is not None:
        stmt = stmt.where(Sale.payment_status == payment_status)

    if delivery_by and delivery_by.strip():
        db_clean = delivery_by.strip().lower()
        if db_clean == "other":
            stmt = stmt.where(
                or_(
                    func.lower(Sale.delivery_by) == "other",
                    func.lower(Sale.delivery_by).notin_(list(STANDARD_DELIVERY_CORE_LOWER)),
                )
            )
        else:
            stmt = stmt.where(func.lower(Sale.delivery_by) == db_clean)

    if delivery_status is not None:
        stmt = stmt.where(Sale.delivery_status == delivery_status)

    if start_dt is not None:
        stmt = stmt.where(Sale.created_at >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(Sale.created_at <= end_dt)

    if search and search.strip():
        term = f"%{_escape_like(search.strip())}%"
        matching_item_sales = (
            select(SaleItem.sale_id)
            .join(Item, SaleItem.item_id == Item.id)
            .where(
                or_(
                    Item.name.ilike(term, escape="\\"),
                    Item.sku.ilike(term, escape="\\"),
                )
            )
        )
        matching_customers = select(Customer.id).where(
            or_(
                Customer.name.ilike(term, escape="\\"),
                Customer.phone.ilike(term, escape="\\"),
            )
        )
        stmt = stmt.where(
            or_(
                Sale.invoice_no.ilike(term, escape="\\"),
                Sale.payment_method.ilike(term, escape="\\"),
                Sale.payment_reference.ilike(term, escape="\\"),
                Sale.delivery_by.ilike(term, escape="\\"),
                Sale.delivery_contact.ilike(term, escape="\\"),
                Sale.delivery_tracking_no.ilike(term, escape="\\"),
                Sale.note.ilike(term, escape="\\"),
                Sale.customer_id.in_(matching_customers),
                Sale.id.in_(matching_item_sales),
            )
        )

    return stmt


def _load_sale_full(db: Session, sale_id: int) -> Optional[Sale]:
    return (
        db.execute(
            select(Sale)
            .where(Sale.id == sale_id)
            .options(
                joinedload(Sale.customer),
                joinedload(Sale.user),
                selectinload(Sale.items).joinedload(SaleItem.item),
            )
        )
        .scalar_one_or_none()
    )


@router.get("", response_model=PaginatedSalesOut)
def list_sales(
    customer_id: Optional[int] = Query(default=None, ge=0),
    walk_in_only: bool = Query(default=False),
    item_id: Optional[int] = Query(default=None, gt=0),
    payment_method: Optional[str] = Query(default=None),
    has_discount: Optional[bool] = Query(default=None),
    payment_status: Optional[str] = Query(
        default=None, pattern="^(paid|unpaid|partial)$"
    ),
    delivery_by: Optional[str] = Query(default=None),
    delivery_status: Optional[str] = Query(
        default=None, pattern="^(picked_up|pending|shipped|delivered|cancelled)$"
    ),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    limit: Optional[int] = Query(default=None, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    start_dt, end_dt = _parse_date_range(date_from, date_to)
    effective_page_size = limit if limit is not None else page_size

    filter_kwargs = dict(
        customer_id=customer_id,
        walk_in_only=walk_in_only,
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

    all_matching_stmt = _apply_sales_filters(
        select(Sale).options(selectinload(Sale.items)),
        **filter_kwargs,
    )
    all_matching_sales = db.execute(all_matching_stmt).scalars().all()
    total = len(all_matching_sales)
    summary = build_sales_payment_summary(all_matching_sales)

    page_stmt = _apply_sales_filters(
        select(Sale).options(
            joinedload(Sale.customer),
            joinedload(Sale.user),
            selectinload(Sale.items).joinedload(SaleItem.item),
        ),
        **filter_kwargs,
    )
    sales_page = (
        db.execute(
            page_stmt.order_by(desc(Sale.created_at), desc(Sale.id))
            .offset((page - 1) * effective_page_size)
            .limit(effective_page_size)
        )
        .scalars()
        .all()
    )

    total_pages = max(1, math.ceil(total / effective_page_size)) if total > 0 else 1
    return PaginatedSalesOut(
        sales=[serialize_sale(s) for s in sales_page],
        total=total,
        page=page,
        page_size=effective_page_size,
        total_pages=total_pages,
        summary=summary,
    )


@router.get("/report-data", response_model=SalesReportOut)
def get_sales_report_data(
    customer_id: Optional[int] = Query(default=None, ge=0),
    walk_in_only: bool = Query(default=False),
    item_id: Optional[int] = Query(default=None, gt=0),
    payment_method: Optional[str] = Query(default=None),
    has_discount: Optional[bool] = Query(default=None),
    payment_status: Optional[str] = Query(
        default=None, pattern="^(paid|unpaid|partial)$"
    ),
    delivery_by: Optional[str] = Query(default=None),
    delivery_status: Optional[str] = Query(
        default=None, pattern="^(picked_up|pending|shipped|delivered|cancelled)$"
    ),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Unpaginated filtered sales list + payment method summary for A4 PDF export."""
    start_dt, end_dt = _parse_date_range(date_from, date_to)
    stmt = _apply_sales_filters(
        select(Sale).options(
            joinedload(Sale.customer),
            joinedload(Sale.user),
            selectinload(Sale.items).joinedload(SaleItem.item),
        ),
        customer_id=customer_id,
        walk_in_only=walk_in_only,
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
    sales = db.execute(stmt.order_by(desc(Sale.created_at), desc(Sale.id))).scalars().all()
    summary = build_sales_payment_summary(sales)

    customer_label = "All Customers"
    if walk_in_only or customer_id == 0:
        customer_label = "Walk-in Customers"
    elif customer_id is not None:
        cust = db.get(Customer, customer_id)
        customer_label = cust.name if cust else f"Customer #{customer_id}"

    discount_label = "All"
    if has_discount is True:
        discount_label = "Has Discount"
    elif has_discount is False:
        discount_label = "No Discount"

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
        "has_discount": discount_label,
        "payment_status": payment_status.capitalize() if payment_status else "All Statuses",
        "delivery_by": delivery_by.strip() if delivery_by and delivery_by.strip() else "All Delivery",
        "delivery_status": delivery_status_labels.get(delivery_status, "All Delivery Statuses"),
        "date_range": (
            f"{date_from or '...'} to {date_to or '...'}"
            if (date_from or date_to)
            else "All Dates"
        ),
    }

    return SalesReportOut(
        generated_at=utc_now(),
        applied_filters=applied_filters,
        summary=summary,
        sales=[serialize_sale(s) for s in sales],
    )


@router.get("/{sale_id}", response_model=SaleOut)
def get_sale(
    sale_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sale = _load_sale_full(db, sale_id)
    if not sale:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found.")
    return serialize_sale(sale)


@router.post("", response_model=SaleOut, status_code=status.HTTP_201_CREATED)
def create_sale(
    payload: SaleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Atomically validates stock availability, deducts quantities from items,
    calculates subtotal/discount/total (clamping discount to never exceed subtotal),
    records paid_at when paid, creates Sale + SaleItems, and logs matching Stock-Out movements.
    """
    now = utc_now()

    customer = None
    if payload.customer_id is not None:
        customer = db.get(Customer, payload.customer_id)
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Customer #{payload.customer_id} not found.",
            )

    # Aggregate requested quantities per distinct item_id (sorted to prevent deadlocks)
    qty_by_item: Dict[int, int] = defaultdict(int)
    for line in payload.items:
        qty_by_item[line.item_id] += line.quantity

    distinct_ids = sorted(qty_by_item.keys())
    found_items = (
        db.execute(select(Item).where(Item.id.in_(distinct_ids))).scalars().all()
    )
    item_map = {it.id: it for it in found_items}

    for iid in distinct_ids:
        item = item_map.get(iid)
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Item #{iid} not found.",
            )
        if not item.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Item '{item.name}' ({item.sku}) is archived and cannot be sold.",
            )

    # Atomically deduct stock for every distinct item inside one DB transaction
    for iid in distinct_ids:
        needed = qty_by_item[iid]
        res = db.execute(
            update(Item)
            .where(Item.id == iid, Item.is_active.is_(True), Item.quantity >= needed)
            .values(quantity=Item.quantity - needed, updated_at=now)
        )
        if res.rowcount == 0:
            db.rollback()
            fresh_item = db.get(Item, iid)
            available = fresh_item.quantity if fresh_item else 0
            unit = fresh_item.unit if fresh_item else "pcs"
            name = fresh_item.name if fresh_item else f"Item #{iid}"
            sku = fresh_item.sku if fresh_item else str(iid)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient stock for '{name}' ({sku}). "
                    f"Available: {available} {unit}, requested: {needed} {unit}."
                ),
            )

    # Compute exact line totals and subtotal
    computed_lines = []
    subtotal = Decimal("0.00")
    total_item_discounts = Decimal("0.00")
    for line in payload.items:
        item = item_map[line.item_id]
        unit_price = _round_money(
            Decimal(line.unit_price) if line.unit_price is not None else Decimal(item.selling_price)
        )
        gross = _round_money(unit_price * Decimal(line.quantity))
        item_disc = min(_round_money(Decimal(line.item_discount or 0)), gross)
        line_total = max(Decimal("0.00"), _round_money(gross - item_disc))
        subtotal += line_total
        total_item_discounts += item_disc
        computed_lines.append(
            {
                "item": item,
                "quantity": line.quantity,
                "unit_price": unit_price,
                "item_discount": item_disc,
                "line_total": line_total,
            }
        )
    subtotal = _round_money(subtotal)

    # Compute order-level discount (prevent discount from ever exceeding subtotal)
    discount_enabled = (
        payload.has_discount is True
        or (
            payload.has_discount is None
            and payload.discount_type in ("percent", "fixed")
            and Decimal(payload.discount_value or 0) > 0
        )
    )

    discount_type = "none"
    discount_value = Decimal("0.00")
    discount_amount = Decimal("0.00")

    if discount_enabled and payload.discount_type == "percent" and Decimal(payload.discount_value) > 0:
        pct = min(_round_money(Decimal(payload.discount_value)), Decimal("100.00"))
        raw_discount = _round_money(subtotal * pct / Decimal("100"))
        discount_amount = min(raw_discount, subtotal)
        if discount_amount > 0:
            discount_type = "percent"
            discount_value = pct
    elif discount_enabled and payload.discount_type == "fixed" and Decimal(payload.discount_value) > 0:
        raw_fixed = _round_money(Decimal(payload.discount_value))
        discount_amount = min(raw_fixed, subtotal)
        if discount_amount > 0:
            discount_type = "fixed"
            discount_value = raw_fixed

    has_discount = bool(discount_amount > 0 or total_item_discounts > 0)
    discounted_subtotal = max(Decimal("0.00"), _round_money(subtotal - discount_amount))

    # Delivery tracking & delivery fee math
    delivery_by = _canonical_delivery_by(payload.delivery_by or "Self Pickup")
    if delivery_by == "Self Pickup":
        delivery_contact = payload.delivery_contact
        delivery_tracking_no = payload.delivery_tracking_no
        delivery_address = payload.delivery_address
        delivery_fee = Decimal("0.00")
        delivery_fee_paid_by = "customer"
        delivery_status = "picked_up"
        delivered_at = _normalize_utc(payload.delivered_at) if payload.delivered_at is not None else now
    else:
        delivery_contact = payload.delivery_contact
        delivery_tracking_no = payload.delivery_tracking_no
        delivery_address = (
            payload.delivery_address
            if payload.delivery_address is not None
            else (customer.address if customer and customer.address else None)
        )
        delivery_fee = _round_money(Decimal(payload.delivery_fee or 0))
        delivery_fee_paid_by = payload.delivery_fee_paid_by or "customer"
        delivery_status = payload.delivery_status or "pending"
        if delivery_status in ("delivered", "picked_up"):
            delivered_at = (
                _normalize_utc(payload.delivered_at) if payload.delivered_at is not None else now
            )
        else:
            delivered_at = None

    delivery_charge_to_customer = (
        delivery_fee
        if (delivery_by != "Self Pickup" and delivery_fee_paid_by == "customer")
        else Decimal("0.00")
    )
    total_amount = _round_money(discounted_subtotal + delivery_charge_to_customer)

    # Payment method & paid_at timestamp
    payment_method = _canonical_payment_method(payload.payment_method)
    if payload.payment_status == "paid":
        paid_at = _normalize_utc(payload.paid_at) if payload.paid_at is not None else now
    elif payload.payment_status == "partial":
        paid_at = _normalize_utc(payload.paid_at) if payload.paid_at is not None else None
    else:
        paid_at = None

    # Insert sale with temporary unique invoice_no, then format INV-YYYYMMDD-0001 using sale.id
    sale = Sale(
        invoice_no=f"TMP-{uuid.uuid4().hex[:16]}",
        customer_id=customer.id if customer else None,
        user_id=current_user.id,
        subtotal=subtotal,
        has_discount=has_discount,
        discount_type=discount_type,
        discount_value=discount_value,
        discount_amount=discount_amount,
        total_amount=total_amount,
        payment_method=payment_method,
        payment_status=payload.payment_status,
        paid_at=paid_at,
        payment_reference=payload.payment_reference,
        delivery_by=delivery_by,
        delivery_contact=delivery_contact,
        delivery_tracking_no=delivery_tracking_no,
        delivery_address=delivery_address,
        delivery_fee=delivery_fee,
        delivery_fee_paid_by=delivery_fee_paid_by,
        delivery_status=delivery_status,
        delivered_at=delivered_at,
        note=payload.note,
        created_at=now,
    )
    db.add(sale)
    db.flush()
    sale.invoice_no = f"INV-{now.strftime('%Y%m%d')}-{sale.id:04d}"

    customer_label = customer.name if customer else "Walk-in Customer"
    for line in computed_lines:
        db.add(
            SaleItem(
                sale_id=sale.id,
                item_id=line["item"].id,
                quantity=line["quantity"],
                unit_price=line["unit_price"],
                item_discount=line["item_discount"],
                line_total=line["line_total"],
            )
        )
        db.add(
            StockMovement(
                item_id=line["item"].id,
                user_id=current_user.id,
                sale_id=sale.id,
                movement_type="stock_out",
                quantity_change=-line["quantity"],
                note=f"Sale {sale.invoice_no} — {customer_label} ({payment_method})",
                created_at=now,
            )
        )

    db.commit()

    loaded = _load_sale_full(db, sale.id)
    return serialize_sale(loaded)


@router.patch("/{sale_id}/pay", response_model=SaleOut)
def mark_sale_as_paid(
    sale_id: int,
    payload: SaleMarkPaidRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Updates an unpaid or partial sale with payment method, reference, and paid_at timestamp."""
    sale = db.get(Sale, sale_id)
    if not sale:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found.")
    if sale.payment_status == "paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Sale {sale.invoice_no} is already marked as paid.",
        )

    if payload.payment_method is not None:
        sale.payment_method = _canonical_payment_method(payload.payment_method)
    if payload.payment_reference is not None:
        sale.payment_reference = payload.payment_reference
    if payload.note is not None:
        sale.note = payload.note

    sale.payment_status = payload.payment_status
    sale.paid_at = _normalize_utc(payload.paid_at) if payload.paid_at is not None else utc_now()

    db.commit()

    loaded = _load_sale_full(db, sale.id)
    return serialize_sale(loaded)


@router.patch("/{sale_id}/delivery", response_model=SaleOut)
def update_sale_delivery(
    sale_id: int,
    payload: SaleDeliveryUpdateRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Updates courier, contact, tracking #, address, and delivery status; auto-sets delivered_at when delivered."""
    sale = db.get(Sale, sale_id)
    if not sale:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found.")

    fields_set = payload.model_fields_set
    previous_status = sale.delivery_status

    if "delivery_by" in fields_set and payload.delivery_by is not None:
        sale.delivery_by = _canonical_delivery_by(payload.delivery_by)
        if sale.delivery_by == "Self Pickup" and "delivery_status" not in fields_set:
            sale.delivery_status = "picked_up"
            if sale.delivered_at is None:
                sale.delivered_at = utc_now()

    if "delivery_contact" in fields_set:
        sale.delivery_contact = payload.delivery_contact
    if "delivery_tracking_no" in fields_set:
        sale.delivery_tracking_no = payload.delivery_tracking_no
    if "delivery_address" in fields_set:
        sale.delivery_address = payload.delivery_address

    if "delivery_status" in fields_set and payload.delivery_status is not None:
        sale.delivery_status = payload.delivery_status
        if payload.delivery_status in ("delivered", "picked_up"):
            if "delivered_at" in fields_set and payload.delivered_at is not None:
                sale.delivered_at = _normalize_utc(payload.delivered_at)
            elif previous_status != payload.delivery_status or sale.delivered_at is None:
                sale.delivered_at = utc_now()
        else:
            if "delivered_at" in fields_set:
                sale.delivered_at = _normalize_utc(payload.delivered_at)
            else:
                sale.delivered_at = None
    elif "delivered_at" in fields_set:
        sale.delivered_at = _normalize_utc(payload.delivered_at)

    db.commit()

    loaded = _load_sale_full(db, sale.id)
    return serialize_sale(loaded)
