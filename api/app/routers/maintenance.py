from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func, and_, delete
from ..deps import get_db, get_current_user_id
from ..models import Transaction, Category, Goal, GoalContribution, Family, FamilyMember

router = APIRouter(prefix="/maintenance", tags=["maintenance"])

@router.delete("/transactions/last")
def undo_last_transaction(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    # последняя по времени создания (или occurred_at — что у тебя логичнее)
    last_tx = db.execute(
        select(Transaction).where(Transaction.user_id == user_id)
        .order_by(Transaction.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if not last_tx:
        raise HTTPException(status_code=404, detail="Нет операций для отмены")

    db.delete(last_tx)
    db.commit()
    return {"deleted_id": last_tx.id}

@router.post("/wipe-self")
def wipe_self(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    # 1) взносы к целям пользователя
    db.execute(delete(GoalContribution).where(GoalContribution.user_id == user_id))
    # 2) цели пользователя
    db.execute(delete(Goal).where(Goal.user_id == user_id))
    # 3) операции пользователя
    db.execute(delete(Transaction).where(Transaction.user_id == user_id))
    # 4) личные категории (owner_id = user_id)
    db.execute(delete(Category).where(Category.owner_id == user_id))
    # 5) если пользователь владелец семьи без других участников — удалим семью,
    #    иначе просто удалим его членство
    # удалим членство пользователя во всех семьях
    db.execute(delete(FamilyMember).where(FamilyMember.user_id == user_id))
    # удалить семьи, где он владелец и больше никого не осталось
    empty_owner_families = db.execute(
        select(Family.id)
        .join(FamilyMember, FamilyMember.family_id == Family.id, isouter=True)
        .where(Family.owner_user_id == user_id)
        .group_by(Family.id)
        .having(func.count(FamilyMember.user_id) == 0)
    ).scalars().all()
    if empty_owner_families:
        db.execute(delete(Family).where(Family.id.in_(empty_owner_families)))

    db.commit()
    return {"status": "ok", "removed_owner_families": empty_owner_families}
