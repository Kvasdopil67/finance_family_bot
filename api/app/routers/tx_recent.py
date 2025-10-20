from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import MetaData, Table, select, and_
from sqlalchemy.orm import Session

from ..deps import get_db, get_current_user_id

router = APIRouter(prefix="/transactions", tags=["transactions"])

def _tables(db: Session):
    bind = db.get_bind()
    md = MetaData()
    transactions = Table("transactions", md, autoload_with=bind)
    return transactions

@router.get("/recent_notes")
def recent_notes(
    type: str = Query(..., pattern="^[IE]$"),
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> List[str]:
    """
    Возвращает последние уникальные заметки (note) пользователя по типу операции.
    Порядок — от самых свежих к более старым. Уникальность по тексту заметки (регистрозависимо).
    """
    transactions = _tables(db)
    # заберём побольше и отфильтруем на Python'е для уникальности с сохранением порядка
    rows = db.execute(
        select(transactions.c.note)
        .where(
            and_(
                transactions.c.user_id == user_id,
                transactions.c.type == type,
                transactions.c.note.isnot(None),
                transactions.c.note != ""
            )
        )
        .order_by(transactions.c.occurred_at.desc())
        .limit(100)
    ).all()

    seen = set()
    result: List[str] = []
    for (note,) in rows:
        if note not in seen:
            seen.add(note)
            result.append(note)
        if len(result) >= limit:
            break
    return result
