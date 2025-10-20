import time
import jwt
from typing import Optional, Dict, Any
from .config import settings

ALGO = "HS256"

def create_jwt(payload: Dict[str, Any], ttl_seconds: int = 3600) -> str:
    now = int(time.time())
    body = {
        "iat": now,
        "exp": now + ttl_seconds,
        **payload,
    }
    return jwt.encode(body, settings.JWT_SECRET, algorithm=ALGO)

def decode_jwt(token: str) -> Dict[str, Any]:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[ALGO])

def validate_telegram_initdata(init_data: Optional[str]) -> bool:
    """
    TODO: Реализовать проверку подписи initData по гайду Telegram.
    Пока возвращаем True, чтобы не блокировать MVP.
    """
    return True
