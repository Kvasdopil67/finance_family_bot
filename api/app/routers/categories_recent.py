from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ..deps import get_db, get_current_user_id
from ..models import Category, Transaction

router = APIRouter(prefix="/categories", tags=["categories"])

@router.get("/recent")
def recent_categories(
    tx_type: str = Query(..., alias="type", pattern="^(I|E)$"),
    limit: int = Query(5, ge=1, le=10),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    # берём последние по времени операции категории пользователя данного типа
    # исключаем NULL категории
    sub = (
        select(
            Transaction.category_id.label("category_id"),
            func.max(Transaction.occurred_at).label("last_used"),
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.type == tx_type,
            Transaction.category_id.isnot(None),
        )
        .group_by(Transaction.category_id)
        .subquery()
    )

    rows = (
        db.execute(
            select(Category.id, Category.name, Category.type)
            .join(sub, sub.c.category_id == Category.id)
            .where(Category.is_active == True)
            .order_by(sub.c.last_used.desc())
            .limit(limit)
        )
        .all()
    )

    return [{"id": r.id, "name": r.name, "type": r.type} for r in rows]
