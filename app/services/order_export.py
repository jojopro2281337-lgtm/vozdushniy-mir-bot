from __future__ import annotations

import csv
import io
import json
from typing import Any


CSV_FIELDS = (
    "order_id",
    "created_at",
    "status",
    "tg_user_id",
    "customer_name",
    "phone",
    "fulfillment_type",
    "address",
    "delivery_date",
    "delivery_time",
    "subtotal",
    "delivery_fee",
    "total",
    "prepayment",
    "comment",
    "items",
)


def build_orders_csv(orders: list[dict[str, Any]]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()

    for order in orders:
        writer.writerow(
            {
                "order_id": order.get("id", ""),
                "created_at": order.get("created_at", ""),
                "status": order.get("status", "new"),
                "tg_user_id": order.get("tg_user_id", ""),
                "customer_name": order.get("customer_name", ""),
                "phone": order.get("phone", ""),
                "fulfillment_type": order.get("fulfillment_type", ""),
                "address": order.get("address") or "",
                "delivery_date": order.get("delivery_date", ""),
                "delivery_time": order.get("delivery_time", ""),
                "subtotal": order.get("subtotal", 0),
                "delivery_fee": order.get("delivery_fee", 0),
                "total": order.get("total", 0),
                "prepayment": order.get("prepayment", 0),
                "comment": order.get("comment") or "",
                "items": _items_to_text(order.get("items_json")),
            }
        )

    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def _items_to_text(items_json: Any) -> str:
    try:
        items = json.loads(items_json or "[]")
    except (TypeError, json.JSONDecodeError):
        return ""

    result: list[str] = []
    for item in items:
        title = str(item.get("title") or item.get("product_id") or "Товар")
        quantity = int(item.get("quantity") or 0)
        price = item.get("price")
        total = item.get("total")
        price_label = "по запросу" if price is None else f"{price} ₽"
        total_label = "по запросу" if price is None else f"{total} ₽"
        result.append(f"{title} x {quantity} ({price_label}, итого {total_label})")
    return "; ".join(result)
