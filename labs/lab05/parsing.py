"""Розбір HTML-сторінок ЛР №5 у первинні записи."""

from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

PAGE_FILES = ("page_1.html", "page_2.html")

CONTAINER_SELECTOR = "main#measurements"
CARD_SELECTOR = "article.measurement"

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
    """Помилка вхідних даних: файл відсутній, не UTF-8 тощо."""


class PageStructureError(InputDataError):
    """На сторінці немає контейнера або карток."""


def _field_text(card, selector: str) -> str:
    """Повертає текст поля картки або порожній рядок, якщо поля немає."""
    element = card.select_one(selector)
    if element is None:
        return ""
    return element.get_text(" ", strip=True)


def _attribute(element, name: str) -> str:
    """Повертає значення атрибута без пробілів по краях."""
    if element is None:
        return ""
    value = element.get(name)
    if value is None:
        return ""
    if isinstance(value, list):
        value = " ".join(value)
    return str(value).strip()


def parse_page(html: str, source_file: str) -> list[dict[str, object]]:
    """Розбирає текст HTML і повертає список первинних записів."""
    soup = BeautifulSoup(html, "html.parser")

    container = soup.select_one(CONTAINER_SELECTOR)
    if container is None:
        raise PageStructureError(
            f"{source_file}: не знайдено контейнер {CONTAINER_SELECTOR}"
        )

    cards = container.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError(
            f"{source_file}: у контейнері немає карток {CARD_SELECTOR}"
        )

    records: list[dict[str, object]] = []
    # поля беремо всередині кожної картки, щоб пропущений елемент не зсунув дані
    for card_index, card in enumerate(cards, start=1):
        records.append(
            {
                "source_file": source_file,
                "card_index": card_index,
                "record_id": _attribute(card, "data-id"),
                "observed_at": _attribute(card.select_one("time"), "datetime"),
                "group": _field_text(card, ".group"),
                "x": _field_text(card, ".x"),
                "y": _field_text(card, ".y"),
            }
        )
    return records


def read_html(path: Path) -> str:
    """Читає HTML-файл у кодуванні UTF-8."""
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
    for file_name in PAGE_FILES:
        html = read_html(input_dir / file_name)
        records.extend(parse_page(html, file_name))

    return pd.DataFrame(records, columns=RAW_COLUMNS)
