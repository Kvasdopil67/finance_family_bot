from datetime import datetime, timedelta, timezone
from uuid import uuid4, UUID
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from ..deps import get_db, get_current_user_id
from ..models import Family, FamilyMember, Invite

router = APIRouter(prefix="/families", tags=["families"])
invite_router = APIRouter(prefix="/invites", tags=["invites"])

# ---------- helpers ----------
def _get_user_families(db: Session, user_id: int):
    rows = db.execute(
        select(Family.id, Family.name, Family.owner_user_id)
        .join(FamilyMember, FamilyMember.family_id == Family.id)
        .where(FamilyMember.user_id == user_id)
        .order_by(Family.created_at.desc())
    ).all()
    return [{"id": r.id, "name": r.name, "owner_user_id": r.owner_user_id} for r in rows]

# ---------- routes ----------

@router.get("")
def my_families(db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
    return _get_user_families(db, user_id)

@router.post("")
def create_family(payload: dict, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
    name = (payload.get("name") or "Наша семья").strip()
    if not name:
        raise HTTPException(400, "name required")
    # Создаём семью
    fam_id = db.execute(
        insert(Family).values(name=name, owner_user_id=user_id).returning(Family.id)
    ).scalar_one()
    # Владелец становится участником (upsert)
    db.execute(
        pg_insert(FamilyMember)
        .values(family_id=fam_id, user_id=user_id, role="owner")
        .on_conflict_do_nothing(index_elements=[FamilyMember.family_id, FamilyMember.user_id])
    )
    db.commit()
    return {"id": fam_id, "name": name, "owner_user_id": user_id}

@router.post("/{family_id}/invite")
def create_invite(family_id: int, payload: dict = {}, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
    # проверяем, что пользователь член семьи
    fm = db.execute(
        select(FamilyMember).where(FamilyMember.family_id == family_id, FamilyMember.user_id == user_id)
    ).scalar_one_or_none()
    if not fm:
        raise HTTPException(403, "not a member")
    ttl_minutes = int(payload.get("ttl_minutes") or 60)
    now = datetime.now(timezone.utc)
    inv_id = uuid4()
    db.execute(
        insert(Invite).values(
            id=inv_id, family_id=family_id,
            created_at=now, expires_at=now + timedelta(minutes=ttl_minutes)
        )
    )
    db.commit()
    return {"invite_id": str(inv_id), "expires_at": (now + timedelta(minutes=ttl_minutes)).isoformat()}

@invite_router.post("/{invite_id}/accept")
def accept_invite(invite_id: str, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
    # получаем инвайт
    try:
        iid = UUID(invite_id)
    except Exception:
        raise HTTPException(400, "bad invite id")
    inv = db.execute(select(Invite).where(Invite.id == iid)).scalar_one_or_none()
    if not inv:
        raise HTTPException(410, "invite not found")
    now = datetime.now(timezone.utc)
    if inv.expires_at < now:
        raise HTTPException(410, "invite expired")
    if inv.used_by_user_id is not None:
        raise HTTPException(410, "invite already used")

    # добавляем участника (upsert)
    db.execute(
        pg_insert(FamilyMember)
        .values(family_id=inv.family_id, user_id=user_id, role="member")
        .on_conflict_do_nothing(index_elements=[FamilyMember.family_id, FamilyMember.user_id])
    )
    # помечаем использованным
    db.execute(update(Invite).where(Invite.id == iid).values(used_by_user_id=user_id))
    db.commit()
    # возвращаем актуальные семьи юзера
    return {"joined_family_id": inv.family_id, "families": _get_user_families(db, user_id)}
