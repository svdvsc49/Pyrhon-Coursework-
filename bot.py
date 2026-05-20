import asyncio
import html

from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

from aiogram.fsm.context import FSMContext

from config import BOT_TOKEN
from states import TicketSearch

from utils.city_loader import download_cities

from utils.cities import (
    get_iata,
    get_city_name_by_iata,
    refresh_cities,
    CITIES,
    is_iata_code
)

from utils.api import search_tickets

from database import (
    init_db,
    add_subscription,
    update_subscription_price,
    get_user_subscriptions,
    remove_subscription,
    get_all_subscriptions
)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

currency_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🇷🇺 RUB (Рубли)",
                callback_data="currency_rub"
            )
        ]
    ]
)

direct_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Да, только прямые",
                callback_data="direct_yes"
            ),

            InlineKeyboardButton(
                text="❌ Нет, любые",
                callback_data="direct_no"
            )
        ]
    ]
)


baggage_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🎒 С багажом",
                callback_data="baggage_yes"
            ),

            InlineKeyboardButton(
                text="👜 Без багажа",
                callback_data="baggage_no"
            )
        ]
    ]
)


def create_subscription_keyboard(data, price):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔔 Следить за ценой",
                    callback_data=(
                        f"sub_"
                        f"{data['origin']}_"
                        f"{data['destination']}_"
                        f"{data['depart_date']}_"
                        f"{data['return_date']}_"
                        f"{int(data['direct'])}_"
                        f"{int(data['baggage'])}_"
                        f"{price}"
                    )
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔍 Искать снова",
                    callback_data="search_again"
                )
            ]
        ]
    )


def get_city_display(iata):
    return html.escape(
        get_city_name_by_iata(iata)
    )


def format_date(date_string):
    try:
        date_obj = datetime.strptime(date_string, "%Y-%m-%d")
        return date_obj.strftime("%d %B %Y")

    except:
        return date_string


def find_similar_cities(city_input, limit=5):
    city_input = city_input.lower()

    matches = []

    for city in CITIES.keys():
        if city_input in city.lower():
            matches.append(city.title())

    return matches[:limit]


def build_city_not_found_text(city_input):
    suggestions = find_similar_cities(city_input)

    if suggestions:
        text = "❌ Город не найден.\n\n"
        text += "Возможно, вы имели в виду:\n\n"

        for city in suggestions:
            text += f"• {city}\n"

        text += "\nПопробуйте написать один из этих вариантов."

        return text

    return (
        "❌ Город не найден.\n\n"
        "Попробуйте написать название полностью.\n"
        "Например:\n"
        "• Москва\n"
        "• Санкт-Петербург\n"
        "• Екатеринбург"
    )


def format_ticket_text(ticket, data):
    price = ticket.get("price")

    airline = ticket.get(
        "airline_ru",
        ticket.get("airline", "Неизвестно")
    )

    departure = ticket.get("departure_at", "")
    flight_number = ticket.get("flight_number", "")

    departure_formatted = "Дата неизвестна"

    if departure:
        try:
            depart_time = datetime.strptime(
                departure,
                "%Y-%m-%dT%H:%M:%S"
            )

            departure_formatted = depart_time.strftime(
                "%d %B %Y, %H:%M"
            )

        except:
            departure_formatted = departure

    text = (
        f"<b>✈️ "
        f"{data.get('origin_name')} → "
        f"{data.get('destination_name')}</b>\n\n"

        f"💰 <b>Цена:</b> {price:,} ₽\n"
        f"🛫 <b>Авиакомпания:</b> {airline}\n"
        f"📅 <b>Вылет:</b> {departure_formatted}\n"
    )

    if flight_number:
        text += f"🔢 <b>Номер рейса:</b> {flight_number}\n"

    return text


async def process_city_input(
        message,
        state,
        field_name,
        next_state,
        next_text
):
    city_input = message.text.lower()

    city_code = get_iata(city_input)

    if not city_code and is_iata_code(city_input):
        city_code = city_input.upper()

    if not city_code:
        await message.answer(
            build_city_not_found_text(city_input)
        )

        return False

    city_name = get_city_name_by_iata(city_code)

    await state.update_data(
        **{
            field_name: city_code,
            f"{field_name}_name": city_name
        }
    )

    await state.set_state(next_state)

    await message.answer(
        f"✅ {city_name}\n\n{next_text}"
    )

    return True


async def auto_update_cities():
    while True:
        try:
            print("🔄 Обновляем список городов...")

            await download_cities()

            refresh_cities()

            print("✅ Города обновлены")

        except Exception as e:
            print("❌ Ошибка обновления городов:", e)

        await asyncio.sleep(60 * 60 * 24)


async def check_price_drops():
    while True:
        try:
            print("🔍 Проверяем цены...")

            subscriptions = await get_all_subscriptions()

            for sub in subscriptions:
                (
                    sub_id,
                    user_id,
                    origin,
                    destination,
                    depart_date,
                    return_date,
                    direct,
                    baggage,
                    old_price
                ) = sub

                tickets = search_tickets(
                    origin=origin,
                    destination=destination,
                    depart_date=depart_date,
                    return_date=return_date,
                    currency="rub",
                    direct=bool(direct),
                    baggage = bool(baggage)
                )

                if not tickets:
                    continue

                cheapest_ticket = tickets[0]

                new_price = cheapest_ticket.get("price")

                if not new_price:
                    continue

                if new_price < old_price:
                    text = (
                        f"📉 <b>Цена снизилась!</b>\n\n"
                        f"✈️ {get_city_display(origin)} → "
                        f"{get_city_display(destination)}\n\n"
                        f"📅 {depart_date} → {return_date}\n"
                        f"🛫 Только прямые: {'Да' if direct else 'Нет'}\n\n"
                        f"💰 Старая цена: {old_price:,} ₽\n"
                        f"🔥 Новая цена: {new_price:,} ₽\n\n"
                        f"🎉 Экономия: {old_price - new_price:,} ₽"
                    )

                    await bot.send_message(
                        user_id,
                        text,
                        parse_mode="HTML"
                    )

                    await update_subscription_price(
                        sub_id,
                        new_price
                    )

                    print(
                        f"📩 Отправлено уведомление user={user_id}"
                    )

        except Exception as e:
            print("❌ Ошибка проверки цен:", e)

        await asyncio.sleep(60 * 60)


@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "✈️ Привет! Я бот для описка дешёвых авиабилетов\n\n"
        "Что я умею? Команды:\n"
        "/search - Начать поиск билетов\n"
        "/subscriptions - Мои подписки\n"
        "/cities - Список городов(первые 100)\n"
        "/help - Помощь\n\n"
        "Для начала поиска введите /search"
    )


@dp.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "📖 Как пользоваться ботом:\n\n"
        "1. Введите /search для начала поиска\n"
        "2. Укажите город отправления и назначения\n"
        "3. Укажите нужные даты\n"
        "4. Выберите параметры(валюту, тип рейса)"
    )


@dp.message(Command("cities"))
async def cities_list(message: Message):
    cities = list(CITIES.keys())[:100]

    text = "<b>🌍 Города:</b>\n\n"

    for city in cities:
        text += f"• {html.escape(city.title())}\n"

    text += f"\nВсего: {len(CITIES)}"

    await message.answer(
        text,
        parse_mode="HTML"
    )


@dp.message(Command("search"))
async def search_command(message: Message, state: FSMContext):
    await message.answer(
        "✈️ Введите город отправления. Напишите название города по-русски, с большой буквы и без сокращений:"
    )

    await state.set_state(TicketSearch.origin)


@dp.message(TicketSearch.origin)
async def get_origin(message: Message, state: FSMContext):
    await process_city_input(
        message=message,
        state=state,
        field_name="origin",
        next_state=TicketSearch.destination,
        next_text="Введите город назначения. Напишите название города по-русски, с большой буквы и без сокращений:"
    )


@dp.message(TicketSearch.destination)
async def get_destination(message: Message, state: FSMContext):
    await process_city_input(
        message=message,
        state=state,
        field_name="destination",
        next_state=TicketSearch.depart_date,
        next_text=(
            "Введите дату вылета:\n"
            "Формат: ГГГГ-ММ-ДД"
        )
    )


@dp.message(TicketSearch.depart_date)
async def get_depart(message: Message, state: FSMContext):
    try:
        depart_date = datetime.strptime(
            message.text,
            "%Y-%m-%d"
        )

        if depart_date.date() < datetime.now().date():
            await message.answer(
                "⚠️ Дата не может быть в прошлом"
            )

            return

        await state.update_data(
            depart_date=message.text
        )

        await message.answer(
            "Введите дату возвращения:\n"
            "Формат: ГГГГ-ММ-ДД"
        )

        await state.set_state(
            TicketSearch.return_date
        )

    except ValueError:
        await message.answer(
            "❌ Неверный формат даты"
        )


@dp.message(TicketSearch.return_date)
async def get_return(message: Message, state: FSMContext):
    try:
        return_date = datetime.strptime(
            message.text,
            "%Y-%m-%d"
        )

        data = await state.get_data()

        depart_date = datetime.strptime(
            data["depart_date"],
            "%Y-%m-%d"
        )

        if return_date.date() <= depart_date.date():
            await message.answer(
                "⚠️ Дата возвращения должна быть позже"
            )

            return

        await state.update_data(
            return_date=message.text
        )

        await message.answer(
            "Выберите валюту:",
            reply_markup=currency_keyboard
        )

        await state.set_state(
            TicketSearch.currency
        )

    except ValueError:
        await message.answer(
            "❌ Неверный формат даты"
        )


@dp.callback_query(F.data.startswith("currency_"))
async def get_currency(
        callback: CallbackQuery,
        state: FSMContext
):
    currency = callback.data.split("_")[1]

    await state.update_data(currency=currency)

    await callback.message.edit_text(
        "Только прямые рейсы?",
        reply_markup=direct_keyboard
    )

    await state.set_state(TicketSearch.direct)

    await callback.answer()


@dp.callback_query(F.data.startswith("direct_"))
async def get_direct(
        callback: CallbackQuery,
        state: FSMContext
):
    direct = callback.data == "direct_yes"

    await state.update_data(
        direct=direct
    )

    await callback.message.edit_text(
        "Нужен багаж?",
        reply_markup=baggage_keyboard
    )

    await state.set_state(
        TicketSearch.baggage
    )

    await callback.answer()


@dp.callback_query(F.data.startswith("baggage_"))
async def get_baggage(
        callback: CallbackQuery,
        state: FSMContext
):
    baggage = callback.data == "baggage_yes"

    await state.update_data(
        baggage=baggage
    )

    await callback.message.edit_text(
        "🔍 Ищем билеты..."
    )

    data = await state.get_data()

    tickets = search_tickets(
        origin=data["origin"],
        destination=data["destination"],
        depart_date=data["depart_date"],
        return_date=data["return_date"],
        currency="rub",
        direct=data["direct"],
        baggage=baggage
    )

    if not tickets:
        await callback.message.edit_text(
            "❌ Билеты не найдены"
        )

        await state.clear()

        return

    for i, ticket in enumerate(tickets):
        text = format_ticket_text(ticket, data)

        keyboard = create_subscription_keyboard(
            data,
            ticket["price"]
        )

        if i == 0:
            await callback.message.edit_text(
                text,
                parse_mode="HTML",
                reply_markup=keyboard
            )

        else:
            await callback.message.answer(
                text,
                parse_mode="HTML",
                reply_markup=keyboard
            )

    await state.clear()

    await callback.answer()


@dp.callback_query(F.data.startswith("sub_"))
async def subscribe_price(callback: CallbackQuery):
    await callback.answer(
        "🔔 Добавляем подписку..."
    )

    parts = callback.data.split("_")

    if len(parts) < 8:
        await callback.message.answer(
            "❌ Ошибка подписки"
        )

        return

    origin = parts[1]
    destination = parts[2]
    depart_date = parts[3]
    return_date = parts[4]

    direct = bool(int(parts[5]))
    baggage = bool(int(parts[6]))
    price = int(parts[7])

    await add_subscription(
        user_id=callback.from_user.id,
        origin=origin,
        destination=destination,
        depart_date=depart_date,
        return_date=return_date,
        direct=direct,
        baggage=baggage,
        price=price
    )

    await callback.message.answer(
        f"🔔 <b>Подписка добавлена!</b>\n\n"
        f"✈️ {get_city_display(origin)} → "
        f"{get_city_display(destination)}\n"
        f"📅 {depart_date} → {return_date}\n"
        f"🛫 Прямые: {'Да' if direct else 'Нет'}\n"
        f"🎒 Багаж: {'Да' if baggage else 'Нет'}\n"
        f"💰 Цена: {price:,} ₽",
        parse_mode="HTML"
    )



@dp.message(Command("subscriptions"))
async def show_subscriptions(message: Message):
    subscriptions = await get_user_subscriptions(
        message.from_user.id
    )

    if not subscriptions:
        await message.answer(
            "📭 Подписок нет"
        )

        return

    text = "<b>📋 Подписки:</b>\n\n"

    keyboard_buttons = []

    for i, sub in enumerate(subscriptions, 1):
        (
            sub_id,
            _,
            origin,
            destination,
            depart_date,
            return_date,
            direct,
            baggage,
            price
        ) = sub

        text += (
            f"{i}. "
            f"{get_city_display(origin)} → "
            f"{get_city_display(destination)}\n"
            f"📅 {depart_date} → {return_date}\n"
            f"🛫 Прямые: {'Да' if direct else 'Нет'}\n"
            f"🎒 Багаж: {'Да' if baggage else 'Нет'}\n"

            f"💰 {price:,} ₽\n"
            f"🆔 <code>{sub_id}</code>\n\n"
        )

        keyboard_buttons.append([
            InlineKeyboardButton(
                text=f"🗑 Удалить #{sub_id}",
                callback_data=f"del_sub_{sub_id}"
            )
        ])

    # КНОПКА УДАЛЕНИЯ ВСЕХ ПОДПИСОК
    keyboard_buttons.append([
        InlineKeyboardButton(
            text="🚫 Удалить все подписки",
            callback_data="delete_all_subs"
        )
    ])

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=keyboard_buttons
    )

    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=keyboard
    )


@dp.callback_query(F.data.startswith("del_sub_"))
async def delete_subscription_callback(
        callback: CallbackQuery
):
    sub_id = int(
        callback.data.split("_")[2]
    )

    success = await remove_subscription(
        sub_id,
        callback.from_user.id
    )

    if success:
        await callback.message.edit_text(
            "✅ Подписка удалена"
        )

    else:
        await callback.message.edit_text(
            "❌ Подписка не найдена"
        )

    await callback.answer()


@dp.callback_query(F.data == "delete_all_subs")
async def delete_all_subscriptions(
        callback: CallbackQuery
):
    subscriptions = await get_user_subscriptions(
        callback.from_user.id
    )

    if not subscriptions:
        await callback.answer(
            "Подписок нет"
        )

        return

    for sub in subscriptions:
        sub_id = sub[0]

        await remove_subscription(
            sub_id,
            callback.from_user.id
        )

    await callback.message.edit_text(
        "✅ Все подписки удалены!"
    )

    await callback.answer()


@dp.callback_query(F.data == "search_again")
async def search_again(
        callback: CallbackQuery
):
    await callback.message.answer(
        "✈️ Введите /search"
    )

    await callback.answer()


async def main():
    print("🌍 Загружаем города...")

    await download_cities()

    refresh_cities()

    print(f"✅ Загружено: {len(CITIES)}")

    await init_db()

    asyncio.create_task(
        auto_update_cities()
    )

    asyncio.create_task(
        check_price_drops()
    )

    print("✅ Бот запущен")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())