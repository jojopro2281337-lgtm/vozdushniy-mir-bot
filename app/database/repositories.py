from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from app.database.connection import Database
from app.services.catalog_data import CATEGORIES, Category, Product


@dataclass(frozen=True)
class CartRow:
    product_id: str
    quantity: int


@dataclass(frozen=True)
class OrderData:
    tg_user_id: int
    customer_name: str
    phone: str
    fulfillment_type: str
    address: str | None
    delivery_date: str
    delivery_time: str
    comment: str | None
    items: list[dict[str, Any]]
    subtotal: int
    delivery_fee: int
    total: int
    prepayment: int


class CartRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def add_item(self, tg_user_id: int, product_id: str, quantity: int = 1) -> None:
        connection = self.database.get_connection()
        await connection.execute(
            """
            INSERT INTO carts (tg_user_id, product_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(tg_user_id, product_id) DO UPDATE SET
                quantity = quantity + excluded.quantity,
                updated_at = CURRENT_TIMESTAMP
            """,
            (tg_user_id, product_id, quantity),
        )
        await connection.commit()

    async def set_quantity(self, tg_user_id: int, product_id: str, quantity: int) -> None:
        if quantity <= 0:
            await self.remove_item(tg_user_id, product_id)
            return

        connection = self.database.get_connection()
        await connection.execute(
            """
            UPDATE carts
            SET quantity = ?, updated_at = CURRENT_TIMESTAMP
            WHERE tg_user_id = ? AND product_id = ?
            """,
            (quantity, tg_user_id, product_id),
        )
        await connection.commit()

    async def remove_item(self, tg_user_id: int, product_id: str) -> None:
        connection = self.database.get_connection()
        await connection.execute(
            "DELETE FROM carts WHERE tg_user_id = ? AND product_id = ?",
            (tg_user_id, product_id),
        )
        await connection.commit()

    async def clear(self, tg_user_id: int) -> None:
        connection = self.database.get_connection()
        await connection.execute("DELETE FROM carts WHERE tg_user_id = ?", (tg_user_id,))
        await connection.commit()

    async def list_items(self, tg_user_id: int) -> list[CartRow]:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT product_id, quantity
            FROM carts
            WHERE tg_user_id = ?
            ORDER BY id
            """,
            (tg_user_id,),
        )
        rows = await cursor.fetchall()
        return [CartRow(product_id=row["product_id"], quantity=row["quantity"]) for row in rows]


class CatalogRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def list_categories(self) -> tuple[Category, ...]:
        return CATEGORIES

    async def list_products(
        self,
        category_id: str | None = None,
        include_inactive: bool = False,
    ) -> tuple[Product, ...]:
        connection = self.database.get_connection()
        where: list[str] = []
        params: list[Any] = []

        if category_id is not None:
            where.append("category_id = ?")
            params.append(category_id)
        if not include_inactive:
            where.append("is_active = 1")

        query = "SELECT * FROM products"
        if where:
            query += " WHERE " + " AND ".join(where)
        query += " ORDER BY sort_order, title"

        cursor = await connection.execute(query, params)
        rows = await cursor.fetchall()
        return tuple(self._row_to_product(row) for row in rows)

    async def get_product(self, product_id: str) -> Product | None:
        connection = self.database.get_connection()
        cursor = await connection.execute("SELECT * FROM products WHERE id = ?", (product_id,))
        row = await cursor.fetchone()
        return self._row_to_product(row) if row is not None else None

    async def create_product(
        self,
        product_id: str,
        category_id: str,
        title: str,
        description: str,
        price: int | None,
        price_label: str,
        photo_url: str | None = None,
        photo_file_id: str | None = None,
        is_active: bool = True,
        sort_order: int = 100,
    ) -> None:
        connection = self.database.get_connection()
        await connection.execute(
            """
            INSERT INTO products (
                id, category_id, title, description, price, price_label,
                photo_url, photo_file_id, is_active, sort_order
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_id,
                category_id,
                title,
                description,
                price,
                price_label,
                photo_url,
                photo_file_id,
                1 if is_active else 0,
                sort_order,
            ),
        )
        await connection.commit()

    async def update_product(
        self,
        product_id: str,
        *,
        category_id: str,
        title: str,
        description: str,
        price: int | None,
        price_label: str,
        photo_url: str | None,
        photo_file_id: str | None,
        is_active: bool,
        sort_order: int,
    ) -> bool:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            UPDATE products
            SET category_id = ?, title = ?, description = ?, price = ?, price_label = ?,
                photo_url = ?, photo_file_id = ?, is_active = ?, sort_order = ?
            WHERE id = ?
            """,
            (
                category_id,
                title,
                description,
                price,
                price_label,
                photo_url,
                photo_file_id,
                1 if is_active else 0,
                sort_order,
                product_id,
            ),
        )
        await connection.commit()
        return cursor.rowcount > 0

    async def toggle_active(self, product_id: str) -> Product | None:
        product = await self.get_product(product_id)
        if product is None:
            return None

        connection = self.database.get_connection()
        await connection.execute(
            "UPDATE products SET is_active = ? WHERE id = ?",
            (0 if product.is_active else 1, product_id),
        )
        await connection.commit()
        return await self.get_product(product_id)

    async def update_price(self, product_id: str, price: int | None, price_label: str) -> bool:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            "UPDATE products SET price = ?, price_label = ? WHERE id = ?",
            (price, price_label, product_id),
        )
        await connection.commit()
        return cursor.rowcount > 0

    async def update_photo(
        self,
        product_id: str,
        photo_url: str | None = None,
        photo_file_id: str | None = None,
    ) -> bool:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            "UPDATE products SET photo_url = ?, photo_file_id = ? WHERE id = ?",
            (photo_url, photo_file_id, product_id),
        )
        await connection.commit()
        return cursor.rowcount > 0

    @staticmethod
    def _row_to_product(row: Any) -> Product:
        return Product(
            id=row["id"],
            category_id=row["category_id"],
            title=row["title"],
            description=row["description"],
            price=row["price"],
            price_label=row["price_label"],
            photo_url=row["photo_url"],
            photo_file_id=row["photo_file_id"],
            is_active=bool(row["is_active"]),
            sort_order=row["sort_order"],
        )


class OrderRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def create(self, order: OrderData) -> int:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            INSERT INTO orders (
                tg_user_id, customer_name, phone, fulfillment_type, address,
                delivery_date, delivery_time, comment, items_json,
                subtotal, delivery_fee, total, prepayment
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order.tg_user_id,
                order.customer_name,
                order.phone,
                order.fulfillment_type,
                order.address,
                order.delivery_date,
                order.delivery_time,
                order.comment,
                json.dumps(order.items, ensure_ascii=False),
                order.subtotal,
                order.delivery_fee,
                order.total,
                order.prepayment,
            ),
        )
        await connection.commit()
        return int(cursor.lastrowid)

    async def list_recent(self, limit: int = 10) -> list[dict[str, Any]]:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT *
            FROM orders
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def list_by_status(self, status: str, limit: int = 10) -> list[dict[str, Any]]:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT *
            FROM orders
            WHERE status = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (status, limit),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def list_recent_filtered(self, status: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
        if status is None:
            return await self.list_recent(limit=limit)
        return await self.list_by_status(status, limit=limit)

    async def list_for_export(self) -> list[dict[str, Any]]:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT *
            FROM orders
            ORDER BY id DESC
            """
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def get_by_id(self, order_id: int) -> dict[str, Any] | None:
        connection = self.database.get_connection()
        cursor = await connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        row = await cursor.fetchone()
        return dict(row) if row is not None else None

    async def update_status(self, order_id: int, status: str) -> bool:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            "UPDATE orders SET status = ? WHERE id = ?",
            (status, order_id),
        )
        await connection.commit()
        return cursor.rowcount > 0

    async def count_by_status(self) -> dict[str, int]:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM orders
            GROUP BY status
            """
        )
        rows = await cursor.fetchall()
        return {row["status"]: int(row["count"]) for row in rows}

    async def count_total(self) -> int:
        connection = self.database.get_connection()
        cursor = await connection.execute("SELECT COUNT(*) AS count FROM orders")
        row = await cursor.fetchone()
        return int(row["count"])

    async def count_today(self) -> int:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT COUNT(*) AS count
            FROM orders
            WHERE DATE(created_at, 'localtime') = DATE('now', 'localtime')
            """
        )
        row = await cursor.fetchone()
        return int(row["count"])

    async def count_last_7_days(self) -> int:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT COUNT(*) AS count
            FROM orders
            WHERE DATETIME(created_at) >= DATETIME('now', '-7 days')
            """
        )
        row = await cursor.fetchone()
        return int(row["count"])

    async def revenue_today(self) -> int:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT COALESCE(SUM(total), 0) AS revenue
            FROM orders
            WHERE status != 'canceled'
              AND DATE(created_at, 'localtime') = DATE('now', 'localtime')
            """
        )
        row = await cursor.fetchone()
        return int(row["revenue"])

    async def revenue_total(self) -> int:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT COALESCE(SUM(total), 0) AS revenue
            FROM orders
            WHERE status != 'canceled'
            """
        )
        row = await cursor.fetchone()
        return int(row["revenue"])

    async def average_check(self) -> int:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT COALESCE(ROUND(AVG(total)), 0) AS average_total
            FROM orders
            WHERE status != 'canceled'
            """
        )
        row = await cursor.fetchone()
        return int(row["average_total"])

    async def most_popular_product(self) -> tuple[str, int] | None:
        connection = self.database.get_connection()
        cursor = await connection.execute(
            """
            SELECT items_json
            FROM orders
            WHERE status != 'canceled'
            """
        )
        rows = await cursor.fetchall()
        product_counts: dict[str, int] = {}
        for row in rows:
            try:
                items = json.loads(row["items_json"] or "[]")
            except json.JSONDecodeError:
                continue
            for item in items:
                title = str(item.get("title") or item.get("product_id") or "Товар")
                quantity = int(item.get("quantity") or 0)
                if quantity > 0:
                    product_counts[title] = product_counts.get(title, 0) + quantity

        if not product_counts:
            return None
        return max(product_counts.items(), key=lambda item: item[1])
