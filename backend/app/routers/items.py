import csv
import io
import math
import uuid
from datetime import datetime, time, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models import Category, Item, Sale, SaleItem, StockMovement, Supplier, User, utc_now
from app.storage import delete_product_image, upload_product_image
from app.schemas import (
    BulkImportResultOut,
    BulkImportRowError,
    ItemCreate,
    ItemDeleteOut,
    ItemOut,
    ItemSaleBuyerRow,
    ItemSalesHistoryOut,
    ItemUpdate,
    PaginatedItemsOut,
    StockSheetReportOut,
    StockSheetSummary,
)

router = APIRouter(prefix="/api/items", tags=["Inventory Items"])

settings = get_settings()
UPLOAD_DIR = Path(settings.upload_dir)
# Allow strictly safe raster formats (block .svg uploads to prevent stored XSS)
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_IMAGE_BYTES = settings.max_upload_mb * 1024 * 1024
MAX_IMPORT_BYTES = 10 * 1024 * 1024  # 10 MB bulk spreadsheet cap


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _csv_safe(value: Any) -> Any:
    """Neutralizes spreadsheet formula injection for free-text CSV cells."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


def _is_valid_raster_image(ext: str, content: bytes) -> bool:
    if len(content) < 12:
        return False
    if ext == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return content.startswith(b"\xff\xd8\xff")
    if ext == ".gif":
        return content.startswith((b"GIF87a", b"GIF89a"))
    if ext == ".webp":
        return content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    return False

STATUS_ALIAS_MAP = {
    "in": "in_stock",
    "in_stock": "in_stock",
    "low": "low_stock",
    "low_stock": "low_stock",
    "out": "out_of_stock",
    "out_of_stock": "out_of_stock",
}


def _normalize_status(
    stock_status: Optional[str], status_alias: Optional[str]
) -> Optional[str]:
    raw = (stock_status or status_alias or "").strip().lower()
    if not raw:
        return None
    normalized = STATUS_ALIAS_MAP.get(raw)
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid stock status filter. Use in_stock, low_stock, or out_of_stock.",
        )
    return normalized


def _parse_optional_date(date_str: Optional[str], end_of_day: bool = False) -> Optional[datetime]:
    if not date_str or not date_str.strip():
        return None
    try:
        parsed = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
        return datetime.combine(parsed, time.max if end_of_day else time.min, tzinfo=timezone.utc)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date format. Expected YYYY-MM-DD.",
        )


def serialize_item(item: Item) -> ItemOut:
    cost = float(item.cost_price)
    selling = float(item.selling_price)
    return ItemOut(
        id=item.id,
        sku=item.sku,
        name=item.name,
        category_id=item.category_id,
        category_name=item.category.name if item.category else "Uncategorized",
        supplier_id=item.supplier_id,
        supplier_name=item.supplier.name if item.supplier else "Unknown",
        cost_price=round(cost, 2),
        selling_price=round(selling, 2),
        quantity=item.quantity,
        reorder_level=item.reorder_level,
        unit=item.unit,
        image_url=item.image_url,
        is_active=bool(item.is_active),
        stock_status=item.stock_status,
        inventory_value=round(cost * item.quantity, 2),
        retail_value=round(selling * item.quantity, 2),
        updated_at=item.updated_at,
    )


def _apply_item_filters(
    stmt,
    search: Optional[str],
    category_id: Optional[int],
    supplier_id: Optional[int],
    stock_status: Optional[str],
    start_dt: Optional[datetime] = None,
    end_dt: Optional[datetime] = None,
    include_archived: bool = False,
    archived_only: bool = False,
):
    if archived_only:
        stmt = stmt.where(Item.is_active.is_(False))
    elif not include_archived:
        stmt = stmt.where(Item.is_active.is_(True))

    if search and search.strip():
        term = f"%{_escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(
                Item.name.ilike(term, escape="\\"),
                Item.sku.ilike(term, escape="\\"),
                Category.name.ilike(term, escape="\\"),
                Supplier.name.ilike(term, escape="\\"),
            )
        )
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
    return stmt


def _get_sort_column(sort_by: str):
    sort_col_map = {
        "name": Item.name,
        "sku": Item.sku,
        "category": Category.name,
        "supplier": Supplier.name,
        "quantity": Item.quantity,
        "cost_price": Item.cost_price,
        "selling_price": Item.selling_price,
        "reorder_level": Item.reorder_level,
        "updated_at": Item.updated_at,
    }
    return sort_col_map.get(sort_by, Item.updated_at)


@router.get("", response_model=PaginatedItemsOut)
def list_items(
    search: Optional[str] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    supplier_id: Optional[int] = Query(default=None),
    stock_status: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    sort_by: str = Query(
        default="updated_at",
        pattern="^(name|sku|category|supplier|quantity|cost_price|selling_price|reorder_level|updated_at)$",
    ),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    limit: Optional[int] = Query(default=None, ge=1, le=200),
    include_archived: bool = Query(default=False),
    archived_only: bool = Query(default=False),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_status = _normalize_status(stock_status, status_filter)
    effective_page_size = limit if limit is not None else page_size

    base_stmt = (
        select(Item)
        .join(Category, Item.category_id == Category.id)
        .join(Supplier, Item.supplier_id == Supplier.id)
        .options(joinedload(Item.category), joinedload(Item.supplier))
    )
    filtered = _apply_item_filters(
        base_stmt,
        search,
        category_id,
        supplier_id,
        effective_status,
        include_archived=include_archived,
        archived_only=archived_only,
    )

    count_stmt = (
        select(func.count(Item.id))
        .join(Category, Item.category_id == Category.id)
        .join(Supplier, Item.supplier_id == Supplier.id)
    )
    count_stmt = _apply_item_filters(
        count_stmt,
        search,
        category_id,
        supplier_id,
        effective_status,
        include_archived=include_archived,
        archived_only=archived_only,
    )
    total = int(db.execute(count_stmt).scalar_one() or 0)

    sort_col = _get_sort_column(sort_by)
    order_clause = asc(sort_col) if sort_dir == "asc" else desc(sort_col)

    items = (
        db.execute(
            filtered.order_by(order_clause, Item.id.asc())
            .offset((page - 1) * effective_page_size)
            .limit(effective_page_size)
        )
        .scalars()
        .all()
    )

    total_pages = max(1, math.ceil(total / effective_page_size)) if total > 0 else 1
    return PaginatedItemsOut(
        items=[serialize_item(item) for item in items],
        total=total,
        page=page,
        page_size=effective_page_size,
        total_pages=total_pages,
    )


@router.get("/report-data", response_model=StockSheetReportOut)
def get_stock_sheet_report_data(
    search: Optional[str] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    supplier_id: Optional[int] = Query(default=None),
    stock_status: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    sort_by: str = Query(
        default="sku",
        pattern="^(name|sku|category|supplier|quantity|cost_price|selling_price|reorder_level|updated_at)$",
    ),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    include_archived: bool = Query(default=False),
    archived_only: bool = Query(default=False),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns ALL filtered items (unpaginated) with summary totals for Print Preview and multi-page A4 PDF."""
    effective_status = _normalize_status(stock_status, status_filter)
    start_dt = _parse_optional_date(start_date, end_of_day=False)
    end_dt = _parse_optional_date(end_date, end_of_day=True)

    stmt = (
        select(Item)
        .join(Category, Item.category_id == Category.id)
        .join(Supplier, Item.supplier_id == Supplier.id)
        .options(joinedload(Item.category), joinedload(Item.supplier))
    )
    stmt = _apply_item_filters(
        stmt,
        search,
        category_id,
        supplier_id,
        effective_status,
        start_dt,
        end_dt,
        include_archived=include_archived,
        archived_only=archived_only,
    )
    sort_col = _get_sort_column(sort_by)
    order_clause = asc(sort_col) if sort_dir == "asc" else desc(sort_col)
    items = db.execute(stmt.order_by(order_clause, Item.id.asc())).scalars().all()

    serialized = [serialize_item(i) for i in items]
    total_units = sum(i.quantity for i in serialized)
    total_cost = round(sum(i.inventory_value for i in serialized), 2)
    total_retail = round(sum(i.retail_value for i in serialized), 2)
    low_count = sum(1 for i in serialized if i.stock_status == "low_stock")
    out_count = sum(1 for i in serialized if i.stock_status == "out_of_stock")

    cat_name = None
    if category_id is not None:
        cat = db.get(Category, category_id)
        cat_name = cat.name if cat else f"Category #{category_id}"

    sup_name = None
    if supplier_id is not None:
        sup = db.get(Supplier, supplier_id)
        sup_name = sup.name if sup else f"Supplier #{supplier_id}"

    status_labels = {
        "in_stock": "In Stock",
        "low_stock": "Low Stock",
        "out_of_stock": "Out of Stock",
    }

    applied_filters = {
        "search": search.strip() if search and search.strip() else "None",
        "category": cat_name or "All Categories",
        "supplier": sup_name or "All Suppliers",
        "status": status_labels.get(effective_status, "All Statuses"),
        "date_range": (
            f"{start_date or '...'} to {end_date or '...'}"
            if (start_date or end_date)
            else "All Dates"
        ),
    }

    return StockSheetReportOut(
        generated_at=utc_now(),
        applied_filters=applied_filters,
        summary=StockSheetSummary(
            total_items=len(serialized),
            total_units=total_units,
            total_cost_value=total_cost,
            total_retail_value=total_retail,
            low_stock_count=low_count,
            out_of_stock_count=out_count,
        ),
        items=serialized,
    )


@router.get("/export/csv")
def export_items_csv(
    search: Optional[str] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    supplier_id: Optional[int] = Query(default=None),
    stock_status: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    include_archived: bool = Query(default=False),
    archived_only: bool = Query(default=False),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    effective_status = _normalize_status(stock_status, status_filter)
    stmt = (
        select(Item)
        .join(Category, Item.category_id == Category.id)
        .join(Supplier, Item.supplier_id == Supplier.id)
        .options(joinedload(Item.category), joinedload(Item.supplier))
    )
    stmt = _apply_item_filters(
        stmt,
        search,
        category_id,
        supplier_id,
        effective_status,
        include_archived=include_archived,
        archived_only=archived_only,
    )
    items = db.execute(stmt.order_by(Item.sku.asc())).scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "SKU",
            "Item Name",
            "Category",
            "Supplier",
            "Cost Price",
            "Selling Price",
            "Quantity",
            "Unit",
            "Reorder Level",
            "Status",
            "Inventory Value (Cost)",
            "Retail Value",
            "Updated At (UTC)",
        ]
    )
    status_labels = {
        "in_stock": "In Stock",
        "low_stock": "Low Stock",
        "out_of_stock": "Out of Stock",
    }
    for item in items:
        cost = float(item.cost_price)
        selling = float(item.selling_price)
        writer.writerow(
            [
                _csv_safe(item.sku),
                _csv_safe(item.name),
                _csv_safe(item.category.name if item.category else ""),
                _csv_safe(item.supplier.name if item.supplier else ""),
                f"{cost:.2f}",
                f"{selling:.2f}",
                item.quantity,
                _csv_safe(item.unit),
                item.reorder_level,
                status_labels[item.stock_status],
                f"{cost * item.quantity:.2f}",
                f"{selling * item.quantity:.2f}",
                item.updated_at.isoformat() if item.updated_at else "",
            ]
        )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="doudi-inventory.csv"'},
    )


@router.get("/import/template")
def download_import_template(_user: User = Depends(get_current_user)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "sku",
            "name",
            "category",
            "supplier",
            "cost_price",
            "selling_price",
            "quantity",
            "reorder_level",
            "unit",
            "image_url",
        ]
    )
    writer.writerow(
        [
            "VS-ACC-101",
            "ProLink USB4 240W Braided Cable (2m)",
            "Power & Accessories",
            "VoltGrid Components Ltd.",
            "11.50",
            "24.99",
            "85",
            "20",
            "pcs",
            "/static/images/cable.svg",
        ]
    )
    writer.writerow(
        [
            "VS-STR-102",
            "VelocityX 4TB PCIe Gen5 NVMe SSD",
            "Storage & Memory",
            "Apex Silicon Distribution",
            "225.00",
            "349.00",
            "14",
            "8",
            "pcs",
            "/static/images/ssd.svg",
        ]
    )
    writer.writerow(
        [
            "VS-NET-103",
            "FiberLink 10G SFP+ Optical Transceiver (Pack of 4)",
            "Networking & Cloud",
            "Pacific Link Hardware",
            "88.00",
            "149.00",
            "12",
            "5",
            "pack",
            "/static/images/switch.svg",
        ]
    )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="doudi-import-template.csv"'},
    )


HEADER_ALIASES = {
    "sku": "sku",
    "barcode": "sku",
    "sku/barcode": "sku",
    "item_sku": "sku",
    "name": "name",
    "item_name": "name",
    "product_name": "name",
    "item": "name",
    "category": "category",
    "category_name": "category",
    "supplier": "supplier",
    "supplier_name": "supplier",
    "vendor": "supplier",
    "cost_price": "cost_price",
    "unit_cost": "cost_price",
    "cost": "cost_price",
    "selling_price": "selling_price",
    "sell_price": "selling_price",
    "price": "selling_price",
    "quantity": "quantity",
    "qty": "quantity",
    "stock": "quantity",
    "quantity_in_stock": "quantity",
    "reorder_level": "reorder_level",
    "reorder_threshold": "reorder_level",
    "min_stock": "reorder_level",
    "unit": "unit",
    "uom": "unit",
    "image_url": "image_url",
    "image": "image_url",
}


def _normalize_header(raw: Any) -> str:
    if raw is None:
        return ""
    key = str(raw).strip().lower().replace("-", "_").replace(" ", "_")
    return HEADER_ALIASES.get(key, key)


def _parse_spreadsheet_rows(filename: str, raw_bytes: bytes) -> List[Tuple[int, Dict[str, Any]]]:
    ext = Path(filename).suffix.lower()
    rows_out: List[Tuple[int, Dict[str, Any]]] = []

    if ext == ".csv":
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1")
        reader = csv.reader(io.StringIO(text))
        raw_rows = list(reader)
        if not raw_rows:
            return []
        headers = [_normalize_header(h) for h in raw_rows[0]]
        for idx, values in enumerate(raw_rows[1:], start=2):
            if not any(str(v).strip() for v in values):
                continue
            row_dict = {
                headers[i]: (values[i].strip() if i < len(values) and values[i] is not None else "")
                for i in range(len(headers))
                if headers[i]
            }
            rows_out.append((idx, row_dict))
        return rows_out

    if ext == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Excel import requires openpyxl installed on the backend.",
            )
        try:
            wb = load_workbook(filename=io.BytesIO(raw_bytes), read_only=True, data_only=True)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unable to read Excel workbook: {exc}",
            )
        sheet = wb.active
        sheet_iter = sheet.iter_rows(values_only=True)
        try:
            first_row = next(sheet_iter)
        except StopIteration:
            wb.close()
            return []
        headers = [_normalize_header(h) for h in first_row]
        for idx, values in enumerate(sheet_iter, start=2):
            if not values or not any(v is not None and str(v).strip() != "" for v in values):
                continue
            row_dict = {
                headers[i]: (str(values[i]).strip() if i < len(values) and values[i] is not None else "")
                for i in range(len(headers))
                if headers[i]
            }
            rows_out.append((idx, row_dict))
        wb.close()
        return rows_out

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported file type. Please upload a .csv or .xlsx spreadsheet.",
    )


@router.post("/import", response_model=BulkImportResultOut)
async def bulk_import_items(
    file: UploadFile = File(...),
    update_existing: bool = Form(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing filename.")

    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Spreadsheet exceeds the 10 MB upload limit.",
        )

    parsed_rows = _parse_spreadsheet_rows(file.filename, raw_bytes)
    if not parsed_rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file contains no data rows.",
        )

    # Preload lookups in memory so 100+ / 1,000+ row imports run fast without N+1 queries
    cat_map = {c.name.lower(): c for c in db.execute(select(Category)).scalars().all()}
    sup_map = {s.name.lower(): s for s in db.execute(select(Supplier)).scalars().all()}
    item_map = {i.sku.upper(): i for i in db.execute(select(Item)).scalars().all()}

    created_count = 0
    updated_count = 0
    skipped_count = 0
    auto_categories: List[str] = []
    auto_suppliers: List[str] = []
    errors: List[BulkImportRowError] = []

    for row_num, row in parsed_rows:
        sku = (row.get("sku") or "").strip().upper()
        name = (row.get("name") or "").strip()
        cat_name = (row.get("category") or "").strip() or "General Electronics"
        sup_name = (row.get("supplier") or "").strip() or "Default Supplier"
        unit = (row.get("unit") or "pcs").strip() or "pcs"
        image_url = (row.get("image_url") or "").strip() or None

        if len(sku) < 2:
            errors.append(BulkImportRowError(row=row_num, sku=sku or None, error="Missing or invalid SKU (min 2 chars)."))
            skipped_count += 1
            continue
        if len(name) < 2:
            errors.append(BulkImportRowError(row=row_num, sku=sku, error="Missing or invalid item name (min 2 chars)."))
            skipped_count += 1
            continue

        try:
            cost_price = Decimal(str(row.get("cost_price", "0")).replace("$", "").replace(",", "") or "0").quantize(Decimal("0.01"))
            selling_price = Decimal(str(row.get("selling_price", "0")).replace("$", "").replace(",", "") or "0").quantize(Decimal("0.01"))
            if cost_price < 0 or selling_price < 0:
                raise ValueError("Prices must be non-negative.")
        except (InvalidOperation, ValueError):
            errors.append(BulkImportRowError(row=row_num, sku=sku, error="Invalid cost_price or selling_price."))
            skipped_count += 1
            continue

        try:
            qty_raw = str(row.get("quantity", "0") or "0").replace(",", "")
            reorder_raw = str(row.get("reorder_level", "10") or "10").replace(",", "")
            quantity = int(float(qty_raw))
            reorder_level = int(float(reorder_raw))
            if quantity < 0 or reorder_level < 0:
                raise ValueError("Quantity and reorder level must be non-negative.")
        except ValueError:
            errors.append(BulkImportRowError(row=row_num, sku=sku, error="Quantity and reorder_level must be whole numbers ≥ 0."))
            skipped_count += 1
            continue

        # Resolve or auto-create Category
        cat_obj = cat_map.get(cat_name.lower())
        if not cat_obj:
            cat_obj = Category(name=cat_name, description="Auto-created during bulk import")
            db.add(cat_obj)
            db.flush()
            cat_map[cat_name.lower()] = cat_obj
            auto_categories.append(cat_name)

        # Resolve or auto-create Supplier
        sup_obj = sup_map.get(sup_name.lower())
        if not sup_obj:
            sup_obj = Supplier(name=sup_name, contact_name="Primary Contact")
            db.add(sup_obj)
            db.flush()
            sup_map[sup_name.lower()] = sup_obj
            auto_suppliers.append(sup_name)

        existing = item_map.get(sku)
        if existing:
            if not update_existing:
                errors.append(
                    BulkImportRowError(
                        row=row_num,
                        sku=sku,
                        error="Duplicate SKU skipped (enable 'Update existing SKUs' to overwrite).",
                    )
                )
                skipped_count += 1
                continue

            delta = quantity - existing.quantity
            existing.name = name
            existing.category_id = cat_obj.id
            existing.supplier_id = sup_obj.id
            existing.cost_price = cost_price
            existing.selling_price = selling_price
            existing.quantity = quantity
            existing.reorder_level = reorder_level
            existing.unit = unit
            if image_url:
                existing.image_url = image_url
            existing.updated_at = utc_now()

            if delta != 0:
                db.add(
                    StockMovement(
                        item_id=existing.id,
                        user_id=current_user.id,
                        movement_type="adjustment",
                        quantity_change=delta,
                        note=f"Bulk import update ({file.filename})",
                    )
                )
            updated_count += 1
        else:
            new_item = Item(
                sku=sku,
                name=name,
                category_id=cat_obj.id,
                supplier_id=sup_obj.id,
                cost_price=cost_price,
                selling_price=selling_price,
                quantity=quantity,
                reorder_level=reorder_level,
                unit=unit,
                image_url=image_url,
                updated_at=utc_now(),
            )
            db.add(new_item)
            db.flush()
            item_map[sku] = new_item

            if quantity > 0:
                db.add(
                    StockMovement(
                        item_id=new_item.id,
                        user_id=current_user.id,
                        movement_type="stock_in",
                        quantity_change=quantity,
                        note=f"Bulk import opening stock ({file.filename})",
                    )
                )
            created_count += 1

    db.commit()

    return BulkImportResultOut(
        filename=file.filename,
        total_rows=len(parsed_rows),
        created_count=created_count,
        updated_count=updated_count,
        skipped_count=skipped_count,
        auto_created_categories=auto_categories,
        auto_created_suppliers=auto_suppliers,
        errors=errors[:50],  # cap returned preview list to 50 error items
    )


@router.post("/upload-image")
async def upload_item_image(
    file: UploadFile = File(...),
    _user: User = Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing filename.")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image format. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image size exceeds the {settings.max_upload_mb} MB limit.",
        )
    if not _is_valid_raster_image(ext, content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file content does not match a valid raster image format.",
        )

    image_url = upload_product_image(ext=ext, content=content)
    return {
        "image_url": image_url,
        "storage": "s3" if get_settings().is_s3_configured else "local",
    }


@router.get("/{item_id}/sales", response_model=ItemSalesHistoryOut)
def get_item_sales_history(
    item_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Product Buyer Lookup: returns every sale for a specific product with buyer, discount & payment info."""
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")

    sale_items = (
        db.execute(
            select(SaleItem)
            .join(Sale, SaleItem.sale_id == Sale.id)
            .where(SaleItem.item_id == item_id)
            .options(
                joinedload(SaleItem.sale).joinedload(Sale.customer),
                joinedload(SaleItem.sale).joinedload(Sale.user),
            )
            .order_by(desc(Sale.created_at), desc(Sale.id), desc(SaleItem.id))
        )
        .scalars()
        .all()
    )

    rows: List[ItemSaleBuyerRow] = []
    total_units_sold = 0
    total_revenue = Decimal("0.00")
    seen_sale_ids = set()

    for si in sale_items:
        sale = si.sale
        seen_sale_ids.add(sale.id)
        total_units_sold += si.quantity

        line_total = Decimal(si.line_total)
        sale_subtotal = Decimal(sale.subtotal)
        sale_discount = Decimal(sale.discount_amount)

        # Prorate order-level discount across lines (exact match to sale.total_amount for 1-item sales)
        if sale_subtotal > 0 and sale_discount > 0:
            prorated_order_discount = (line_total * sale_discount / sale_subtotal).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        else:
            prorated_order_discount = Decimal("0.00")

        final_paid = max(
            Decimal("0.00"),
            (line_total - prorated_order_discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        )
        total_revenue += final_paid

        rows.append(
            ItemSaleBuyerRow(
                sale_id=sale.id,
                invoice_no=sale.invoice_no,
                customer_id=sale.customer_id,
                customer_name=sale.customer.name if sale.customer else "Walk-in Customer",
                customer_phone=sale.customer.phone if sale.customer else None,
                quantity_sold=si.quantity,
                unit_price=round(float(si.unit_price), 2),
                item_discount=round(float(si.item_discount), 2),
                line_total=round(float(line_total), 2),
                has_discount=bool(sale.has_discount or si.item_discount > 0),
                discount_type=sale.discount_type,
                discount_value=round(float(sale.discount_value), 2),
                discount_amount=round(float(prorated_order_discount + Decimal(si.item_discount)), 2),
                final_paid_amount=round(float(final_paid), 2),
                sale_total_amount=round(float(sale.total_amount), 2),
                payment_method=sale.payment_method,
                payment_status=sale.payment_status,
                paid_at=sale.paid_at,
                payment_reference=sale.payment_reference,
                delivery_by=sale.delivery_by or "Self Pickup",
                delivery_contact=sale.delivery_contact,
                delivery_tracking_no=sale.delivery_tracking_no,
                delivery_fee=round(float(sale.delivery_fee or 0), 2),
                delivery_fee_paid_by=sale.delivery_fee_paid_by or "customer",
                delivery_status=sale.delivery_status or "picked_up",
                delivered_at=sale.delivered_at,
                sold_at=sale.created_at,
                sold_by=sale.user.username if sale.user else "system",
            )
        )

    return ItemSalesHistoryOut(
        item_id=item.id,
        item_sku=item.sku,
        item_name=item.name,
        item_unit=item.unit,
        current_stock=item.quantity,
        selling_price=round(float(item.selling_price), 2),
        total_units_sold=total_units_sold,
        total_sales_count=len(seen_sale_ids),
        total_revenue=round(float(total_revenue), 2),
        sales=rows,
    )


@router.get("/{item_id}", response_model=ItemOut)
def get_item(
    item_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = (
        db.execute(
            select(Item)
            .where(Item.id == item_id)
            .options(joinedload(Item.category), joinedload(Item.supplier))
        )
        .scalar_one_or_none()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
    return serialize_item(item)


@router.post("", response_model=ItemOut, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: ItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    duplicate = db.execute(select(Item).where(Item.sku == payload.sku)).scalar_one_or_none()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An item with SKU '{payload.sku}' already exists.",
        )

    category = db.get(Category, payload.category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid category_id.")

    supplier = db.get(Supplier, payload.supplier_id)
    if not supplier:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid supplier_id.")

    item = Item(
        sku=payload.sku,
        name=payload.name,
        category_id=payload.category_id,
        supplier_id=payload.supplier_id,
        cost_price=payload.cost_price,
        selling_price=payload.selling_price,
        quantity=payload.quantity,
        reorder_level=payload.reorder_level,
        unit=payload.unit,
        image_url=payload.image_url,
        updated_at=utc_now(),
    )
    db.add(item)
    db.flush()

    if payload.quantity > 0:
        db.add(
            StockMovement(
                item_id=item.id,
                user_id=current_user.id,
                movement_type="stock_in",
                quantity_change=payload.quantity,
                note="Initial opening stock balance on item creation",
            )
        )

    db.commit()
    db.refresh(item)
    item = (
        db.execute(
            select(Item)
            .where(Item.id == item.id)
            .options(joinedload(Item.category), joinedload(Item.supplier))
        )
        .scalar_one()
    )
    return serialize_item(item)


@router.put("/{item_id}", response_model=ItemOut)
def update_item(
    item_id: int,
    payload: ItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")

    if payload.sku is not None and payload.sku != item.sku:
        duplicate = db.execute(
            select(Item).where(Item.sku == payload.sku, Item.id != item_id)
        ).scalar_one_or_none()
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"SKU '{payload.sku}' is already in use by another item.",
            )
        item.sku = payload.sku

    if payload.category_id is not None:
        if not db.get(Category, payload.category_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid category_id.")
        item.category_id = payload.category_id

    if payload.supplier_id is not None:
        if not db.get(Supplier, payload.supplier_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid supplier_id.")
        item.supplier_id = payload.supplier_id

    if payload.name is not None:
        item.name = payload.name.strip()
    if payload.cost_price is not None:
        item.cost_price = payload.cost_price
    if payload.selling_price is not None:
        item.selling_price = payload.selling_price
    if payload.reorder_level is not None:
        item.reorder_level = payload.reorder_level
    if payload.unit is not None:
        item.unit = payload.unit.strip()
    if payload.image_url is not None:
        item.image_url = payload.image_url.strip() or None
    if payload.is_active is not None:
        item.is_active = payload.is_active

    if payload.quantity is not None and payload.quantity != item.quantity:
        delta = payload.quantity - item.quantity
        item.quantity = payload.quantity
        db.add(
            StockMovement(
                item_id=item.id,
                user_id=current_user.id,
                movement_type="adjustment",
                quantity_change=delta,
                note="Quantity updated directly via item edit form",
            )
        )

    item.updated_at = utc_now()
    db.commit()
    item = (
        db.execute(
            select(Item)
            .where(Item.id == item.id)
            .options(joinedload(Item.category), joinedload(Item.supplier))
        )
        .scalar_one()
    )
    return serialize_item(item)


@router.post("/{item_id}/archive", response_model=ItemOut)
def archive_item(
    item_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
    item.is_active = False
    item.updated_at = utc_now()
    db.commit()
    item = (
        db.execute(
            select(Item)
            .where(Item.id == item_id)
            .options(joinedload(Item.category), joinedload(Item.supplier))
        )
        .scalar_one()
    )
    return serialize_item(item)


@router.post("/{item_id}/restore", response_model=ItemOut)
def restore_item(
    item_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")
    item.is_active = True
    item.updated_at = utc_now()
    db.commit()
    item = (
        db.execute(
            select(Item)
            .where(Item.id == item_id)
            .options(joinedload(Item.category), joinedload(Item.supplier))
        )
        .scalar_one()
    )
    return serialize_item(item)


@router.delete("/{item_id}", response_model=ItemDeleteOut)
def delete_item(
    item_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """
    Soft-deletes (archives) any item that has past stock movements so historical
    audit trails and valuation reports are never corrupted. Items with zero
    historical movements may be permanently deleted.
    """
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found.")

    has_movements = db.execute(
        select(StockMovement.id).where(StockMovement.item_id == item_id).limit(1)
    ).scalar_one_or_none()
    has_sales = db.execute(
        select(SaleItem.id).where(SaleItem.item_id == item_id).limit(1)
    ).scalar_one_or_none()

    if has_movements is not None or has_sales is not None:
        item.is_active = False
        item.updated_at = utc_now()
        db.commit()
        return ItemDeleteOut(
            action="archived",
            id=item.id,
            sku=item.sku,
            is_active=False,
            message=(
                f"Item '{item.sku}' has past stock movements and was archived (is_active=false) "
                "to preserve historical reports."
            ),
        )

    sku = item.sku
    image_url = item.image_url
    db.delete(item)
    db.commit()

    # Clean up orphaned local or S3 product image when no other item references it
    if image_url:
        still_used = db.execute(
            select(Item.id).where(Item.image_url == image_url).limit(1)
        ).scalar_one_or_none()
        if not still_used:
            delete_product_image(image_url)

    return ItemDeleteOut(
        action="deleted",
        id=item_id,
        sku=sku,
        is_active=False,
        message=f"Item '{sku}' had no stock movements and was permanently deleted.",
    )
