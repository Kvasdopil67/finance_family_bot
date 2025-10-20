from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Table, MetaData, select, insert, func, and_
from sqlalchemy.orm import Session

from ..deps import get_db, get_current_user_id

router = APIRouter(prefix="/goals", tags=["goals"])

def _tables(db: Session):
    bind = db.get_bind()
    md = MetaData()
    goals = Table("goals", md, autoload_with=bind)
    goal_contribs = Table("goal_contributions", md, autoload_with=bind)
    fam_members = Table("family_members", md, autoload_with=bind)
    return goals, goal_contribs, fam_members

def _visible_goal_clause(goals: Table, fam_members: Table, user_id: int):
    """
    Условия видимости:
    - Личная цель: goals.is_family = FALSE и (goals.created_by_user_id = user_id OR goals.user_id = user_id)
      (user_id — поле было в старой схеме; поддержим совместимость)
    - Семейная цель: goals.is_family = TRUE и family_id ∈ семей, где пользователь состоит.
    """
    sub_fams = select(fam_members.c.family_id).where(fam_members.c.user_id == user_id)
    personal = (goals.c.is_family == False) & (
        (goals.c.created_by_user_id == user_id) | (goals.c.user_id == user_id)
    )
    family = (goals.c.is_family == True) & goals.c.family_id.in_(sub_fams)
    return personal | family

@router.post("")
def create_goal(
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    """
    JSON:
    {
      "name": "Отпуск",
      "target_amount": 300000,
      "deadline": "2026-06-01",      # опционально (YYYY-MM-DD)
      "is_family": false,            # если true — нужна family_id
      "family_id": 1                 # опционально (для семейной)
    }
    """
    goals, _, fam_members = _tables(db)

    name = (payload.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "name required")

    try:
        target_amount = Decimal(str(payload.get("target_amount")))
    except Exception:
        raise HTTPException(400, "target_amount must be number")

    if target_amount <= 0:
        raise HTTPException(400, "target_amount must be > 0")

    is_family = bool(payload.get("is_family") or False)
    family_id: Optional[int] = payload.get("family_id")

    deadline = payload.get("deadline")
    if deadline:
        # пусть БД сама парсит date через текстовое значение
        pass

    if is_family:
        if not family_id:
            raise HTTPException(400, "family_id required for family goal")
        # проверим членство в семье
        is_member = db.execute(
            select(fam_members.c.user_id).where(
                fam_members.c.family_id == family_id,
                fam_members.c.user_id == user_id,
            ).limit(1)
        ).first()
        if not is_member:
            raise HTTPException(403, "not a member of this family")

    # Вставка
    now = datetime.now(timezone.utc)
    ins = (
        insert(goals)
        .values(
            user_id=user_id,  # на случай старой логики
            family_id=family_id,
            name=name,
            target_amount=target_amount,
            include_family=False,  # для совместимости старого поля
            deadline=deadline,
            is_family=is_family,
            created_by_user_id=user_id,
            status="active",
            created_at=now,
        )
        .returning(
            goals.c.id, goals.c.name, goals.c.target_amount, goals.c.deadline,
            goals.c.is_family, goals.c.family_id, goals.c.status
        )
    )
    row = db.execute(ins).first()
    db.commit()
    return dict(row._mapping)

def _with_progress_query(goals: Table, goal_contribs: Table):
    return (
        select(
            goals.c.id,
            goals.c.name,
            goals.c.target_amount,
            goals.c.deadline,
            goals.c.is_family,
            goals.c.family_id,
            goals.c.status,
            func.coalesce(func.sum(goal_contribs.c.amount), 0).label("contributed"),
        )
        .select_from(
            goals.outerjoin(goal_contribs, goal_contribs.c.goal_id == goals.c.id)
        )
        .group_by(
            goals.c.id, goals.c.name, goals.c.target_amount, goals.c.deadline,
            goals.c.is_family, goals.c.family_id, goals.c.status
        )
    )

@router.get("")
def list_goals(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    goals, goal_contribs, fam_members = _tables(db)
    q = _with_progress_query(goals, goal_contribs).where(
        _visible_goal_clause(goals, fam_members, user_id)
    ).order_by(goals.c.created_at.desc())
    rows = db.execute(q).all()
    return [dict(r._mapping) for r in rows]

@router.get("/{goal_id}")
def goal_detail(
    goal_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    goals, goal_contribs, fam_members = _tables(db)
    q = _with_progress_query(goals, goal_contribs).where(
        and_(goals.c.id == goal_id, _visible_goal_clause(goals, fam_members, user_id))
    )
    row = db.execute(q).first()
    if not row:
        raise HTTPException(404, "goal not found")
    return dict(row._mapping)

@router.post("/{goal_id}/contribute")
def contribute_goal(
    goal_id: int,
    payload: Dict[str, Any],
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    """
    JSON: { "amount": 5000, "note": "от зарплаты" }
    """
    goals, goal_contribs, fam_members = _tables(db)

    # проверим видимость (и доступ)
    row = db.execute(
        select(goals.c.id, goals.c.is_family, goals.c.family_id, goals.c.created_by_user_id, goals.c.status)
        .where(goals.c.id == goal_id)
    ).first()
    if not row:
        raise HTTPException(404, "goal not found")

    is_family = bool(row.is_family)
    fam_id = row.family_id

    allowed = False
    if not is_family:
        # личная — только владелец
        allowed = (row.created_by_user_id == user_id)
    else:
        # семейная — любой член семьи
        is_member = db.execute(
            select(fam_members.c.user_id).where(
                fam_members.c.family_id == fam_id,
                fam_members.c.user_id == user_id,
            ).limit(1)
        ).first()
        allowed = bool(is_member)

    if not allowed:
        raise HTTPException(403, "forbidden")

    if row.status != "active":
        raise HTTPException(400, "goal is not active")

    try:
        amount = Decimal(str(payload.get("amount")))
    except Exception:
        raise HTTPException(400, "amount must be number")

    if amount <= 0:
        raise HTTPException(400, "amount must be > 0")

    note = (payload.get("note") or "").strip()
    now = datetime.now(timezone.utc)

    db.execute(
        insert(goal_contribs).values(
            goal_id=goal_id,
            user_id=user_id,
            amount=amount,
            occurred_at=now,
            note=note or None,
        )
    )
    db.commit()

    # вернём обновлённое состояние цели (с прогрессом)
    q = _with_progress_query(goals, goal_contribs).where(goals.c.id == goal_id)
    res = db.execute(q).first()
    return dict(res._mapping)
