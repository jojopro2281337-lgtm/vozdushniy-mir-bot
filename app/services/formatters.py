from __future__ import annotations

from aiogram import html

from app.services.cart import Cart
from app.services.order import calculate_delivery_fee, calculate_prepayment, calculate_total


def format_cart(cart: Cart) -> str:
    if cart.is_empty:
        return (
            "🛒 <b>Корзина пока пустая</b>\n\n"
            "Загляните в каталог и добавьте понравившиеся шары 🎈"
        )

    lines = ["🛒 <b>Ваша корзина</b>", ""]
    for index, item in enumerate(cart.items, start=1):
        price = "по запросу" if item.product.price is None else f"{item.product.price} ₽"
        total = "по запросу" if item.product.price is None else f"{item.total} ₽"
        lines.append(
            f"{index}. {html.quote(item.product.title)}\n"
            f"   {item.quantity} шт. x {price} = {total}"
        )

    lines.append("")
    lines.append(f"<b>Сумма:</b> {cart.subtotal} ₽")
    if cart.has_request_price_items:
        lines.append("<i>Позиции с ценой по запросу менеджер посчитает отдельно.</i>")
    return "\n".join(lines)


def format_order_summary(
    order_id: int | None,
    cart: Cart,
    form_data: dict,
    for_admin: bool = False,
) -> str:
    fulfillment_type = form_data["fulfillment_type"]
    fulfillment_label = "Доставка" if fulfillment_type == "delivery" else "Самовывоз"
    delivery_fee = calculate_delivery_fee(fulfillment_type)
    prepayment = calculate_prepayment(fulfillment_type)
    total = calculate_total(cart, fulfillment_type)

    title = "📦 Новый заказ" if for_admin else "🎉 Спасибо за заказ!"
    if order_id is not None:
        title += f" №{order_id}" if for_admin else f"\nНомер заказа: №{order_id}"

    lines = [
        f"<b>{title}</b>",
        "",
        format_cart(cart),
        "",
        "<b>Данные клиента</b>" if for_admin else "Мы получили заявку и скоро свяжемся для подтверждения.",
        "" if not for_admin else None,
        f"Имя: {html.quote(form_data['customer_name'])}",
        f"Телефон: {html.quote(form_data['phone'])}",
        f"Получение: {fulfillment_label}",
    ]

    if fulfillment_type == "delivery":
        lines.append(f"Адрес: {html.quote(form_data.get('address', ''))}")

    lines.extend(
        [
            f"Дата: {html.quote(form_data['delivery_date'])}",
            f"Время: {html.quote(form_data['delivery_time'])}",
            f"Комментарий: {html.quote(form_data.get('comment') or '-')}",
            "",
            f"Товары: {cart.subtotal} ₽",
            f"Доставка: {delivery_fee} ₽",
            f"<b>Итого: {total} ₽</b>",
            f"<b>Предоплата: {prepayment} ₽</b>",
        ]
    )

    if cart.has_request_price_items:
        lines.append("<i>Есть позиции по запросу: итоговая сумма может быть уточнена менеджером.</i>")

    return "\n".join(line for line in lines if line is not None)
