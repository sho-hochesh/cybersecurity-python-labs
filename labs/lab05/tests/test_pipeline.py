"""Тести ЛР №5: парсинг, очищення, дублікати, контрольний приклад, кореляція, CLI.

Тести не звертаються до мережі і не використовують дані інших варіантів:
усі HTML-сторінки складаються прямо тут, у коді тестів.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from labs.lab05 import main as main_mod
from labs.lab05.analysis import (
    build_summary,
    clean_records,
    correlation_report,
    group_summary,
    numpy_summary,
    pearson,
)
from labs.lab05.parsing import PageStructureError, parse_page


def make_card(record_id: str, group: str, x: str, y: str | None, date: str) -> str:
    """Складає HTML однієї картки; y=None означає, що елемента .y немає."""
    y_html = "" if y is None else f'<span class="y"> {y} </span>'
    return (
        f'<article class="measurement" data-id="{record_id}">'
        f"<h2>Observation <span>1</span></h2>"
        f'<time datetime="{date}">Date: {date}</time>'
        f'<span class="group"> {group} </span>'
        f'<span class="x"> {x} </span>{y_html}</article>'
    )


def make_page(cards: list[str]) -> str:
    """Складає сторінку: картки в main#measurements + "сміття" поза контейнером."""
    return (
        "<html><body><p>Службовий текст</p>"
        '<article class="measurement" data-id="OUTSIDE">'
        '<span class="x">999</span></article>'
        f'<main id="measurements">{"".join(cards)}</main>'
        "<footer>42</footer></body></html>"
    )


def make_raw(rows: list[dict[str, str]]) -> pd.DataFrame:
    """Первинна таблиця з рядків-словників (усі значення — рядки)."""
    base = {"source_file": "page_1.html", "observed_at": "2026-10-19"}
    records = [
        {**base, "card_index": index, **row} for index, row in enumerate(rows, 1)
    ]
    return pd.DataFrame(records)


# --- Розбір HTML -------------------------------------------------------------


def test_parse_keeps_card_in_container_and_skips_outside() -> None:
    """Картка в контейнері потрапляє до таблиці, елемент поза ним — ні."""
    html = make_page([make_card("V02-001", "group-1", "45,5", "18 000", "2026-10-19")])

    records = parse_page(html, "page_1.html")

    assert records == [
        {
            "source_file": "page_1.html",
            "card_index": 1,
            "record_id": "V02-001",
            "observed_at": "2026-10-19",
            "group": "group-1",
            "x": "45,5",  # кома збережена: у первинній таблиці це рядок
            "y": "18 000",
        }
    ]


def test_parse_missing_field_gives_empty_string() -> None:
    """Відсутній елемент .y дає порожній рядок, а не зсув полів."""
    html = make_page([make_card("V02-002", "group-2", "30", None, "2026-10-20")])

    assert parse_page(html, "page_2.html")[0]["y"] == ""


def test_parse_without_container_raises() -> None:
    """Без main#measurements програма повідомляє про помилку структури."""
    with pytest.raises(PageStructureError):
        parse_page("<html><body><p>нічого</p></body></html>", "page_1.html")


# --- Очищення ----------------------------------------------------------------


def test_cleaning_comma_missing_and_bad_y() -> None:
    """Кома -> число; пропуск y зберігається; текст "abc" у y відхиляється."""
    raw = make_raw(
        [
            {"record_id": "A", "group": "group-1", "x": "12,5", "y": "20000,50"},
            {"record_id": "B", "group": "group-1", "x": "40", "y": "—"},
            {"record_id": "C", "group": "group-1", "x": "41", "y": ""},
            {"record_id": "D", "group": "group-1", "x": "42", "y": "abc"},
        ]
    )

    result = clean_records(raw)

    assert result.clean["record_id"].tolist() == ["A", "B", "C"]
    assert result.clean.loc[0, "x"] == pytest.approx(12.5)
    assert result.clean.loc[0, "y"] == pytest.approx(20000.5)
    assert result.clean["y"].isna().tolist() == [False, True, True]
    assert result.rejected["record_id"].tolist() == ["D"]
    assert result.rejected.loc[0, "reason"] != ""
    assert result.quality["missing_y_count"] == 2


@pytest.mark.parametrize(
    "row",
    [
        {"record_id": " ", "group": "group-1", "x": "1", "y": "1"},
        {"record_id": "E", "group": "group-7", "x": "1", "y": "1"},
        {"record_id": "E", "group": "group-1", "x": "-1", "y": "1"},
        {"record_id": "E", "group": "group-1", "x": "", "y": "1"},
        {"record_id": "E", "group": "group-1", "x": "inf", "y": "1"},
        {"record_id": "E", "group": "group-1", "x": "1", "y": "-5"},
        {
            "record_id": "E",
            "group": "group-1",
            "x": "1",
            "y": "1",
            "observed_at": "2026-02-30",
        },
        {
            "record_id": "E",
            "group": "group-1",
            "x": "1",
            "y": "1",
            "observed_at": "2026-1-5",
        },
    ],
)
def test_cleaning_rejects_invalid_rows(row: dict[str, str]) -> None:
    """Порожній ID, чужа група, від'ємні/нескінченні числа, погана дата -> відхилено."""
    result = clean_records(make_raw([row]))

    assert result.quality["rejected_count"] == 1
    assert result.quality["clean_count"] == 0


def test_zero_is_known_value() -> None:
    """Нуль — це відоме значення, а не пропуск."""
    result = clean_records(
        make_raw([{"record_id": "Z", "group": "group-1", "x": "0", "y": "0"}])
    )

    assert result.quality["missing_y_count"] == 0
    assert result.clean.loc[0, "y"] == 0


# --- Повторення ID ------------------------------------------------------------


def test_duplicates_keep_first_valid_record() -> None:
    """Залишається перша придатна поява, повтор рахується окремо."""
    raw = make_raw(
        [
            {"record_id": "A", "group": "group-1", "x": "1", "y": "abc"},  # відхилено
            {
                "record_id": "A",
                "group": "group-2",
                "x": "2",
                "y": "200",
            },  # перша придатна
            {"record_id": "A", "group": "group-3", "x": "3", "y": "300"},  # дублікат
        ]
    )

    result = clean_records(raw)

    assert result.quality == {
        "raw_count": 3,
        "rejected_count": 1,
        "duplicate_count": 1,
        "clean_count": 1,
        "missing_y_count": 0,
    }
    assert result.clean.loc[0, "group"] == "group-2"
    assert result.clean.loc[0, "card_index"] == 2


# --- Контрольний приклад із розділу 6.2 ------------------------------------------


def test_control_example_section_6_2() -> None:
    """x=[1,2,3], y=[10, пропуск, 30], T=30 -> значення з методички."""
    raw = make_raw(
        [
            {"record_id": "R1", "group": "group-1", "x": "1", "y": "10"},
            {"record_id": "R2", "group": "group-1", "x": "2", "y": ""},
            {"record_id": "R3", "group": "group-1", "x": "3", "y": "30"},
        ]
    )
    threshold = 30  # поріг передаємо як аргумент, а не беремо з варіанта

    cleaned = clean_records(raw)
    table = group_summary(cleaned.clean, threshold)
    numbers = numpy_summary(cleaned.clean)
    correlation = correlation_report(cleaned.clean)
    summary = build_summary(1, threshold, cleaned.quality, numbers, correlation)

    row = table.iloc[0]
    assert row["group"] == "group-1"
    assert (row["rows"], row["known_y"], row["missing_y"]) == (3, 2, 1)
    assert row["mean_y"] == pytest.approx(20)
    assert row["median_y"] == pytest.approx(20)
    assert row["above_count"] == 1  # лише y = 30 (межа включно)
    assert numbers["std_y"] == pytest.approx(10)

    expected = {
        "variant": 1,
        "threshold": 30,
        "quality": {
            "raw_count": 3,
            "rejected_count": 0,
            "duplicate_count": 0,
            "clean_count": 3,
            "missing_y_count": 1,
        },
        "numpy_summary": {"mean_y": 20.0, "std_y": 10.0},
        "correlation": {
            "overall": {"pairs": 2, "r": None, "status": "insufficient_data"},
            "by_group": {
                "group-1": {"pairs": 2, "r": None, "status": "insufficient_data"}
            },
        },
    }
    assert summary == expected
    json.dumps(summary, allow_nan=False)  # не має кидати ValueError


def test_group_without_known_y() -> None:
    """Група без відомих y: середнє/медіана порожні, above_count = 0."""
    cleaned = clean_records(
        make_raw([{"record_id": "N", "group": "group-4", "x": "5", "y": "—"}])
    )

    row = group_summary(cleaned.clean, 20000).iloc[0]

    assert np.isnan(row["mean_y"]) and np.isnan(row["median_y"])
    assert row["above_count"] == 0
    assert numpy_summary(cleaned.clean) == {"mean_y": None, "std_y": None}


# --- Кореляція ------------------------------------------------------------------


def test_pearson_negative_one() -> None:
    """x = [1, 2, 3], y = [3, 2, 1] -> r ≈ -1."""
    result = pearson(pd.Series([1.0, 2.0, 3.0]), pd.Series([3.0, 2.0, 1.0]))

    assert result["status"] == "ok"
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(-1.0)


def test_pearson_constant_input() -> None:
    """Сталий x при достатній кількості пар -> constant_input, r = None."""
    result = pearson(pd.Series([5.0, 5.0, 5.0]), pd.Series([1.0, 2.0, 4.0]))

    assert result == {"pairs": 3, "r": None, "status": "constant_input"}


# --- Командний рядок --------------------------------------------------------------


def write_pages(folder: Path) -> None:
    """Створює page_1.html і page_2.html для перевірки повного запуску."""
    folder.mkdir()
    page_1 = [
        make_card("V-1", "group-1", "30", "15000", "2026-10-01"),
        make_card("V-2", "group-1", "50", "21000", "2026-10-02"),
        make_card("V-3", "group-2", "70", "—", "2026-10-03"),
    ]
    page_2 = [
        make_card("V-1", "group-1", "30", "15000", "2026-10-01"),  # дублікат
        make_card("V-4", "group-1", "65", "26000", "2026-10-04"),
        make_card("V-5", "group-2", "40", "abc", "2026-10-05"),  # відхилено
    ]
    (folder / "page_1.html").write_text(make_page(page_1), encoding="utf-8")
    (folder / "page_2.html").write_text(make_page(page_2), encoding="utf-8")


def test_cli_full_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Успішний запуск створює 4 файли; повторний запуск у той самий каталог — ні."""
    input_dir = tmp_path / "input"
    output_dir = tmp_path / "results" / "run_01"
    write_pages(input_dir)
    args = ["--input-dir", str(input_dir), "--output-dir", str(output_dir)]

    assert main_mod.main(args) == 0
    assert sorted(p.name for p in output_dir.iterdir()) == sorted(main_mod.OUTPUT_FILES)
    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["quality"] == {
        "raw_count": 6,
        "rejected_count": 1,
        "duplicate_count": 1,
        "clean_count": 4,
        "missing_y_count": 1,
    }
    assert summary["correlation"]["overall"]["status"] == "ok"
    clean_text = (output_dir / "clean.csv").read_text(encoding="utf-8")
    assert "2026-10-03,group-2,70.0,\n" in clean_text  # пропуск y -> порожня комірка
    capsys.readouterr()

    assert main_mod.main(args) == 1  # непорожній каталог не перезаписуємо
    assert "непорожній" in capsys.readouterr().err


def test_cli_missing_file_and_bad_utf8(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Відсутній файл або не UTF-8 -> код 1, зрозуміле повідомлення, файлів немає."""
    input_dir = tmp_path / "input"
    write_pages(input_dir)
    (input_dir / "page_2.html").unlink()
    output_dir = tmp_path / "out"

    code = main_mod.main(
        ["--input-dir", str(input_dir), "--output-dir", str(output_dir)]
    )
    assert code == 1
    assert "page_2.html" in capsys.readouterr().err
    assert not output_dir.exists()

    (input_dir / "page_2.html").write_bytes(b"<html>\xff\xfe</html>")
    code = main_mod.main(
        ["--input-dir", str(input_dir), "--output-dir", str(output_dir)]
    )
    assert code == 1
    assert "UTF-8" in capsys.readouterr().err
