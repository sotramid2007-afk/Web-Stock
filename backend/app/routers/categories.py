from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models import Category, Item, User
from app.schemas import CategoryCreate, CategoryOut, CategoryUpdate

router = APIRouter(prefix="/api/categories", tags=["Categories"])


def _category_to_out(db: Session, category: Category) -> CategoryOut:
    row = db.execute(
        select(
            func.count(Item.id),
            func.coalesce(func.sum(Item.quantity), 0),
            func.coalesce(func.sum(Item.quantity * Item.cost_price), 0),
        ).where(Item.category_id == category.id, Item.is_active.is_(True))
    ).one()
    return CategoryOut(
        id=category.id,
        name=category.name,
        description=category.description,
        item_count=int(row[0] or 0),
        total_units=int(row[1] or 0),
        total_value=round(float(row[2] or 0.0), 2),
    )


@router.get("", response_model=List[CategoryOut])
def list_categories(
    search: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(
            Category,
            func.count(Item.id).label("item_count"),
            func.coalesce(func.sum(Item.quantity), 0).label("total_units"),
            func.coalesce(func.sum(Item.quantity * Item.cost_price), 0).label("total_value"),
        )
        .outerjoin(Item, (Item.category_id == Category.id) & (Item.is_active.is_(True)))
        .group_by(Category.id)
        .order_by(Category.name.asc())
    )
    if search and search.strip():
        escaped = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        term = f"%{escaped}%"
        stmt = stmt.where(
            Category.name.ilike(term, escape="\\") | Category.description.ilike(term, escape="\\")
        )

    rows = db.execute(stmt).all()
    return [
        CategoryOut(
            id=cat.id,
            name=cat.name,
            description=cat.description,
            item_count=int(item_count or 0),
            total_units=int(total_units or 0),
            total_value=round(float(total_value or 0.0), 2),
        )
        for cat, item_count, total_units, total_value in rows
    ]


@router.get("/{category_id}", response_model=CategoryOut)
def get_category(
    category_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    return _category_to_out(db, category)


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    duplicate = db.execute(
        select(Category).where(func.lower(Category.name) == payload.name.lower())
    ).scalar_one_or_none()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Category '{payload.name}' already exists.",
        )

    category = Category(name=payload.name, description=payload.description)
    db.add(category)
    db.commit()
    db.refresh(category)
    return _category_to_out(db, category)


@router.put("/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    if payload.name is not None:
        cleaned = payload.name.strip()
        duplicate = db.execute(
            select(Category).where(
                func.lower(Category.name) == cleaned.lower(),
                Category.id != category_id,
            )
        ).scalar_one_or_none()
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Category '{cleaned}' already exists.",
            )
        category.name = cleaned

    if payload.description is not None:
        category.description = payload.description.strip() or None

    db.commit()
    db.refresh(category)
    return _category_to_out(db, category)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    linked_count = db.execute(
        select(func.count(Item.id)).where(Item.category_id == category_id)
    ).scalar_one()
    if linked_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete category '{category.name}' because {linked_count} "
                f"item(s) still belong to it. Reassign those items first."
            ),
        )

    db.delete(category)
    db.commit()
