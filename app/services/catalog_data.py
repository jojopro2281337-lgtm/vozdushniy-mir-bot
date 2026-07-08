from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    id: str
    title: str
    description: str


@dataclass(frozen=True)
class Product:
    id: str
    category_id: str
    title: str
    price: int | None
    description: str
    price_label: str
    photo_url: str | None = None
    photo_file_id: str | None = None
    is_active: bool = True
    sort_order: int = 100

    @property
    def photo(self) -> str | None:
        return self.photo_file_id or self.photo_url


CATEGORIES: tuple[Category, ...] = (
    Category("latex", "Обычные латексные шары", "Классические латексные шары с гелием."),
    Category("foil_digits", "Фольгированные цифры", "Цифры для дней рождения, юбилеев и фотозон."),
    Category("foil_45", "Фольгированные шары 45 см", "Фольгированные шары с рисунками и надписями."),
    Category("foil_figures", "Фольгированные фигуры", "Фигуры разных размеров. Стоимость уточняется по модели."),
    Category("sets", "Готовые наборы / сеты", "Готовые решения для праздников и сюрпризов."),
)


STARTER_PRODUCTS: tuple[Product, ...] = (
    Product("latex_client", "latex", "Латексный шар: ваш шар", 110, "Надуем ваш латексный шар гелием.", "110 ₽", sort_order=10),
    Product("latex_own", "latex", "Латексный шар: наш шар", 130, "Классический латексный шар из нашего ассортимента.", "130 ₽", sort_order=20),
    Product("foil_digit_client", "foil_digits", "Фольгированная цифра: ваш шар", 600, "Надуем вашу фольгированную цифру.", "600 ₽", sort_order=10),
    Product("foil_digit_own", "foil_digits", "Фольгированная цифра: наш шар", 780, "Фольгированная цифра из нашего ассортимента.", "780 ₽", sort_order=20),
    Product("foil_45_client", "foil_45", "Фольгированный шар 45 см: ваш шар", 250, "Надуем ваш фольгированный шар 45 см.", "250 ₽", sort_order=10),
    Product("foil_45_own", "foil_45", "Фольгированный шар 45 см: наш шар", 350, "Фольгированный шар 45 см из нашего ассортимента.", "350 ₽", sort_order=20),
    Product("foil_figure_request", "foil_figures", "Фольгированные фигуры", None, "Цена зависит от размера. Менеджер уточнит стоимость по выбранной модели.", "Цена зависит от размера", sort_order=10),
    Product("set_mini_fountain", "sets", "Мини-фонтан", 650, "5 латексных шаров + грузик.", "650 ₽", sort_order=10),
    Product("set_birthday", "sets", "День рождения", 2080, "Цифра + 10 латексных шаров.", "2080 ₽", sort_order=20),
    Product("set_tender", "sets", "Нежный набор", 1610, "7 латексных шаров + 2 фольгированных сердца.", "1610 ₽", sort_order=30),
    Product("set_big_party", "sets", "Большой праздник", 4430, "20 латексных шаров + цифра + 3 фольгированных шара.", "4430 ₽", sort_order=40),
    Product("set_surprise", "sets", "Сюрприз", 3000, "Готовый набор под событие, состав уточняется менеджером.", "3000 ₽", sort_order=50),
)
