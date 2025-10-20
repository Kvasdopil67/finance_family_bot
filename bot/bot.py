import asyncio
import os
from datetime import datetime, timezone
from typing import Optional

import httpx
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message

API_BASE = os.getenv("API_BASE", "http://api:8000")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

if not BOT_TOKEN:
    raise SystemExit("TELEGRAM_BOT_TOKEN is empty")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- утилиты ---------------------------------------------------------------

async def api_auth(tg_msg: Message) -> str:
    """
    Авторизуем пользователя в API и получаем JWT.
    Отправляем его на каждый запрос (просто и надёжно для MVP).
    """
    payload = {
        "tg_user_id": tg_msg.from_user.id,
        "first_name": tg_msg.from_user.first_name,
        "last_name": tg_msg.from_user.last_name,
        "username": tg_msg.from_user.username,
        "init_data": None,  # позже добавим реальную подпись WebApp
    }
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{API_BASE}/auth/telegram", json=payload)
        r.raise_for_status()
        data = r.json()
        return data["access_token"]

async def api_get_categories(token: str) -> list[dict]:
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{API_BASE}/categories", headers=headers)
        r.raise_for_status()
        return r.json()

async def api_create_category(token: str, name: str, type_letter: str) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    body = {"name": name, "type": type_letter}
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{API_BASE}/categories", headers=headers, json=body)
        r.raise_for_status()
        return r.json()

async def api_create_tx(token: str, type_letter: str, amount: float, category_id: Optional[int], note: Optional[str]) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    body = {"type": type_letter, "amount": amount, "category_id": category_id, "note": note}
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.post(f"{API_BASE}/transactions", headers=headers, json=body)
        r.raise_for_status()
        return r.json()

async def api_my_tx(token: str, limit: int = 100, offset: int = 0) -> list[dict]:
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{API_BASE}/transactions/me", headers=headers, params={"limit": limit, "offset": offset})
        r.raise_for_status()
        return r.json()

def parse_money_command(text: str) -> tuple[Optional[str], Optional[float], Optional[str]]:
    """
    Ожидаем:
      /расход 1500 заправка
      /доход 85000 зарплата
    Возвращаем: (type_letter, amount, note)
    """
    parts = text.strip().split(maxsplit=2)
    if len(parts) < 2:
        return None, None, None
    cmd = parts[0].lower()
    amount_str = parts[1].replace(",", ".")
    note = parts[2] if len(parts) >= 3 else None

    if cmd.startswith("/расход"):
        type_letter = "E"
    elif cmd.startswith("/доход"):
        type_letter = "I"
    else:
        return None, None, None

    try:
        amount = float(amount_str)
        if amount <= 0:
            return None, None, None
    except ValueError:
        return None, None, None

    return type_letter, amount, note

async def ensure_category(token: str, type_letter: str, note: Optional[str]) -> Optional[int]:
    """
    Пытаемся найти категорию по ключевому слову из note (первое слово).
    Если не нашли — создаём новую категорию с этим именем (личную).
    Если note отсутствует — вернём None (категория необязательна).
    """
    if not note:
        return None

    # Берём первое слово заметки как название категории (простая эвристика MVP)
    cat_name = note.strip().split()[0].lower()

    cats = await api_get_categories(token)
    for c in cats:
        if c["type"] == type_letter and c["name"].lower() == cat_name:
            return c["id"]

    # не нашли — создаём
    created = await api_create_category(token, cat_name, type_letter)
    return created["id"]

# --- handlers --------------------------------------------------------------

@dp.message(Command("start"))
async def cmd_start(m: Message):
    await m.answer(
        "Привет! Я финансовый ассистент семьи.\n"
        "Команды:\n"
        "• /расход 1500 заправка\n"
        "• /доход 85000 зарплата\n"
        "• /отчёт — итоги текущего месяца"
    )

@dp.message(F.text.startswith("/расход") | F.text.startswith("/доход"))
async def cmd_money(m: Message):
    type_letter, amount, note = parse_money_command(m.text or "")
    if not type_letter or amount is None:
        await m.reply("Формат: /расход 1500 заправка  — или —  /доход 85000 зарплата")
        return
    try:
        token = await api_auth(m)
        category_id = await ensure_category(token, type_letter, note)
        tx = await api_create_tx(token, type_letter, amount, category_id, note)
        t = "Расход" if type_letter == "E" else "Доход"
        cat_info = f", категория {category_id}" if category_id else ""
        await m.reply(f"{t} записан: {amount:.2f} RUB{cat_info}\nЗаметка: {note or '—'}")
    except httpx.HTTPStatusError as e:
        await m.reply(f"Ошибка API: {e.response.status_code} {e.response.text}")
    except Exception as e:
        await m.reply(f"Ошибка: {e}")

@dp.message(Command("отчёт"))
async def cmd_report(m: Message):
    try:
        token = await api_auth(m)
        items = await api_my_tx(token, limit=500)
        # Текущий месяц (UTC)
        now = datetime.now(timezone.utc)
        month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)

        income = 0.0
        expense = 0.0
        for it in items:
            # occurred_at ISO строка — сравним по префиксу YYYY-MM
            ts = it.get("occurred_at", "")
            if ts.startswith(now.strftime("%Y-%m")):
                if it["type"] == "I":
                    income += float(it["amount"])
                else:
                    expense += float(it["amount"])
        balance = income - expense
        await m.reply(
            "Отчёт за текущий месяц:\n"
            f"Доходы: {income:.2f} RUB\n"
            f"Расходы: {expense:.2f} RUB\n"
            f"Баланс: {balance:.2f} RUB"
        )
    except httpx.HTTPStatusError as e:
        await m.reply(f"Ошибка API: {e.response.status_code} {e.response.text}")
    except Exception as e:
        await m.reply(f"Ошибка: {e}")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
