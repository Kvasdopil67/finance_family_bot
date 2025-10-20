from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field

# ==== Auth ====
class TelegramAuthIn(BaseModel):
    tg_user_id: int
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    username: Optional[str] = None
    init_data: Optional[str] = None  # на будущее для подписи

class AuthTokenOut(BaseModel):
    access_token: str
    token_type: str = "Bearer"

# ==== Users / Me ====
class MeFamily(BaseModel):
    id: int
    name: Optional[str] = None
    role: str

class MeOut(BaseModel):
    id: int
    tg_user_id: int
    first_name: Optional[str]
    last_name: Optional[str]
    username: Optional[str]
    families: List[MeFamily] = []

# ==== Families ====
class FamilyCreateIn(BaseModel):
    name: Optional[str] = None

class InviteOut(BaseModel):
    invite_id: str
    family_id: int

# ==== Categories ====
class CategoryCreateIn(BaseModel):
    name: str
    type: str = Field(pattern="^(I|E)$")

class CategoryOut(BaseModel):
    id: int
    name: str
    type: str
    scope: str

# ==== Transactions ====
class TransactionCreateIn(BaseModel):
    type: str = Field(pattern="^(I|E)$")
    amount: float = Field(gt=0)
    category_id: Optional[int] = None
    occurred_at: Optional[datetime] = None
    note: Optional[str] = None

class TransactionOut(BaseModel):
    id: int
    type: str
    amount: float
    currency: str
    category_id: Optional[int]
    occurred_at: datetime
    note: Optional[str]
