import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery 
from aiogram.fsm.context import FSMContext

from config import BOT_TOKEN
from db import init_db, get_or_create_user, cursor, conn
from states import TransactionState
from keyboards import main_kb
from datetime import datetime 
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
bot = Bot(BOT_TOKEN)
dp = Dispatcher()

@dp.message(F.text =="/start")
async def start(message: Message):
    user_id = get_or_create_user(message.from_user.id)

    cursor.execute("SELECT COUNT(*) FROM categories WHERE user_id=?", (user_id, ))
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO categories (user_id, name, type) VALUES (?, ?, ?)",
            [
                (user_id, "Зарплата", "income"),
                (user_id, "Еда", "expense"),
                (user_id, "Транспорт", "expense"),
            ]
        )
        conn.commit()

    await message.answer("💰 Финансовый бот", reply_markup=main_kb())

@dp.message(F.text.in_(["➕ Доход", "➖ Расход"]))
async def start_transaction(message: Message, state: FSMContext):
    t_type = "income" if "Доход" in message.text else "expense"
    await state.update_data(type=t_type)

    user_id = get_or_create_user(message.from_user.id)
    cursor.execute(
        "SELECT id, name FROM categories WHERE user_id=? AND type=?",
        (user_id, t_type)
    )
    cats = cursor.fetchall()

    if not cats:
        await message.answer("❌ Нет категорий. Создай их через /start")
        return
    buttons = []
    for cat_id, cat_name in cats:
        buttons.append([InlineKeyboardButton(
            text=cat_name,              
            callback_data=f"cat_{cat_id}"  
        )])
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

    await state.set_state(TransactionState.category)
    await message.answer("Выбери категорию: ", reply_markup=keyboard())

@dp.callback_query(F.data.startswitch("cat_"), TransactionState.category)
async def choose_category(callback: CallbackQuery, state: FSMContext):
    category_id = int(callback.data.split("_")[1])
    await state .update_data(category_id=category_id)
    await state.set_state(TransactionState.amount)
    await callback.message.edit_text(f"✅ Категория выбрана")
    await callback.message.answer("Введите сумму:")
    await callback.answer()

@dp.message(TransactionState.amount)
async def enter_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.replace(",", "."))
        if amount <= 0:
            await message.answer("❌ Сумма должна быть больше 0")
            return
    except ValueError:
        await message.answer("❌ Введи число (например: 100 или 50.5)")
        return
    await state.update_data(amount=amount)
    await state.set_state(TransactionState.comment)
    await message.answer("Комментарий (или отправь "-" чтобы пропустить):")

@dp.message(TransactionState.comment)
async def save_transaction(message: Message, state: FSMContext):
    data =  await state.get_data()
    user_id = get_or_create_user(message.from_user.id)

    cursor.execute("""
        INSERT INTO transactions 
        (user_id, category_id, amount, type, data, comment)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        user_id,
        data["category_id"],
        data["amount"],
        data["type"],
        datetime.now().isoformat(),
        None if message.text == "-" else message.text
    ))
    conn.commit()

    await state.clear()
    await message.answer("✅ Сохранено", reply_markup=main_kb())

@dp.message(F.text == "📊 Статистика")
async def stats(message: Message):
    user_id = get_or_create_user(message.from_user.id)
    month = datetime.now().strftime("%Y-%m")
    
    cursor.execute("""...""", (user_id, month))
    expenses = cursor.fetchall()

    cursor.execute("""...""", (user_id, month))
    incomes = cursor.fetchall()

    text = "📊 Статистика за месяц:\n\n"
    
    if incomes:
        text += "💰 Доходы:\n"
        total_income = 0
        for name, amount in incomes:
            text += f"  • {name}: {amount:.2f}€\n"
            total_income += amount
        text += f"  Итого: {total_income:.2f}€\n\n"

    if expenses:
        text += "💸 Расходы:\n"
        total_expense = 0
        for name, amount in expenses:
            text =+ f"  • {name}: {amount:.2f}€\n"
            total_expense += amount
        text += f"  Итого: {total_expense:.2f}€\n\n"

    if incomes and expenses:
        balance = total_income - total_expense
        emoji = "✅" if balance >= 0 else "❌"
        text += f"{emoji} Баланс: {balance:.2f}€"

    await message.answer(text)

async def main():
    init_db()
    await dp.start_polling(bot)
if __name__ == "__main__":
    print("Бот запущен!")
    asyncio.run(main())


