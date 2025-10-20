from datetime import datetime, timedelta, timezone
from typing import Literal, Optional, Dict, Any, List, Tuple
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_, cast, Date
from sqlalchemy.orm import Session
from ..deps import get_db, get_current_user_id
from ..models import Transaction, Category, FamilyMember, TxType, CategoryScope

router = APIRouter(prefix="/reports", tags=["reports"])

Period = Literal["month", "quarter", "year"]

def _period_bounds(now: datetime, period: Period) -> Tuple[datetime, datetime]:
    z = timezone.utc
    if period == "month":
        start = datetime(now.year, now.month, 1, tzinfo=z)
        # следующий месяц - 1 день
        if now.month == 12:
            end = datetime(now.year + 1, 1, 1, tzinfo=z)
        else:
            end = datetime(now.year, now.month + 1, 1, tzinfo=z)
    elif period == "quarter":
        q = (now.month - 1) // 3  # 0..3
        start_month = 1 + q * 3
        start = datetime(now.year, start_month, 1, tzinfo=z)
        end_month = start_month + 3
        if end_month > 12:
            end = datetime(now.year + 1, 1, 1, tzinfo=z)
        else:
            end = datetime(now.year, end_month, 1, tzinfo=z)
    else:  # year
        start = datetime(now.year, 1, 1, tzinfo=z)
        end = datetime(now.year + 1, 1, 1, tzinfo=z)
    return start, end

def _ensure_member(db: Session, user_id: int, family_id: int):
    fm = db.execute(
        select(FamilyMember).where(FamilyMember.user_id == user_id, FamilyMember.family_id == family_id)
    ).scalar_one_or_none()
    if not fm:
        raise HTTPException(status_code=403, detail="not a member of this family")

# ---------- ЛИЧНЫЕ ОТЧЁТЫ ----------

@router.get("/me/summary")
def my_summary(
    period: Period = Query(..., description="month|quarter|year"),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    now = datetime.now(timezone.utc)
    start, end = _period_bounds(now, period)
    rows = db.execute(
        select(Transaction.type, func.sum(Transaction.amount))
        .where(
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
            Transaction.occurred_at >= start,
            Transaction.occurred_at < end,
        )
        .group_by(Transaction.type)
    ).all()
    income = 0.0
    expense = 0.0
    for t, s in rows:
        v = float(s or 0)
        if (hasattr(t, "value") and t.value == "I") or t == TxType.income:
            income += v
        else:
            expense += v
    return {"period": period, "from": start.isoformat(), "to": end.isoformat(), "income": income, "expense": expense, "balance": income - expense}

@router.get("/me/pie")
def my_pie(
    period: Period = Query(...),
    tx_type: Literal["I", "E"] = Query(...),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    now = datetime.now(timezone.utc)
    start, end = _period_bounds(now, period)
    rows = db.execute(
        select(Category.name, func.sum(Transaction.amount))
        .join(Category, Category.id == Transaction.category_id, isouter=True)
        .where(
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
            Transaction.occurred_at >= start,
            Transaction.occurred_at < end,
            Transaction.type == (TxType.income if tx_type == "I" else TxType.expense),
        )
        .group_by(Category.name)
        .order_by(func.sum(Transaction.amount).desc())
    ).all()
    result = [{"label": (name or "без категории"), "value": float(s or 0)} for name, s in rows]
    return {"period": period, "type": tx_type, "data": result}

@router.get("/me/trend")
def my_trend(
    period: Period = Query(...),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    now = datetime.now(timezone.utc)
    start, end = _period_bounds(now, period)
    # Сумма доходов и расходов по дням
    rows = db.execute(
        select(
            cast(Transaction.occurred_at, Date).label("d"),
            Transaction.type,
            func.sum(Transaction.amount),
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
            Transaction.occurred_at >= start,
            Transaction.occurred_at < end,
        )
        .group_by("d", Transaction.type)
        .order_by("d")
    ).all()

    # Построим кумулятивный баланс
    # d -> {I:x, E:y}
    from collections import defaultdict, OrderedDict
    day_map: Dict[datetime, Dict[str, float]] = defaultdict(lambda: {"I": 0.0, "E": 0.0})
    for d, t, s in rows:
        key = "I" if (hasattr(t, "value") and t.value == "I") or t == TxType.income else "E"
        day_map[d]["I" if key == "I" else "E"] += float(s or 0)

    # Сгенерируем все дни периода
    dates: List[datetime] = []
    cur = start
    while cur < end:
        dates.append(cur.date())
        cur += timedelta(days=1)

    cum = 0.0
    series = []
    for d in dates:
        inc = day_map.get(d, {"I": 0.0, "E": 0.0})["I"]
        exp = day_map.get(d, {"I": 0.0, "E": 0.0})["E"]
        cum += inc - exp
        series.append({"date": d.isoformat(), "income": inc, "expense": exp, "balance": cum})

    return {"period": period, "from": start.date().isoformat(), "to": (end - timedelta(days=1)).date().isoformat(), "series": series}

# ---------- СЕМЕЙНЫЕ АГРЕГАТЫ (без детализации) ----------

@router.get("/family/{family_id}/summary")
def family_summary(
    family_id: int,
    period: Period = Query(...),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    _ensure_member(db, user_id, family_id)
    now = datetime.now(timezone.utc)
    start, end = _period_bounds(now, period)
    rows = db.execute(
        select(Transaction.type, func.sum(Transaction.amount))
        .where(
            Transaction.family_id == family_id,
            Transaction.deleted_at.is_(None),
            Transaction.occurred_at >= start,
            Transaction.occurred_at < end,
        )
        .group_by(Transaction.type)
    ).all()
    income = 0.0
    expense = 0.0
    for t, s in rows:
        v = float(s or 0)
        if (hasattr(t, "value") and t.value == "I") or t == TxType.income:
            income += v
        else:
            expense += v
    return {"period": period, "from": start.isoformat(), "to": end.isoformat(), "income": income, "expense": expense, "balance": income - expense}

@router.get("/family/{family_id}/pie")
def family_pie(
    family_id: int,
    period: Period = Query(...),
    tx_type: Literal["I", "E"] = Query(...),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    _ensure_member(db, user_id, family_id)
    now = datetime.now(timezone.utc)
    start, end = _period_bounds(now, period)
    rows = db.execute(
        select(Category.name, func.sum(Transaction.amount))
        .join(Category, Category.id == Transaction.category_id, isouter=True)
        .where(
            Transaction.family_id == family_id,
            Transaction.deleted_at.is_(None),
            Transaction.occurred_at >= start,
            Transaction.occurred_at < end,
            Transaction.type == (TxType.income if tx_type == "I" else TxType.expense),
        )
        .group_by(Category.name)
        .order_by(func.sum(Transaction.amount).desc())
    ).all()
    result = [{"label": (name or "без категории"), "value": float(s or 0)} for name, s in rows]
    return {"period": period, "type": tx_type, "data": result}

@router.get("/family/{family_id}/trend")
def family_trend(
    family_id: int,
    period: Period = Query(...),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    _ensure_member(db, user_id, family_id)
    now = datetime.now(timezone.utc)
    start, end = _period_bounds(now, period)

    rows = db.execute(
        select(
            cast(Transaction.occurred_at, Date).label("d"),
            Transaction.type,
            func.sum(Transaction.amount),
        )
        .where(
            Transaction.family_id == family_id,
            Transaction.deleted_at.is_(None),
            Transaction.occurred_at >= start,
            Transaction.occurred_at < end,
        )
        .group_by("d", Transaction.type)
        .order_by("d")
    ).all()

    from collections import defaultdict
    day_map = defaultdict(lambda: {"I": 0.0, "E": 0.0})
    for d, t, s in rows:
        key = "I" if (hasattr(t, "value") and t.value == "I") or t == TxType.income else "E"
        day_map[d]["I" if key == "I" else "E"] += float(s or 0)

    dates = []
    cur = start
    while cur < end:
        dates.append(cur.date())
        cur += timedelta(days=1)

    cum = 0.0
    series = []
    for d in dates:
        inc = day_map.get(d, {"I": 0.0, "E": 0.0})["I"]
        exp = day_map.get(d, {"I": 0.0, "E": 0.0})["E"]
        cum += inc - exp
        series.append({"date": d.isoformat(), "income": inc, "expense": exp, "balance": cum})

    return {"period": period, "from": start.date().isoformat(), "to": (end - timedelta(days=1)).date().isoformat(), "series": series}
