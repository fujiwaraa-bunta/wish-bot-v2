import os
import random
import json
import asyncio
import datetime
from pathlib import Path
from typing import Dict, List, Any

from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackContext, filters

TOKEN = os.environ.get("BOT_TOKEN", "")
DATA_FILE = Path("wishes.json")

WISH_RESPONSES = [
    "Теперь твое желание не просто мысль — оно стало частью мира. Иногда мечты сбываются сразу, иногда им нужно время. Но знай: если ты искренне хочешь этого и делаешь хотя бы маленькие шаги навстречу, Вселенная обязательно поможет. Верь в себя, не бойся двигаться вперед, и однажды ты оглянешься назад и поймешь — желание сбылось именно тогда, когда было нужно. Я рядом. И мир тоже на твоей стороне.",
    "Твоё желание услышано. Всё в этом мире начинается с мысли, а значит, первый шаг уже сделан. Доверься себе, верь в своё желание — и оно обязательно найдёт способ сбыться.",
    "Верь в чудеса, ведь даже самые невероятные мечты могут стать реальностью. Ты заслуживаешь только лучшего, и всё обязательно сбудется!",
    "Пусть твое желание будет искренним, а твой путь к нему полон надежды и вдохновения. Мир слышит такие мечты, и они обязательно найдут свой путь.",
    "С каждым загадываемым желанием ты становишься ближе к тому, что твое сердце по-настоящему хочет. Пусть твои мечты сбудутся и принесут радость!",
    "Когда ты загадываешь желание, ты даешь себе возможность быть счастливым. Верь в свою мечту, и она обязательно найдет способ сбыться.",
    "Мечты — это тихие огоньки в нашем сердце. Пусть они согревают душу, а время для их воплощения придет в нужный момент.",
    "Порой достаточно верить, что все, что должно быть, будет. Пусть твои желания исполнит тишина, а в душе будет мир и уверенность.",
    "Мечта — это не только цель, но и процесс. Не спеши, будь терпелив, и помни, что каждый шаг имеет значение, даже если результат не всегда виден сразу.",
    "Желания становятся реальностью только тогда, когда мы готовы к ним. Учи себя быть терпеливым, а главное — честным с собой в своих стремлениях.",
    "Когда загадываешь желание, подумай, готов ли ты к ответственности, которую оно принесет. Порой то, что мы хотим, требует от нас больше, чем мы готовы отдать.",
    "Все, о чём ты мечтаешь, возможно. Доверяй своему внутреннему миру, и знай, что с каждым днём ты становишься ближе к тому, что ждешь.",
    "Каждое желание, которое ты загадываешь, находит свой путь к исполнению. Верь в себя и в то, что всё происходит в своё время.",
    "Каждое желание — это послание, которое ты отправляешь в космос. Вселенная обязательно отреагирует, и ты увидишь, как всё, что тебе нужно, придёт в своё время.",
]

WISH_KEYWORDS = ["хочу", "мечтаю", "чтобы"]

WISHES: Dict[str, List[Dict[str, Any]]] = {}
PENDING_CONFIRM: Dict[str, str] = {}


async def load_data():
    global WISHES
    if not DATA_FILE.exists():
        WISHES = {}
        return

    loop = asyncio.get_running_loop()

    def read():
        try:
            with DATA_FILE.open("r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    WISHES = await loop.run_in_executor(None, read)


async def save_data():
    loop = asyncio.get_running_loop()

    def write():
        with DATA_FILE.open("w", encoding="utf-8") as f:
            json.dump(WISHES, f, ensure_ascii=False, indent=2)

    await loop.run_in_executor(None, write)


def next_id(user_id: str) -> int:
    return max([w["id"] for w in WISHES.get(user_id, [])], default=0) + 1


async def start(update: Update, context: CallbackContext):
    await update.message.reply_text(
        "Здесь можно загадывать желания и отслеживать их исполнение.\n"
        "Просто напиши желание со словами «хочу» или «мечтаю»."
    )


async def mywishes(update: Update, context: CallbackContext):
    user_id = str(update.message.from_user.id)
    wishes = WISHES.get(user_id, [])

    if not wishes:
        await update.message.reply_text("Список желаний пуст.")
        return

    text = "Твои желания:\n\n"
    for w in wishes:
        status = w.get("status", "active")

        if status == "done":
            s = "✅ Исполнено"
        elif status == "cancelled":
            s = "❌ Не актуально"
        else:
            s = "🟡 В процессе"

        text += f"{w['id']}. {w['text']} — {s}\n\n"

    await update.message.reply_text(text)


async def set_status(update: Update, context: CallbackContext):
    user_id = str(update.message.from_user.id)
    args = context.args

    if len(args) < 2:
        await update.message.reply_text("Использование:\n/status НОМЕР done|cancel")
        return

    wid = int(args[0])
    new_status = args[1]

    for w in WISHES.get(user_id, []):
        if w["id"] == wid:
            if new_status == "done":
                w["status"] = "done"
                w["done_time"] = datetime.datetime.utcnow().isoformat()
            elif new_status == "cancel":
                w["status"] = "cancelled"

            await save_data()
            await update.message.reply_text("Статус обновлён ✔")
            return

    await update.message.reply_text("Желание не найдено.")


async def handle_text(update: Update, context: CallbackContext):
    text = update.message.text.lower()
    user_id = str(update.message.from_user.id)

    if user_id in PENDING_CONFIRM:
        if text == "да":
            wish_text = PENDING_CONFIRM.pop(user_id)

            wish = {
                "id": next_id(user_id),
                "text": wish_text,
                "created": datetime.datetime.utcnow().isoformat(),
                "status": "active",
                "done_time": None,
            }

            WISHES.setdefault(user_id, []).append(wish)
            await save_data()

            await update.message.reply_text(
                "Желание добавлено в список ✨",
                reply_markup=ReplyKeyboardRemove()
            )
            return

        if text == "нет":
            PENDING_CONFIRM.pop(user_id)
            await update.message.reply_text(
                "Хорошо. Оставим список для других желаний.",
                reply_markup=ReplyKeyboardRemove()
            )
            return

    if any(k in text for k in WISH_KEYWORDS):
        await update.message.reply_text(random.choice(WISH_RESPONSES))

        keyboard = ReplyKeyboardMarkup([["Да", "Нет"]], resize_keyboard=True)
        await update.message.reply_text(
            "Добавить это желание в список для отслеживания?",
            reply_markup=keyboard
        )

        PENDING_CONFIRM[user_id] = update.message.text


async def main():
    if not TOKEN:
        print("BOT_TOKEN не задан")
        return

    app = Application.builder().token(TOKEN).build()

    await load_data()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("моижелания", mywishes))
    app.add_handler(CommandHandler("status", set_status))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    await app.run_polling()


if __name__ == "__main__":
    asyncio.run(main())
