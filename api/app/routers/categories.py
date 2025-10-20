from fastapi import APIRouter, Depends
from sqlalchemy import select, insert
from sqlalchemy.orm import Session
from ..deps import get_db, get_current_user_id
from ..models import Category, CategoryScope, TxType
from ..schemas import CategoryCreateIn, CategoryOut

router = APIRouter(prefix="/categories", tags=["categories"])

@router.get("", response_model=list[CategoryOut])
def list_categories(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Category).where(
            (Category.scope == CategoryScope.global_) |
            ((Category.scope == CategoryScope.user) & (Category.owner_id == user_id))
        ).order_by(Category.name.asc())
    ).scalars().all()
    return [
        CategoryOut(id=c.id, name=c.name, type=c.type.value, scope=c.scope.value)
        for c in rows
    ]

@router.post("", response_model=CategoryOut)
def create_category(body: CategoryCreateIn, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    tx_type = TxType.income if body.type == "I" else TxType.expense
    res = db.execute(
        insert(Category)
        .values(scope=CategoryScope.user, owner_id=user_id, type=tx_type, name=body.name)
        .returning(Category.id)
    )
    cid = res.scalar_one()
    db.commit()
    c = db.execute(select(Category).where(Category.id == cid)).scalar_one()
    return CategoryOut(id=c.id, name=c.name, type=c.type.value, scope=c.scope.value)
