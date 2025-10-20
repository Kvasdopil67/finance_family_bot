from datetime import datetime
from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, Date, DateTime, Enum, ForeignKey,
    Integer, Numeric, String, Text, UniqueConstraint, CHAR
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum
import uuid

from .db import Base

class CategoryScope(enum.Enum):
    global_ = "global"
    user = "user"
    family = "family"

class TxType(enum.Enum):
    income = "I"
    expense = "E"

class User(Base):
    __tablename__ = "users"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    tg_user_id = Column(BigInteger, unique=True, nullable=False)
    first_name = Column(Text)
    last_name = Column(Text)
    username = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

class Family(Base):
    __tablename__ = "families"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(Text)
    owner_user_id = Column(BigInteger, ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

class FamilyMember(Base):
    __tablename__ = "family_members"
    family_id = Column(BigInteger, ForeignKey("families.id"), primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), primary_key=True)
    role = Column(String(16), nullable=False, default="member")
    __table_args__ = (
        CheckConstraint("role in ('owner','member')", name="ck_family_members_role"),
    )

class Invite(Base):
    __tablename__ = "invites"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id = Column(BigInteger, ForeignKey("families.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_by_user_id = Column(BigInteger, ForeignKey("users.id"))
    used_at = Column(DateTime(timezone=True))

class Category(Base):
    __tablename__ = "categories"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    scope = Column(Enum(CategoryScope, name="category_scope"), nullable=False, default=CategoryScope.global_)
    owner_id = Column(BigInteger)  # user_id или family_id в зависимости от scope
    type = Column(Enum(TxType, name="tx_type"), nullable=False)
    name = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    __table_args__ = (
        UniqueConstraint("scope", "owner_id", "type", "name", name="uq_category_scope_owner_type_name"),
    )

class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    family_id = Column(BigInteger, ForeignKey("families.id"))
    type = Column(Enum(TxType, name="tx_type"), nullable=False)
    category_id = Column(BigInteger, ForeignKey("categories.id"))
    amount = Column(Numeric(14, 2), nullable=False)
    currency = Column(CHAR(3), nullable=False, default="RUB")
    occurred_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    note = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    deleted_at = Column(DateTime(timezone=True))
    idempotency_key = Column(UUID(as_uuid=True))
    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_transactions_amount_nonneg"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_transactions_idem"),
    )

class Goal(Base):
    __tablename__ = "goals"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"))
    family_id = Column(BigInteger, ForeignKey("families.id"))
    name = Column(Text, nullable=False)
    target_amount = Column(Numeric(14, 2), nullable=False)
    include_family = Column(Boolean, default=False, nullable=False)
    deadline = Column(Date)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    __table_args__ = (
        CheckConstraint("target_amount > 0", name="ck_goals_target_positive"),
    )
