from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models import Customer, Sale, User
from app.schemas import CustomerCreate, CustomerOut, CustomerUpdate

router = APIRouter(prefix="/api/customers", tags=["Customers"])


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _customer_to_out(db: Session, customer: Customer) -> CustomerOut:
    row = db.execute(
        select(
            func.count(Sale.id),
            func.coalesce(func.sum(Sale.total_amount), 0),
        ).where(Sale.customer_id == customer.id)
    ).one()
    return CustomerOut(
        id=customer.id,
        name=customer.name,
        phone=customer.phone,
        address=customer.address,
        note=customer.note,
        created_at=customer.created_at,
        sales_count=int(row[0] or 0),
        total_spent=round(float(row[1] or 0.0), 2),
    )


@router.get("", response_model=List[CustomerOut])
def list_customers(
    search: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(
            Customer,
            func.count(Sale.id).label("sales_count"),
            func.coalesce(func.sum(Sale.total_amount), 0).label("total_spent"),
        )
        .outerjoin(Sale, Sale.customer_id == Customer.id)
        .group_by(Customer.id)
        .order_by(Customer.name.asc(), Customer.id.asc())
    )
    if search and search.strip():
        term = f"%{_escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(
                Customer.name.ilike(term, escape="\\"),
                Customer.phone.ilike(term, escape="\\"),
            )
        )

    rows = db.execute(stmt).all()
    return [
        CustomerOut(
            id=cust.id,
            name=cust.name,
            phone=cust.phone,
            address=cust.address,
            note=cust.note,
            created_at=cust.created_at,
            sales_count=int(sales_count or 0),
            total_spent=round(float(total_spent or 0.0), 2),
        )
        for cust, sales_count, total_spent in rows
    ]


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return _customer_to_out(db, customer)


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = Customer(
        name=payload.name.strip(),
        phone=payload.phone,
        address=payload.address,
        note=payload.note,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return _customer_to_out(db, customer)


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    fields_set = payload.model_fields_set
    if "name" in fields_set and payload.name is not None:
        customer.name = payload.name.strip()
    if "phone" in fields_set:
        customer.phone = payload.phone
    if "address" in fields_set:
        customer.address = payload.address
    if "note" in fields_set:
        customer.note = payload.note

    db.commit()
    db.refresh(customer)
    return _customer_to_out(db, customer)


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_customer(
    customer_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    linked_sales = int(
        db.execute(select(func.count(Sale.id)).where(Sale.customer_id == customer_id)).scalar_one()
        or 0
    )
    if linked_sales > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete customer '{customer.name}' because {linked_sales} "
                "sale(s) reference this customer."
            ),
        )

    db.delete(customer)
    db.commit()
