import math
from datetime import datetime, time, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Item, StockMovement, User, utc_now
from app.schemas import PaginatedMovementsOut, StockMovementCreate, StockMovementOut

router = APIRouter(prefix="/api/movements", tags=["Stock Movements"])


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def serialize_movement(
    movement: StockMovement,
    resulting_quantity: Optional[int] = None,
) -> StockMovementOut:
    return StockMovementOut(
        id=movement.id,
        item_id=movement.item_id,
        item_sku=movement.item.sku if movement.item else "",
        item_name=movement.item.name if movement.item else "Deleted Item",
        item_unit=movement.item.unit if movement.item else "pcs",
        item_is_active=bool(movement.item.is_active) if movement.item else False,
        user_id=movement.user_id,
        username=movement.user.username if movement.user else "system",
        sale_id=movement.sale_id,
        sale_invoice_no=movement.sale.invoice_no if movement.sale else None,
        movement_type=movement.movement_type,
        quantity_change=movement.quantity_change,
        resulting_quantity=resulting_quantity,
        note=movement.note,
        created_at=movement.created_at,
    )


def _parse_date_bounds(start_date: Optional[str], end_date: Optional[str]):
    start_dt = None
    end_dt = None
    if start_date:
        try:
            d = datetime.strptime(start_date, "%Y-%m-%d").date()
            start_dt = datetime.combine(d, time.min, tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid start_date format. Use YYYY-MM-DD.",
            )
    if end_date:
        try:
            d = datetime.strptime(end_date, "%Y-%m-%d").date()
            end_dt = datetime.combine(d, time.max, tzinfo=timezone.utc)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid end_date format. Use YYYY-MM-DD.",
            )
    if start_dt and end_dt and start_dt > end_dt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date cannot be later than end_date.",
        )
    return start_dt, end_dt


@router.get("", response_model=PaginatedMovementsOut)
def list_movements(
    item_id: Optional[int] = Query(default=None),
    movement_type: Optional[str] = Query(
        default=None, pattern="^(stock_in|stock_out|adjustment)$"
    ),
    search: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    start_dt, end_dt = _parse_date_bounds(start_date, end_date)

    base_stmt = (
        select(StockMovement)
        .join(Item, StockMovement.item_id == Item.id)
        .join(User, StockMovement.user_id == User.id)
        .options(
            joinedload(StockMovement.item),
            joinedload(StockMovement.user),
            joinedload(StockMovement.sale),
        )
    )
    count_stmt = (
        select(func.count(StockMovement.id))
        .join(Item, StockMovement.item_id == Item.id)
        .join(User, StockMovement.user_id == User.id)
    )

    conditions = []
    if item_id is not None:
        conditions.append(StockMovement.item_id == item_id)
    if movement_type is not None:
        conditions.append(StockMovement.movement_type == movement_type)
    if search and search.strip():
        term = f"%{_escape_like(search.strip())}%"
        conditions.append(
            or_(
                Item.name.ilike(term, escape="\\"),
                Item.sku.ilike(term, escape="\\"),
                StockMovement.note.ilike(term, escape="\\"),
                User.username.ilike(term, escape="\\"),
            )
        )
    if start_dt is not None:
        conditions.append(StockMovement.created_at >= start_dt)
    if end_dt is not None:
        conditions.append(StockMovement.created_at <= end_dt)

    if conditions:
        base_stmt = base_stmt.where(*conditions)
        count_stmt = count_stmt.where(*conditions)

    total = int(db.execute(count_stmt).scalar_one() or 0)
    movements = (
        db.execute(
            base_stmt.order_by(desc(StockMovement.created_at), desc(StockMovement.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )

    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    return PaginatedMovementsOut(
        movements=[serialize_movement(m) for m in movements],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=StockMovementOut, status_code=status.HTTP_201_CREATED)
def record_movement(
    payload: StockMovementCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Atomically updates Item.quantity and inserts a StockMovement ledger entry
    within a single database transaction so concurrent Stock-In / Stock-Out
    requests can never corrupt quantities or allow negative stock.
    """
    now = utc_now()
    dialect = db.bind.dialect.name if db.bind is not None else ""

    # Block new movements on archived (discontinued) items
    target_meta = db.execute(
        select(Item.id, Item.is_active, Item.sku).where(Item.id == payload.item_id)
    ).first()
    if not target_meta:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
    if not target_meta[1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Item '{target_meta[2]}' is archived. Restore it before recording new stock movements.",
        )

    if payload.movement_type == "stock_in":
        if payload.quantity <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Stock In quantity must be a positive integer.",
            )
        delta = payload.quantity
        res = db.execute(
            update(Item)
            .where(Item.id == payload.item_id)
            .values(quantity=Item.quantity + delta, updated_at=now)
        )
        if res.rowcount == 0:
            db.rollback()
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")

    elif payload.movement_type == "stock_out":
        if payload.quantity <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Stock Out quantity must be a positive integer.",
            )
        delta = -payload.quantity
        res = db.execute(
            update(Item)
            .where(Item.id == payload.item_id, Item.quantity >= payload.quantity)
            .values(quantity=Item.quantity + delta, updated_at=now)
        )
        if res.rowcount == 0:
            db.rollback()
            existing = db.get(Item, payload.item_id)
            if not existing:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient stock for '{existing.name}' ({existing.sku}). "
                    f"Available: {existing.quantity} {existing.unit}, requested: {payload.quantity} {existing.unit}."
                ),
            )

    else:  # adjustment
        if payload.target_quantity is not None:
            stmt = select(Item).where(Item.id == payload.item_id)
            if dialect == "postgresql":
                stmt = stmt.with_for_update()
            item_row = db.execute(stmt).scalar_one_or_none()
            if not item_row:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
            delta = payload.target_quantity - item_row.quantity
            if delta == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Target audited quantity matches current stock level; no adjustment needed.",
                )
            item_row.quantity = payload.target_quantity
            item_row.updated_at = now
        else:
            if payload.quantity == 0:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Adjustment delta cannot be zero.",
                )
            delta = payload.quantity
            res = db.execute(
                update(Item)
                .where(Item.id == payload.item_id, Item.quantity + delta >= 0)
                .values(quantity=Item.quantity + delta, updated_at=now)
            )
            if res.rowcount == 0:
                db.rollback()
                existing = db.get(Item, payload.item_id)
                if not existing:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Adjustment would result in negative stock ({existing.quantity + delta}). "
                        f"Current quantity is {existing.quantity} {existing.unit}."
                    ),
                )

    movement = StockMovement(
        item_id=payload.item_id,
        user_id=current_user.id,
        movement_type=payload.movement_type,
        quantity_change=delta,
        note=payload.note.strip() if payload.note else None,
        created_at=now,
    )
    db.add(movement)
    db.commit()

    updated_qty = int(
        db.execute(select(Item.quantity).where(Item.id == payload.item_id)).scalar_one()
    )
    movement = (
        db.execute(
            select(StockMovement)
            .where(StockMovement.id == movement.id)
            .options(
                joinedload(StockMovement.item),
                joinedload(StockMovement.user),
                joinedload(StockMovement.sale),
            )
        )
        .scalar_one()
    )
    return serialize_movement(movement, resulting_quantity=updated_qty)
