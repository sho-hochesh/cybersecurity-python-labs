"""Консольна утиліта для отримання та аналізу запису CVE з NVD API."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")


def load_response(path: str | Path) -> Any:
    """Зчитує та декодує локальний JSON-файл у кодуванні UTF-8."""
    content = Path(path).read_text(encoding="utf-8")
    return json.loads(content)


def _build_parser() -> argparse.ArgumentParser:
    """Створює парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        description="Аналіз запису про вразливість CVE з NVD API 2.0."
    )
    parser.add_argument(
        "--cve",
        required=True,
        help="Ідентифікатор вразливості у форматі CVE-YYYY-NNNN.",
    )
    parser.add_argument(
        "--input",
        default=None,
        help="Шлях до локального JSON-файлу відповіді NVD.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Виконує отримання, перевірку та аналіз даних CVE; повертає код завершення."""
    if (
        isinstance(VARIANT_NUMBER, bool)
        or not isinstance(VARIANT_NUMBER, int)
        or not (1 <= VARIANT_NUMBER <= 15)
    ):
        print(
            "Помилка конфігурації: VARIANT_NUMBER має бути цілим числом від 1 до 15.",
            file=sys.stderr,
        )
        return 2

    parser = _build_parser()
    args = parser.parse_args(argv)

    if not CVE_PATTERN.fullmatch(args.cve):
        print(
            "Неправильний формат --cve. Очікується шаблон CVE-YYYY-NNNN.",
            file=sys.stderr,
        )
        return 2

    if args.input is not None:
        try:
            payload = load_response(args.input)
        except UnicodeDecodeError:
            print("Помилка кодування файлу: очікується UTF-8.", file=sys.stderr)
            return 1
        except OSError:
            print("Помилка читання локального файлу відповіді.", file=sys.stderr)
            return 1
        except json.JSONDecodeError:
            print("Помилка декодування JSON у локальному файлі.", file=sys.stderr)
            return 1
    else:
        try:
            payload = api_client.fetch_response(args.cve)
        except requests.exceptions.Timeout:
            print("Перевищено час очікування відповіді від NVD API.", file=sys.stderr)
            return 1
        except requests.exceptions.ConnectionError:
            print(
                "Не вдалося встановити мережеве з'єднання з NVD API.", file=sys.stderr
            )
            return 1
        except requests.exceptions.HTTPError as exc:
            status = (
                exc.response.status_code if exc.response is not None else "невідомий"
            )
            print(
                f"Помилка HTTP під час запиту до NVD API (статус: {status}).",
                file=sys.stderr,
            )
            return 1
        except api_client.UnexpectedStatusError as exc:
            print(
                f"Неочікуваний статус відповіді NVD API: {exc.status_code}.",
                file=sys.stderr,
            )
            return 1
        except json.JSONDecodeError:
            print("Помилка декодування JSON у відповіді NVD API.", file=sys.stderr)
            return 1
        except requests.exceptions.RequestException:
            print("Мережева помилка під час звернення до NVD API.", file=sys.stderr)
            return 1

    try:
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, VARIANT_NUMBER)
    except ValueError as exc:
        print(f"Помилка структури або значень даних: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
