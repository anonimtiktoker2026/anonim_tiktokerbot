
import os
import sqlite3
import asyncio

from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message, CallbackQuery, Update,
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton
)

TOKEN = os.environ["BOT_TOKEN"]
ADMIN_IDS = {
    int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()
}
BASE_URL = os.environ["RENDER_EXTERNAL_URL"].rstrip("/")
SECRET = os.environ["WEBHOOK_SECRET"]
PATH = "/telegram"

bot = Bot(TOKEN)
dp = Dispatcher()

db = sqlite3.connect("users.db")
db.execute(
    "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY)"
)
db.commit()


def save_user(uid):
    db.execute("INSERT OR IGNORE INTO users VALUES (?)", (uid,))
    db.commit()


def menu(uid):
    rows = [
        [KeyboardButton(text="📌 О боте")],
        [KeyboardButton(text="🆘 Помощь"),
         KeyboardButton(text="👤 Мой ID")]
    ]
    if uid in ADMIN_IDS:
        rows.append([KeyboardButton(text="⚙️ Админ-панель")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


@dp.message(Command("start"))
async def start(message: Message):
    save_user(message.from_user.id)
    await message.answer(
        "🤖 Добро пожаловать в ANONIM TIKTOKER BOT!",
        reply_markup=menu(message.from_user.id)
    )


@dp.message(Command("help"))
@dp.message(F.text == "🆘 Помощь")
async def help_cmd(message: Message):
    await message.answer(
        "/start — запуск\n/help — помощь\n"
        "/myid — мой ID\n/admin — админ-панель"
    )


@dp.message(Command("myid"))
@dp.message(F.text == "👤 Мой ID")
async def myid(message: Message):
    await message.answer(f"Твой ID: {message.from_user.id}")


@dp.message(F.text == "📌 О боте")
async def about(message: Message):
    await message.answer("ANONIM TIKTOKER BOT — универсальный бот!")


@dp.message(Command("admin"))
@dp.message(F.text == "⚙️ Админ-панель")
async def admin(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ Нет доступа.")
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton(text="📢 Рассылка", callback_data="broadcast")]
    ])
    await message.answer("⚙️ Панель администратора", reply_markup=keyboard)


@dp.callback_query(F.data == "stats")
async def stats(call: CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Нет доступа", show_alert=True)
        return

    count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    await call.message.answer(f"👥 Пользователей: {count}")
    await call.answer()


@dp.callback_query(F.data == "broadcast")
async def broadcast_help(call: CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Нет доступа", show_alert=True)
        return

    await call.message.answer(
        "Для рассылки используй:\n/broadcast Текст сообщения"
    )
    await call.answer()


@dp.message(Command("broadcast"))
async def broadcast(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ Нет доступа.")
        return

    text = message.text.partition(" ")[2].strip()
    if not text:
        await message.answer("Напиши: /broadcast Привет!")
        return

    users = db.execute("SELECT id FROM users").fetchall()
    sent = 0

    for (uid,) in users:
        try:
            await bot.send_message(uid, text)
            sent += 1
        except Exception:
            pass

    await message.answer(f"Рассылка завершена. Отправлено: {sent}")


async def health(request):
    return web.Response(text="ANONIM TIKTOKER BOT is running")


async def telegram_webhook(request):
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
        raise web.HTTPForbidden()

    data = await request.json()
    update = Update.model_validate(data, context={"bot": bot})
    await dp.feed_update(bot, update)
    return web.Response(text="OK")


async def on_startup(app):
    await bot.set_webhook(
        BASE_URL + PATH,
        secret_token=SECRET
    )


async def on_cleanup(app):
    await bot.session.close()
    db.close()


app = web.Application()
app.router.add_get("/", health)
app.router.add_post(PATH, telegram_webhook)
app.on_startup.append(on_startup)
app.on_cleanup.append(on_cleanup)


if __name__ == "__main__":
    web.run_app(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "10000"))
    )
