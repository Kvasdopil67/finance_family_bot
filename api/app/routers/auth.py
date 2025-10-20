from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select, insert
from sqlalchemy.orm import Session
from ..schemas import TelegramAuthIn, AuthTokenOut
from ..auth import create_jwt, validate_telegram_initdata
from ..models import User
from ..deps import get_db

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/telegram", response_model=AuthTokenOut)
def auth_telegram(body: TelegramAuthIn, db: Session = Depends(get_db)):
    if not validate_telegram_initdata(body.init_data):
        raise HTTPException(status_code=400, detail="init_data invalid")

    # найдём или создадим пользователя
    stmt = select(User).where(User.tg_user_id == body.tg_user_id)
    user = db.execute(stmt).scalar_one_or_none()
    if not user:
        db.execute(
            insert(User).values(
                tg_user_id=body.tg_user_id,
                first_name=body.first_name,
                last_name=body.last_name,
                username=body.username,
            )
        )
        db.commit()
        user = db.execute(stmt).scalar_one()

    token = create_jwt({"sub": user.id})
    return {"access_token": token}
