"""ЛР №5: HTML-сторінки → чисті таблиці, групові зведення та кореляція.

Запуск із кореня репозиторію:
    python -m labs.lab05.main --input-dir labs/lab05/data/variant_02 \
        --output-dir labs/lab05/results/run_01
"""

import argparse
import json
import sys
from pathlib import Path

from labs.lab05 import analysis, parsing
from shared.student import VARIANT_NUMBER

# Налаштування лише МОГО варіанта (усі 15 реалізовувати не потрібно).
VARIANT_SETTINGS = {
    2: {
        "domain": "Оренда житла: оголошення",
        "x_label": "Площа, м²",
        "y_label": "Місячна орендна плата, грн",
        "threshold": 20000,  # T: відбираємо оголошення з платою від 20000 грн
    },
}

OUTPUT_FILES = ("clean.csv", "rejected.csv", "group_summary.csv", "summary.json")


def _build_parser() -> argparse.ArgumentParser:
    """Створює парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        description="Парсинг HTML-сторінок і аналіз даних (ЛР №5)."
    )
    parser.add_argument(
        "--input-dir",
        required=True,
        type=Path,
        help="Каталог із page_1.html і page_2.html свого варіанта.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="НОВИЙ або порожній каталог для результатів.",
    )
    return parser


def _error(message: str) -> None:
    """Виводить зрозуміле повідомлення про помилку в stderr (без traceback)."""
    print(f"Помилка: {message}", file=sys.stderr)


def _check_output_dir(output_dir: Path) -> str | None:
    """Повертає текст помилки, якщо каталог результатів використати не можна."""
    if not output_dir.exists():
        return None  # створимо його пізніше, вже під час запису
    if not output_dir.is_dir():
        return f"шлях для результатів існує, але це не каталог: {output_dir}"
    if any(output_dir.iterdir()):
        # Захист попередніх результатів: у непорожній каталог НЕ пишемо.
        return (
            f"каталог результатів непорожній: {output_dir}. "
            "Вкажіть новий або порожній каталог (наприклад, results/run_02)."
        )
    return None


def run(input_dir: Path, output_dir: Path, variant: int, threshold: float) -> int:
    """Уся послідовність роботи: читання → очищення → аналіз → запис."""
    output_problem = _check_output_dir(output_dir)
    if output_problem:
        _error(output_problem)
        return 1

    # ---- 1. Читання і парсинг (Завдання 1) ----------------------------------
    try:
        raw = parsing.load_raw_table(input_dir)
    except parsing.PageStructureError as exc:
        _error(f"неправильна структура сторінки — {exc}")
        return 1
    except parsing.InputDataError as exc:
        _error(str(exc))
        return 1

    # ---- 2–4. Очищення, зведення, NumPy, кореляція (Завдання 2–4) ------------
    # Усе рахуємо В ПАМ'ЯТІ, і лише потім пишемо файли: якщо аналіз впаде,
    # на диску не залишиться "половинчастого" результату.
    try:
        cleaned = analysis.clean_records(raw)
        if cleaned.quality["clean_count"] == 0:
            _error(f"після очищення не залишилося придатних рядків ({input_dir})")
            return 1
        summary_table = analysis.group_summary(cleaned.clean, threshold)
        numbers = analysis.numpy_summary(cleaned.clean)
        correlation = analysis.correlation_report(cleaned.clean)
        summary = analysis.build_summary(
            variant, threshold, cleaned.quality, numbers, correlation
        )
        # allow_nan=False: якщо раптом десь NaN/inf — отримаємо ValueError,
        # а не "зламаний" JSON. None записується як null.
        summary_json = json.dumps(
            summary, ensure_ascii=False, indent=2, allow_nan=False
        )
    except (analysis.AnalysisError, ValueError) as exc:
        _error(f"помилка обчислення — {exc}")
        return 1

    # Готуємо тексти всіх файлів заздалегідь (CSV без індексу pandas).
    contents = {
        "clean.csv": cleaned.clean.to_csv(index=False, date_format="%Y-%m-%d"),
        "rejected.csv": cleaned.rejected.to_csv(index=False),
        "group_summary.csv": summary_table.to_csv(index=False),
        "summary.json": summary_json + "\n",
    }

    # ---- 5. Запис результатів (Завдання 5) -----------------------------------
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        for file_name in OUTPUT_FILES:
            (output_dir / file_name).write_text(
                contents[file_name], encoding="utf-8", newline=""
            )
    except OSError as exc:
        _error(
            f"не вдалося записати результати в {output_dir} ({exc}). "
            "Результат НЕПОВНИЙ."
        )
        return 1

    # Повідомлення про успіх — тільки ПІСЛЯ запису всіх чотирьох файлів.
    quality = cleaned.quality
    print(f"Готово. Результати записано в {output_dir}")
    print(
        f"Картки: {quality['raw_count']}, відхилено: {quality['rejected_count']}, "
        f"дублікатів: {quality['duplicate_count']}, чистих: "
        f"{quality['clean_count']} (з них без y: {quality['missing_y_count']})"
    )
    leaders = analysis.top_groups(summary_table)
    print(f"Найбільше записів з y >= {threshold}: {', '.join(leaders) or 'немає'}")
    overall = correlation["overall"]
    print(f"Кореляція x–y (усі дані): r = {overall['r']}, статус {overall['status']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Точка входу: читає аргументи, бере налаштування варіанта, запускає run()."""
    args = _build_parser().parse_args(argv)

    settings = VARIANT_SETTINGS.get(VARIANT_NUMBER)
    if settings is None:
        _error(
            f"немає налаштувань для варіанта {VARIANT_NUMBER} "
            "(перевірте VARIANT_NUMBER у shared/student.py)"
        )
        return 2

    return run(args.input_dir, args.output_dir, VARIANT_NUMBER, settings["threshold"])


# Обробка запускається ТІЛЬКИ при python -m labs.lab05.main, а не при import.
if __name__ == "__main__":
    raise SystemExit(main())
