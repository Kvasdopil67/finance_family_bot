from fastapi import APIRouter, Depends
from sqlalchemy import insert, select
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from uuid import uuid4
from ..deps import get_db, get_current_user_id
from ..models import Transaction, FamilyMember, TxType
from ..schemas import TransactionCreateIn, TransactionOut

router = APIRouter(prefix="/transactions", tags=["transactions"])

@router.post("", response_model=TransactionOut)
def create_tx(body: TransactionCreateIn, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    # Определим family_id: берём первую семью пользователя (MVP).
    fam = db.execute(select(FamilyMember.family_id).where(FamilyMember.user_id == user_id)).scalar_one_or_none()
    family_id = fam if fam else None

    # Конвертируем "I"/"E" -> Enum TxType.income/TxType.expense
    tx_type = TxType.income if body.type == "I" else TxType.expense

    occurred = body.occurred_at or datetime.now(timezone.utc)
    res = db.execute(
        insert(Transaction)
        .values(
            user_id=user_id,
            family_id=family_id,
            type=tx_type,
            category_id=body.category_id,
            amount=body.amount,
            currency="RUB",
            occurred_at=occurred,
            note=body.note,
            idempotency_key=uuid4(),
        ).returning(
            Transaction.id, Transaction.type, Transaction.amount, Transaction.currency,
            Transaction.category_id, Transaction.occurred_at, Transaction.note
        )
    )
    row = res.one()
    db.commit()
    t = row.type.value if hasattr(row.type, "value") else row.type
    return TransactionOut(
        id=row.id, type=t, amount=float(row.amount), currency=row.currency,
        category_id=row.category_id, occurred_at=row.occurred_at, note=row.note
    )

@router.get("/me", response_model=list[TransactionOut])
def my_tx(limit: int = 20, offset: int = 0, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            Transaction.id, Transaction.type, Transaction.amount, Transaction.currency,
            Transaction.category_id, Transaction.occurred_at, Transaction.note
        )
        .where(Transaction.user_id == user_id, Transaction.deleted_at.is_(None))
        .order_by(Transaction.occurred_at.desc())
        .limit(limit).offset(offset)
    ).all()
    out = []
    for r in rows:
        t = r.type.value if hasattr(r.type, "value") else r.type
        out.append(TransactionOut(
            id=r.id, type=t, amount=float(r.amount), currency=r.currency,
            category_id=r.category_id, occurred_at=r.occurred_at, note=r.note
        ))
    return out
