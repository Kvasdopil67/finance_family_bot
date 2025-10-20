from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text, select, insert
from .db import engine, SessionLocal
from .routers import auth as auth_router
from .routers import me as me_router
from .routers import families as families_router
from .routers import categories as categories_router
from .routers import transactions as transactions_router
from .routers import reports as reports_router
from .routers import tx_recent as tx_recent_router
from .routers import categories_recent as categories_recent_router
from .routers import goals as goals_router
from .models import Category, CategoryScope, TxType

app = FastAPI(title="Family Finance API", version="0.1.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # для MVP
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return JSONResponse({"status": "ok"})

@app.get("/db-health")
def db_health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"db": "ok"}
    except Exception as e:
        return JSONResponse({"db": "error", "detail": str(e)}, status_code=500)

# === Startup seeding: глобальные категории (однократно) ===
@app.on_event("startup")
def seed_global_categories():
    expense_defaults = [
        "еда", "транспорт", "авто", "дом", "коммуналка", "связь",
        "одежда", "здоровье", "досуг", "подписки", "налоги", "прочее"
    ]
    income_defaults = [
        "зарплата", "премия", "подарок", "прочее"
    ]

    db = SessionLocal()
    try:
        # какие уже есть глобальные категории (по типам отдельно)
        existing = db.execute(
            select(Category.name, Category.type)
            .where(Category.scope == CategoryScope.global_)
        ).all()
        existing_set = {(name.lower(), t.value if hasattr(t, "value") else t) for name, t in existing}

        to_insert = []
        for name in expense_defaults:
            key = (name.lower(), TxType.expense.value)
            if key not in existing_set:
                to_insert.append(
                    {"scope": CategoryScope.global_, "owner_id": None, "type": TxType.expense, "name": name}
                )
        for name in income_defaults:
            key = (name.lower(), TxType.income.value)
            if key not in existing_set:
                to_insert.append(
                    {"scope": CategoryScope.global_, "owner_id": None, "type": TxType.income, "name": name}
                )

        if to_insert:
            db.execute(insert(Category), to_insert)
            db.commit()
    finally:
        db.close()

# Routers
app.include_router(auth_router.router)
app.include_router(me_router.router)
app.include_router(families_router.router)
app.include_router(families_router.invite_router)
app.include_router(categories_router.router)
app.include_router(transactions_router.router)
app.include_router(reports_router.router)
app.include_router(tx_recent_router.router)
app.include_router(categories_recent_router.router)
app.include_router(goals_router.router)
