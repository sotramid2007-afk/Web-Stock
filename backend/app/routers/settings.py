import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import require_admin
from app.models import Category, Item, StockMovement, Supplier, User, utc_now
from app.routers.items import _csv_safe
from app.schemas import (
    BackupRestoreOut,
    ClearSampleDataOut,
    ClearSampleDataRequest,
    DataSummaryOut,
)

router = APIRouter(prefix="/api/settings", tags=["Settings & Data Management"])
settings = get_settings()
MAX_BACKUP_BYTES = 25 * 1024 * 1024  # 25 MB


@router.get("/data-summary", response_model=DataSummaryOut)
def get_data_summary(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    items_count = int(
        db.execute(select(func.count(Item.id)).where(Item.is_active.is_(True))).scalar_one() or 0
    )
    archived_items_count = int(
        db.execute(select(func.count(Item.id)).where(Item.is_active.is_(False))).scalar_one() or 0
    )
    movements_count = int(db.execute(select(func.count(StockMovement.id))).scalar_one() or 0)
    categories_count = int(db.execute(select(func.count(Category.id))).scalar_one() or 0)
    suppliers_count = int(db.execute(select(func.count(Supplier.id))).scalar_one() or 0)
    admin_users_count = int(
        db.execute(select(func.count(User.id)).where(User.role == "admin")).scalar_one() or 0
    )
    staff_users_count = int(
        db.execute(select(func.count(User.id)).where(User.role == "staff")).scalar_one() or 0
    )

    is_empty = (
        items_count == 0
        and archived_items_count == 0
        and movements_count == 0
        and categories_count == 0
        and suppliers_count == 0
    )

    return DataSummaryOut(
        items_count=items_count,
        archived_items_count=archived_items_count,
        movements_count=movements_count,
        categories_count=categories_count,
        suppliers_count=suppliers_count,
        admin_users_count=admin_users_count,
        staff_users_count=staff_users_count,
        is_empty=is_empty,
    )


def _reset_auto_increment_sequences(db: Session) -> bool:
    dialect = db.bind.dialect.name if db.bind is not None else ""
    tables = ("stock_movements", "items", "categories", "suppliers")

    if dialect == "sqlite":
        has_seq = db.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
            )
        ).first()
        if has_seq:
            for tbl in tables:
                db.execute(
                    text("DELETE FROM sqlite_sequence WHERE name = :tbl"),
                    {"tbl": tbl},
                )
        return True

    if dialect == "postgresql":
        for tbl in tables:
            db.execute(
                text("SELECT setval(pg_get_serial_sequence(:tbl, 'id'), 1, false)"),
                {"tbl": tbl},
            )
        return True

    return False


def _cleanup_uploaded_item_images():
    upload_dir = Path(settings.upload_dir)
    if not upload_dir.is_dir():
        return
    for entry in upload_dir.iterdir():
        if entry.is_file() and entry.name != ".gitkeep":
            entry.unlink(missing_ok=True)


@router.post("/clear-data", response_model=ClearSampleDataOut)
def clear_sample_data(
    payload: ClearSampleDataRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """
    Admin-only reset to switch from beta/sample data to live production inventory.
    - Requires exact confirmation string 'CLEAR'.
    - Deletes all stock movements, items (active & archived), categories, and suppliers.
    - Preserves all Admin user accounts intact.
    - Resets auto-increment IDs cleanly for fresh real-data entry.
    """
    if payload.confirmation != "CLEAR":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation failed. You must type 'CLEAR' in uppercase to proceed.",
        )

    deleted_movements = int(db.execute(select(func.count(StockMovement.id))).scalar_one() or 0)
    deleted_items = int(db.execute(select(func.count(Item.id))).scalar_one() or 0)
    deleted_categories = int(db.execute(select(func.count(Category.id))).scalar_one() or 0)
    deleted_suppliers = int(db.execute(select(func.count(Supplier.id))).scalar_one() or 0)

    db.execute(delete(StockMovement))
    db.execute(delete(Item))
    db.execute(delete(Category))
    db.execute(delete(Supplier))

    deleted_staff_users = 0
    if payload.remove_staff_users:
        deleted_staff_users = int(
            db.execute(select(func.count(User.id)).where(User.role == "staff")).scalar_one() or 0
        )
        db.execute(delete(User).where(User.role == "staff"))

    sequences_reset = _reset_auto_increment_sequences(db)
    db.commit()

    _cleanup_uploaded_item_images()

    preserved_admins = int(
        db.execute(select(func.count(User.id)).where(User.role == "admin")).scalar_one() or 0
    )

    return ClearSampleDataOut(
        message="All sample/beta inventory data has been cleared. Admin accounts are preserved and IDs are reset.",
        deleted_items=deleted_items,
        deleted_movements=deleted_movements,
        deleted_categories=deleted_categories,
        deleted_suppliers=deleted_suppliers,
        deleted_staff_users=deleted_staff_users,
        preserved_admin_users=preserved_admins,
        sequences_reset=sequences_reset,
    )


# ---------------------------------------------------------------------------
# Full Backup & Restore (Admin Only)
# ---------------------------------------------------------------------------
def _collect_backup_snapshot(db: Session) -> dict:
    categories = db.execute(select(Category).order_by(Category.id.asc())).scalars().all()
    suppliers = db.execute(select(Supplier).order_by(Supplier.id.asc())).scalars().all()
    items = db.execute(select(Item).order_by(Item.id.asc())).scalars().all()
    movements = db.execute(select(StockMovement).order_by(StockMovement.id.asc())).scalars().all()
    users = db.execute(select(User).order_by(User.id.asc())).scalars().all()

    cat_names = {c.id: c.name for c in categories}
    sup_names = {s.id: s.name for s in suppliers}
    item_skus = {i.id: i.sku for i in items}
    usernames = {u.id: u.username for u in users}

    return {
        "schema_version": "1.0",
        "application": settings.app_name,
        "exported_at": utc_now().isoformat(),
        "counts": {
            "categories": len(categories),
            "suppliers": len(suppliers),
            "items": len(items),
            "active_items": sum(1 for i in items if i.is_active),
            "archived_items": sum(1 for i in items if not i.is_active),
            "stock_movements": len(movements),
            "users": len(users),
        },
        "data": {
            "categories": [
                {"id": c.id, "name": c.name, "description": c.description}
                for c in categories
            ],
            "suppliers": [
                {
                    "id": s.id,
                    "name": s.name,
                    "contact_name": s.contact_name,
                    "phone": s.phone,
                    "email": s.email,
                    "address": s.address,
                }
                for s in suppliers
            ],
            "items": [
                {
                    "id": i.id,
                    "sku": i.sku,
                    "name": i.name,
                    "category_id": i.category_id,
                    "category_name": cat_names.get(i.category_id, ""),
                    "supplier_id": i.supplier_id,
                    "supplier_name": sup_names.get(i.supplier_id, ""),
                    "cost_price": f"{float(i.cost_price):.2f}",
                    "selling_price": f"{float(i.selling_price):.2f}",
                    "quantity": i.quantity,
                    "reorder_level": i.reorder_level,
                    "unit": i.unit,
                    "image_url": i.image_url,
                    "is_active": bool(i.is_active),
                    "updated_at": i.updated_at.isoformat() if i.updated_at else None,
                }
                for i in items
            ],
            "stock_movements": [
                {
                    "id": m.id,
                    "item_id": m.item_id,
                    "item_sku": item_skus.get(m.item_id, ""),
                    "user_id": m.user_id,
                    "username": usernames.get(m.user_id, ""),
                    "movement_type": m.movement_type,
                    "quantity_change": m.quantity_change,
                    "note": m.note,
                    "created_at": m.created_at.isoformat() if m.created_at else None,
                }
                for m in movements
            ],
            # Sanitized user roster (never exports password hashes or WebAuthn keys)
            "users": [
                {
                    "id": u.id,
                    "username": u.username,
                    "email": u.email,
                    "role": u.role,
                    "created_at": u.created_at.isoformat() if u.created_at else None,
                }
                for u in users
            ],
        },
    }


@router.get("/backup/json")
def download_full_backup_json(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    snapshot = _collect_backup_snapshot(db)
    payload = json.dumps(snapshot, indent=2)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return StreamingResponse(
        iter([payload]),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="voltstock-backup-{stamp}.json"'
        },
    )


def _rows_to_csv_bytes(headers: list[str], rows: list[list]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_csv_safe(v) if isinstance(v, str) else v for v in row])
    return buf.getvalue().encode("utf-8")


@router.get("/backup/csv")
def download_full_backup_csv_zip(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Exports a ZIP archive containing clean CSV files for every inventory table."""
    snapshot = _collect_backup_snapshot(db)
    data = snapshot["data"]

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "categories.csv",
            _rows_to_csv_bytes(
                ["id", "name", "description"],
                [[c["id"], c["name"], c["description"] or ""] for c in data["categories"]],
            ),
        )
        zf.writestr(
            "suppliers.csv",
            _rows_to_csv_bytes(
                ["id", "name", "contact_name", "phone", "email", "address"],
                [
                    [
                        s["id"],
                        s["name"],
                        s["contact_name"],
                        s["phone"] or "",
                        s["email"] or "",
                        s["address"] or "",
                    ]
                    for s in data["suppliers"]
                ],
            ),
        )
        zf.writestr(
            "items.csv",
            _rows_to_csv_bytes(
                [
                    "id",
                    "sku",
                    "name",
                    "category_name",
                    "supplier_name",
                    "cost_price",
                    "selling_price",
                    "quantity",
                    "reorder_level",
                    "unit",
                    "is_active",
                    "image_url",
                    "updated_at",
                ],
                [
                    [
                        i["id"],
                        i["sku"],
                        i["name"],
                        i["category_name"],
                        i["supplier_name"],
                        i["cost_price"],
                        i["selling_price"],
                        i["quantity"],
                        i["reorder_level"],
                        i["unit"],
                        i["is_active"],
                        i["image_url"] or "",
                        i["updated_at"] or "",
                    ]
                    for i in data["items"]
                ],
            ),
        )
        zf.writestr(
            "stock_movements.csv",
            _rows_to_csv_bytes(
                ["id", "item_sku", "username", "movement_type", "quantity_change", "note", "created_at"],
                [
                    [
                        m["id"],
                        m["item_sku"],
                        m["username"],
                        m["movement_type"],
                        m["quantity_change"],
                        m["note"] or "",
                        m["created_at"] or "",
                    ]
                    for m in data["stock_movements"]
                ],
            ),
        )
        zf.writestr(
            "users.csv",
            _rows_to_csv_bytes(
                ["id", "username", "email", "role", "created_at"],
                [
                    [u["id"], u["username"], u["email"], u["role"], u["created_at"] or ""]
                    for u in data["users"]
                ],
            ),
        )

    zip_buffer.seek(0)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return StreamingResponse(
        iter([zip_buffer.getvalue()]),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="voltstock-backup-csv-{stamp}.zip"'
        },
    )


def _parse_iso_dt(raw: str | None) -> datetime:
    if not raw:
        return utc_now()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return utc_now()


@router.post("/restore/json", response_model=BackupRestoreOut)
async def restore_from_json_backup(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """
    Restores categories, suppliers, items (including archived flags), and stock movements
    from a VoltStock JSON backup file inside a single atomic transaction.
    Preserves all existing user accounts and passkeys intact.
    """
    if not file.filename or not file.filename.lower().endswith(".json"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload a valid VoltStock .json backup file.",
        )

    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_BACKUP_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Backup file exceeds the 25 MB limit.",
        )

    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
        data = parsed["data"]
        if not isinstance(data, dict):
            raise ValueError("Missing data object")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed JSON backup structure.",
        )

    categories_in = data.get("categories", [])
    suppliers_in = data.get("suppliers", [])
    items_in = data.get("items", [])
    movements_in = data.get("stock_movements", [])

    # Replace inventory tables cleanly in one atomic transaction while preserving users
    db.execute(delete(StockMovement))
    db.execute(delete(Item))
    db.execute(delete(Category))
    db.execute(delete(Supplier))
    _reset_auto_increment_sequences(db)

    cat_by_name: dict[str, Category] = {}
    cat_by_old_id: dict[int, Category] = {}
    for c in categories_in:
        name = str(c.get("name", "")).strip()
        if not name:
            continue
        obj = Category(name=name, description=c.get("description"))
        db.add(obj)
        db.flush()
        cat_by_name[name.lower()] = obj
        if c.get("id") is not None:
            cat_by_old_id[int(c["id"])] = obj

    sup_by_name: dict[str, Supplier] = {}
    sup_by_old_id: dict[int, Supplier] = {}
    for s in suppliers_in:
        name = str(s.get("name", "")).strip()
        if not name:
            continue
        obj = Supplier(
            name=name,
            contact_name=str(s.get("contact_name", "Primary Contact")).strip() or "Primary Contact",
            phone=s.get("phone"),
            email=s.get("email"),
            address=s.get("address"),
        )
        db.add(obj)
        db.flush()
        sup_by_name[name.lower()] = obj
        if s.get("id") is not None:
            sup_by_old_id[int(s["id"])] = obj

    item_by_sku: dict[str, Item] = {}
    item_by_old_id: dict[int, Item] = {}
    for it in items_in:
        sku = str(it.get("sku", "")).strip().upper()
        name = str(it.get("name", "")).strip()
        if not sku or not name:
            continue

        cat_obj = cat_by_old_id.get(it.get("category_id")) or cat_by_name.get(
            str(it.get("category_name", "")).strip().lower()
        )
        if not cat_obj:
            cat_obj = Category(name="Restored Category")
            db.add(cat_obj)
            db.flush()
            cat_by_name["restored category"] = cat_obj

        sup_obj = sup_by_old_id.get(it.get("supplier_id")) or sup_by_name.get(
            str(it.get("supplier_name", "")).strip().lower()
        )
        if not sup_obj:
            sup_obj = Supplier(name="Restored Supplier", contact_name="Primary Contact")
            db.add(sup_obj)
            db.flush()
            sup_by_name["restored supplier"] = sup_obj

        obj = Item(
            sku=sku,
            name=name,
            category_id=cat_obj.id,
            supplier_id=sup_obj.id,
            cost_price=Decimal(str(it.get("cost_price", "0.00"))).quantize(Decimal("0.01")),
            selling_price=Decimal(str(it.get("selling_price", "0.00"))).quantize(Decimal("0.01")),
            quantity=max(0, int(it.get("quantity", 0))),
            reorder_level=max(0, int(it.get("reorder_level", 10))),
            unit=str(it.get("unit", "pcs")).strip() or "pcs",
            image_url=it.get("image_url"),
            is_active=bool(it.get("is_active", True)),
            updated_at=_parse_iso_dt(it.get("updated_at")),
        )
        db.add(obj)
        db.flush()
        item_by_sku[sku] = obj
        if it.get("id") is not None:
            item_by_old_id[int(it["id"])] = obj

    users_by_username = {
        u.username.lower(): u for u in db.execute(select(User)).scalars().all()
    }
    restored_movements = 0
    for m in movements_in:
        item_obj = item_by_old_id.get(m.get("item_id")) or item_by_sku.get(
            str(m.get("item_sku", "")).strip().upper()
        )
        if not item_obj:
            continue
        mtype = m.get("movement_type")
        if mtype not in ("stock_in", "stock_out", "adjustment"):
            continue
        user_obj = users_by_username.get(str(m.get("username", "")).strip().lower()) or admin
        db.add(
            StockMovement(
                item_id=item_obj.id,
                user_id=user_obj.id,
                movement_type=mtype,
                quantity_change=int(m.get("quantity_change", 0)),
                note=m.get("note"),
                created_at=_parse_iso_dt(m.get("created_at")),
            )
        )
        restored_movements += 1

    db.commit()

    return BackupRestoreOut(
        message="Inventory backup restored successfully.",
        restored_categories=len(cat_by_name),
        restored_suppliers=len(sup_by_name),
        restored_items=len(item_by_sku),
        restored_movements=restored_movements,
    )
