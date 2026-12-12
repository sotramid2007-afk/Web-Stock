from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models import Item, Supplier, User
from app.schemas import SupplierCreate, SupplierOut, SupplierUpdate

router = APIRouter(prefix="/api/suppliers", tags=["Suppliers"])


def _supplier_to_out(db: Session, supplier: Supplier) -> SupplierOut:
    count = db.execute(
        select(func.count(Item.id)).where(Item.supplier_id == supplier.id)
    ).scalar_one()
    return SupplierOut(
        id=supplier.id,
        name=supplier.name,
        contact_name=supplier.contact_name,
        phone=supplier.phone,
        email=supplier.email,
        address=supplier.address,
        item_count=int(count or 0),
    )


@router.get("", response_model=List[SupplierOut])
def list_suppliers(
    search: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Supplier, func.count(Item.id).label("item_count"))
        .outerjoin(Item, Item.supplier_id == Supplier.id)
        .group_by(Supplier.id)
        .order_by(Supplier.name.asc())
    )
    if search and search.strip():
        escaped = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        term = f"%{escaped}%"
        stmt = stmt.where(
            or_(
                Supplier.name.ilike(term, escape="\\"),
                Supplier.contact_name.ilike(term, escape="\\"),
                Supplier.email.ilike(term, escape="\\"),
                Supplier.phone.ilike(term, escape="\\"),
                Supplier.address.ilike(term, escape="\\"),
            )
        )

    rows = db.execute(stmt).all()
    return [
        SupplierOut(
            id=sup.id,
            name=sup.name,
            contact_name=sup.contact_name,
            phone=sup.phone,
            email=sup.email,
            address=sup.address,
            item_count=int(item_count or 0),
        )
        for sup, item_count in rows
    ]


@router.get("/{supplier_id}", response_model=SupplierOut)
def get_supplier(
    supplier_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    supplier = db.get(Supplier, supplier_id)
    if not supplier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found.")
    return _supplier_to_out(db, supplier)


@router.post("", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    duplicate = db.execute(
        select(Supplier).where(func.lower(Supplier.name) == payload.name.strip().lower())
    ).scalar_one_or_none()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Supplier '{payload.name}' already exists.",
        )

    supplier = Supplier(
        name=payload.name.strip(),
        contact_name=payload.contact_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        email=str(payload.email).lower() if payload.email else None,
        address=payload.address.strip() if payload.address else None,
    )
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return _supplier_to_out(db, supplier)


@router.put("/{supplier_id}", response_model=SupplierOut)
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    supplier = db.get(Supplier, supplier_id)
    if not supplier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found.")

    if payload.name is not None:
        cleaned = payload.name.strip()
        duplicate = db.execute(
            select(Supplier).where(
                func.lower(Supplier.name) == cleaned.lower(),
                Supplier.id != supplier_id,
            )
        ).scalar_one_or_none()
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Supplier '{cleaned}' already exists.",
            )
        supplier.name = cleaned

    if payload.contact_name is not None:
        supplier.contact_name = payload.contact_name.strip()
    if payload.phone is not None:
        supplier.phone = payload.phone.strip() or None
    if payload.email is not None:
        supplier.email = str(payload.email).lower()
    if payload.address is not None:
        supplier.address = payload.address.strip() or None

    db.commit()
    db.refresh(supplier)
    return _supplier_to_out(db, supplier)


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supplier(
    supplier_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    supplier = db.get(Supplier, supplier_id)
    if not supplier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found.")

    linked_count = db.execute(
        select(func.count(Item.id)).where(Item.supplier_id == supplier_id)
    ).scalar_one()
    if linked_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete supplier '{supplier.name}' because {linked_count} "
                f"item(s) still reference it. Reassign those items first."
            ),
        )

    db.delete(supplier)
    db.commit()
