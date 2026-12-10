"""Парсинг HTML-сторінок ЛР №5: HTML → первинні записи (рядки без аналізу чисел).

Модуль тільки ЧИТАЄ та РОЗБИРАЄ сторінки. Очищення, перетворення на числа
та статистика — в analysis.py. Імпорт модуля нічого не запускає і не пише файлів.
"""

from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

# Файли читаємо саме в такому порядку: спочатку page_1, потім page_2.
# Від цього порядку залежить, яку появу дубліката ми залишимо (першу).
PAGE_FILES = ("page_1.html", "page_2.html")

# Контейнер і картки. Шукаємо картки ТІЛЬКИ всередині main#measurements,
# тому службовий текст і "зайве" число поза контейнером не стануть записами.
CONTAINER_SELECTOR = "main#measurements"
CARD_SELECTOR = "article.measurement"

# Порядок стовпців первинної таблиці (розділ 3.2 методички).
RAW_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]


class InputDataError(Exception):
    """Загальна помилка вхідних даних (файл відсутній, не UTF-8 тощо)."""


class PageStructureError(InputDataError):
    """На сторінці немає контейнера main#measurements або карток у ньому."""


def _field_text(card, selector: str) -> str:
    """Повертає текст поля всередині ОДНІЄЇ картки або "" якщо поля немає."""
    # ===== Контрольне питання №2: «Чим відрізняються select() і select_one()?»
    # select_one() повертає ПЕРШИЙ елемент, що підходить під CSS-селектор,
    # або None, якщо збігу немає. select() повертає СПИСОК усіх збігів
    # (порожній список, якщо нічого не знайдено). Тут нам потрібне одне поле
    # картки, тому select_one() + обов'язкова перевірка на None.
    element = card.select_one(selector)
    if element is None:
        return ""  # поля немає -> порожній рядок (так вимагає розділ 3.2)
    # get_text(" ", strip=True) склеює текст і прибирає пробіли по краях:
    # "  12,5 " -> "12,5". Кому НЕ замінюємо: у первинній таблиці x і y — рядки.
    return element.get_text(" ", strip=True)


def _attribute(element, name: str) -> str:
    """Безпечно читає атрибут HTML-елемента як рядок без пробілів по краях."""
    if element is None:
        return ""
    value = element.get(name)
    if value is None:
        return ""
    if isinstance(value, list):  # bs4 повертає список для "багатозначних" атрибутів
        value = " ".join(value)
    return str(value).strip()


def parse_page(html: str, source_file: str) -> list[dict[str, object]]:
    """Розбирає текст HTML і повертає список первинних записів (словників).

    Функція НЕ читає файли і НЕ рахує числа: вона отримує вже прочитаний текст
    сторінки та назву джерела (page_1.html / page_2.html).
    """
    # ===== Контрольне питання №1: «Чим отримання HTML відрізняється від розбору?»
    # Отримання — це взяти текст сторінки (з диска або HTTP-запитом), це робить
    # read_html(). Розбір (parsing) — це перетворити вже отриманий текст на
    # дерево елементів і дістати з нього потрібні поля. Це робить ця функція.
    soup = BeautifulSoup(html, "html.parser")  # вбудований аналізатор Python

    container = soup.select_one(CONTAINER_SELECTOR)
    if container is None:
        raise PageStructureError(
            f"{source_file}: не знайдено контейнер {CONTAINER_SELECTOR}"
        )

    # select() -> список УСІХ карток у контейнері (див. КП №2 вище).
    cards = container.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError(
            f"{source_file}: у контейнері немає карток {CARD_SELECTOR}"
        )

    records: list[dict[str, object]] = []
    # Усі поля збираємо В МЕЖАХ ОДНІЄЇ картки. Якби ми окремо зібрали списки
    # усіх дат, груп і чисел, то один пропущений елемент "зсунув" би пари.
    for card_index, card in enumerate(cards, start=1):
        records.append(
            {
                "source_file": source_file,
                "card_index": card_index,  # позиція картки у файлі, з 1
                "record_id": _attribute(card, "data-id"),
                "observed_at": _attribute(card.select_one("time"), "datetime"),
                "group": _field_text(card, ".group"),
                "x": _field_text(card, ".x"),
                "y": _field_text(card, ".y"),
            }
        )
    return records


def read_html(path: Path) -> str:
    """Читає один HTML-файл у кодуванні UTF-8 (це "отримання" сторінки)."""
    # ===== Контрольне питання №3: «Які перевірки потрібні для стороннього сайту?»
    # Тут ми читаємо ЛОКАЛЬНИЙ файл. Якби сторінка бралася з чужого сайту, то
    # перед запитом треба перевірити правила доступу (robots.txt, умови сайту),
    # задати timeout, а після запиту — перевірити HTTP-статус (200) і тип
    # вмісту (Content-Type: text/html) і лише потім передавати текст у parse_page.
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise InputDataError(f"файл не знайдено: {path}") from exc
    except UnicodeDecodeError as exc:
        raise InputDataError(f"файл не в кодуванні UTF-8: {path}") from exc
    except OSError as exc:
        raise InputDataError(f"не вдалося прочитати файл {path}: {exc}") from exc


def load_raw_table(input_dir: Path) -> pd.DataFrame:
    """Читає page_1.html і page_2.html та об'єднує записи в один DataFrame."""
    input_dir = Path(input_dir)
    if not input_dir.is_dir():
        raise InputDataError(f"каталог вхідних даних не знайдено: {input_dir}")

    records: list[dict[str, object]] = []
    for file_name in PAGE_FILES:  # строго page_1, потім page_2
        html = read_html(input_dir / file_name)
        records.extend(parse_page(html, file_name))

    # ===== Контрольне питання №4: «Що таке DataFrame і чому важливий тип стовпця?»
    # DataFrame — це таблиця pandas: кожен словник зі списку стає рядком, а
    # ключі словника — назвами стовпців. Зараз x і y — РЯДКИ ("12,5", "—"),
    # тому порахувати середнє з них не можна. Тип стовпця визначає, які
    # операції доступні: для чисел — mean/median, для дат — порівняння дат.
    raw = pd.DataFrame(records, columns=RAW_COLUMNS)
    return raw
