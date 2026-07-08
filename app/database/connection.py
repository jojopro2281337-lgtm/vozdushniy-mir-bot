from __future__ import annotations

from pathlib import Path

import aiosqlite


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.connection: aiosqlite.Connection | None = None

    async def init(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = await aiosqlite.connect(self.path)
        self.connection.row_factory = aiosqlite.Row
        await self.connection.execute("PRAGMA foreign_keys = ON")
        await self.connection.execute("PRAGMA journal_mode = WAL")
        await self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS carts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tg_user_id INTEGER NOT NULL,
                product_id TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(tg_user_id, product_id)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tg_user_id INTEGER NOT NULL,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                fulfillment_type TEXT NOT NULL,
                address TEXT,
                delivery_date TEXT NOT NULL,
                delivery_time TEXT NOT NULL,
                comment TEXT,
                items_json TEXT NOT NULL,
                subtotal INTEGER NOT NULL,
                delivery_fee INTEGER NOT NULL,
                total INTEGER NOT NULL,
                prepayment INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'new',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                category_id TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                price INTEGER,
                price_label TEXT NOT NULL,
                photo_url TEXT,
                photo_file_id TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                sort_order INTEGER NOT NULL DEFAULT 100
            );
            """
        )
        await self._migrate_orders_status()
        await self._seed_products_if_empty()
        await self.connection.commit()

    async def _migrate_orders_status(self) -> None:
        connection = self.get_connection()
        cursor = await connection.execute("PRAGMA table_info(orders)")
        columns = await cursor.fetchall()
        column_names = {column["name"] for column in columns}
        if "status" not in column_names:
            await connection.execute(
                "ALTER TABLE orders ADD COLUMN status TEXT NOT NULL DEFAULT 'new'"
            )

    async def _seed_products_if_empty(self) -> None:
        from app.services.catalog_data import STARTER_PRODUCTS

        connection = self.get_connection()
        cursor = await connection.execute("SELECT COUNT(*) AS count FROM products")
        row = await cursor.fetchone()
        if int(row["count"]) > 0:
            return

        await connection.executemany(
            """
            INSERT INTO products (
                id, category_id, title, description, price, price_label,
                photo_url, photo_file_id, is_active, sort_order
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    product.id,
                    product.category_id,
                    product.title,
                    product.description,
                    product.price,
                    product.price_label,
                    product.photo_url,
                    product.photo_file_id,
                    1 if product.is_active else 0,
                    product.sort_order,
                )
                for product in STARTER_PRODUCTS
            ],
        )

    def get_connection(self) -> aiosqlite.Connection:
        if self.connection is None:
            raise RuntimeError("Database is not initialized")
        return self.connection

    async def close(self) -> None:
        if self.connection is not None:
            await self.connection.close()
            self.connection = None
