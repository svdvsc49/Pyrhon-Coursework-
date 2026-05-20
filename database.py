import aiosqlite

DB_NAME = "tickets.db"


async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute("""
        CREATE TABLE IF NOT EXISTS subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            origin TEXT NOT NULL,
            destination TEXT NOT NULL,
            depart_date TEXT NOT NULL,
            return_date TEXT,
            direct INTEGER DEFAULT 0,
            baggage INTEGER DEFAULT 0,
            price INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        await db.commit()

        print("✅ База данных и таблица subscriptions готовы")


async def add_subscription(
        user_id,
        origin,
        destination,
        depart_date,
        return_date,
        direct,
        baggage,
        price
):
    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute("""
        INSERT INTO subscriptions (
            user_id,
            origin,
            destination,
            depart_date,
            return_date,
            direct,
            baggage,
            price
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            origin,
            destination,
            depart_date,
            return_date,
            int(direct),
            int(baggage),
            price
        ))

        await db.commit()

        print(
            f"✅ Подписка добавлена: "
            f"user={user_id}, "
            f"{origin}->{destination}, "
            f"price={price}"
        )


async def get_user_subscriptions(user_id):
    async with aiosqlite.connect(DB_NAME) as db:

        cursor = await db.execute("""
        SELECT
            id,
            user_id,
            origin,
            destination,
            depart_date,
            return_date,
            direct,
            baggage,
            price
        FROM subscriptions
        WHERE user_id = ?
        ORDER BY id DESC
        """, (user_id,))

        return await cursor.fetchall()


async def get_all_subscriptions():
    async with aiosqlite.connect(DB_NAME) as db:

        cursor = await db.execute("""
        SELECT
            id,
            user_id,
            origin,
            destination,
            depart_date,
            return_date,
            direct,
            baggage,
            price
        FROM subscriptions
        """)

        return await cursor.fetchall()


async def update_subscription_price(
        subscription_id,
        new_price
):
    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute("""
        UPDATE subscriptions
        SET price = ?
        WHERE id = ?
        """, (
            new_price,
            subscription_id
        ))

        await db.commit()

        print(
            f"💰 Обновлена цена подписки "
            f"{subscription_id}: {new_price}"
        )


async def remove_subscription(
        subscription_id,
        user_id
):
    async with aiosqlite.connect(DB_NAME) as db:

        cursor = await db.execute("""
        DELETE FROM subscriptions
        WHERE id = ? AND user_id = ?
        """, (
            subscription_id,
            user_id
        ))

        await db.commit()

        deleted = cursor.rowcount > 0

        if deleted:
            print(
                f"🗑 Подписка {subscription_id} удалена"
            )

        return deleted


async def remove_all_user_subscriptions(user_id):
    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute("""
        DELETE FROM subscriptions
        WHERE user_id = ?
        """, (user_id,))

        await db.commit()

        print(
            f"🗑 Все подписки пользователя "
            f"{user_id} удалены"
        )