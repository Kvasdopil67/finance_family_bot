from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..deps import get_db, get_current_user_id
from ..models import User, FamilyMember, Family
from ..schemas import MeOut, MeFamily

router = APIRouter(tags=["me"])

@router.get("/me", response_model=MeOut)
def get_me(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    u = db.execute(select(User).where(User.id == user_id)).scalar_one()
    rows = db.execute(
        select(FamilyMember.family_id, Family.name, FamilyMember.role)
        .join(Family, Family.id == FamilyMember.family_id)
        .where(FamilyMember.user_id == user_id)
    ).all()
    families = [MeFamily(id=fid, name=name, role=role) for fid, name, role in rows]
    return MeOut(
        id=u.id,
        tg_user_id=u.tg_user_id,
        first_name=u.first_name,
        last_name=u.last_name,
        username=u.username,
        families=families,
    )
