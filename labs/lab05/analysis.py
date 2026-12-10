"""Очищення, групові зведення, NumPy-статистика та кореляція для ЛР №5.

Модуль отримує первинну таблицю (усі поля — рядки) з parsing.py і:
1) відхиляє непридатні рядки та прибирає дублікати (розділ 3.3);
2) будує зведення за групами (pandas groupby + agg);
3) рахує середнє та стандартне відхилення всіх відомих y (NumPy);
4) рахує коефіцієнт кореляції Пірсона між x і y (SciPy).
"""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

ALLOWED_GROUPS = ("group-1", "group-2", "group-3", "group-4")

# Дозволені позначення ПРОПУСКУ для y: порожній рядок і довге тире.
# Текст на кшталт "abc" — це вже ПОМИЛКА, а не пропуск.
MISSING_Y_MARKERS = ("", "—")

DATE_PATTERN = r"\d{4}-\d{2}-\d{2}"  # рівно YYYY-MM-DD (перевірка тексту, не HTML)

CLEAN_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]
SUMMARY_COLUMNS = [
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
]

MIN_PAIRS = 3  # навчальне правило: менше 3 повних пар -> кореляцію не рахуємо


class AnalysisError(Exception):
    """Помилка обчислення: NaN/нескінченність там, де має бути число."""


@dataclass
class CleaningResult:
    """Результат очищення: чиста таблиця, відхилені рядки та показники якості."""

    clean: pd.DataFrame
    rejected: pd.DataFrame
    quality: dict[str, int]


# ---------------------------------------------------------------------------
# 1. Очищення
# ---------------------------------------------------------------------------


def _as_text(series: pd.Series) -> pd.Series:
    """Робить зі стовпця рядки без пробілів по краях (None -> "")."""
    return series.fillna("").astype(str).str.strip()


def to_number(text: pd.Series) -> pd.Series:
    """Перетворює текст на числа: "12,5" -> 12.5, нечислове -> NaN."""
    # Десяткову кому міняємо на крапку, бо Python/pandas розуміють лише крапку.
    normalized = _as_text(text).str.replace(",", ".", regex=False)
    # errors="coerce": текст, який не вдалося перетворити ("abc"), стає NaN.
    # Увага: і "—", і "abc" дадуть NaN, тому дозволений пропуск ми визначаємо
    # ЗА ПЕРВИННИМ ТЕКСТОМ ще ДО перетворення (див. clean_records).
    return pd.to_numeric(normalized, errors="coerce").astype("float64")


def _number_problem(text: pd.Series, values: pd.Series, name: str) -> pd.Series:
    """Повертає для кожного рядка причину, чому число неправильне, або ""."""
    problem = pd.Series("", index=text.index, dtype=object)
    problem[values.isna()] = f"{name}: не є числом"
    problem[values.notna() & ~np.isfinite(values)] = f"{name}: нескінченність"
    problem[np.isfinite(values) & (values < 0)] = f"{name}: від'ємне число"
    return problem


def clean_records(raw: pd.DataFrame) -> CleaningResult:
    """Застосовує правила розділу 3.3 у потрібному порядку."""
    raw = raw.reset_index(drop=True)
    record_id = _as_text(raw["record_id"])
    observed_text = _as_text(raw["observed_at"])
    group = _as_text(raw["group"])
    x_text = _as_text(raw["x"])
    y_text = _as_text(raw["y"])

    # reason — причина відхилення. "" означає, що рядок поки придатний.
    reason = pd.Series("", index=raw.index, dtype=object)

    def add_reason(mask: pd.Series, text: str | pd.Series) -> None:
        """Записує причину лише тим рядкам, які ще не мають причини (перша)."""
        target = mask & (reason == "")
        if isinstance(text, pd.Series):
            reason[target] = text[target]
        else:
            reason[target] = text

    # --- Крок 1. Обов'язкові поля -------------------------------------------
    add_reason(record_id == "", "record_id: порожній ідентифікатор")

    # Дата: рівно формат YYYY-MM-DD І реальна календарна дата (2026-02-30 — ні).
    observed_at = pd.to_datetime(observed_text, format="%Y-%m-%d", errors="coerce")
    bad_date = ~observed_text.str.fullmatch(DATE_PATTERN) | observed_at.isna()
    add_reason(bad_date, "observed_at: неправильна дата")

    add_reason(~group.isin(ALLOWED_GROUPS), "group: невідома група")

    # --- Крок 2. Числа x та y ------------------------------------------------
    x = to_number(x_text)
    add_reason(x_text == "", "x: відсутнє обов'язкове значення")
    add_reason(x_text != "", _number_problem(x_text, x, "x"))

    # ===== Контрольне питання №5: «Чим пропуск відрізняється від нуля?»
    # Пропуск ("" або "—") означає, що ціна НЕВІДОМА, а 0 — це ВІДОМЕ значення.
    # Рядок із пропуском y ми ЗБЕРІГАЄМО, але y лишаємо NaN і НЕ заміняємо 0:
    # якби замінили, нулі потрапили б у суму, і середнє штучно ЗМЕНШИЛОСЬ би.
    # Приклад з методички: y = [10, пропуск, 30] -> середнє 20, а з нулем — 13.3.
    y_missing = y_text.isin(MISSING_Y_MARKERS)
    y = to_number(y_text)
    y[y_missing] = np.nan  # дозволений пропуск -> NaN (isna() == True)
    add_reason(~y_missing, _number_problem(y_text, y, "y"))

    # --- Крок 3. Відхиляємо непридатні рядки --------------------------------
    is_bad = reason != ""
    rejected = raw.loc[is_bad].copy()
    rejected["reason"] = reason[is_bad]  # колонка reason ніколи не порожня

    valid = raw.loc[~is_bad, ["source_file", "card_index"]].copy()
    valid["record_id"] = record_id[~is_bad]
    valid["observed_at"] = observed_at[~is_bad]  # тепер це тип дати
    valid["group"] = group[~is_bad]
    valid["x"] = x[~is_bad]  # тепер числовий стовпець float64
    valid["y"] = y[~is_bad]

    # --- Крок 4. Дублікати за record_id --------------------------------------
    # Рядки вже стоять у порядку: картки page_1.html, потім page_2.html.
    # keep="first" залишає ПЕРШУ появу. source_file/card_index у ключ НЕ входять,
    # бо це різні появи того самого спостереження.
    duplicated = valid.duplicated(subset="record_id", keep="first")
    clean = valid.loc[~duplicated, CLEAN_COLUMNS].reset_index(drop=True)
    clean["card_index"] = clean["card_index"].astype(int)

    quality = {
        "raw_count": len(raw),
        "rejected_count": int(is_bad.sum()),
        "duplicate_count": int(duplicated.sum()),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    # Обов'язкова перевірка балансу: кожна картка або відхилена, або дублікат,
    # або в чистій таблиці. Пропуски y — НЕ окрема втрата, вони вже в clean.
    balance = (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    )
    if quality["raw_count"] != balance:
        raise AnalysisError("порушено баланс raw = rejected + duplicate + clean")

    return CleaningResult(
        clean=clean, rejected=rejected.reset_index(drop=True), quality=quality
    )


# ---------------------------------------------------------------------------
# 2. Групові зведення (pandas)
# ---------------------------------------------------------------------------


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Будує зведення по кожній групі (group_summary.csv)."""
    # ===== Контрольне питання №6: «Чим групування відрізняється від агрегування?»
    # groupby("group") — це ГРУПУВАННЯ: рядки розкладаються на "купки" за
    # значенням group. agg(...) — це АГРЕГУВАННЯ: для кожної купки рахується
    # один підсумок (кількість, середнє, медіана). Разом вони дають таблицю
    # "одна група — один рядок", щоб порівнювати групи між собою.
    grouped = clean.groupby("group", sort=True)

    # ===== Контрольне питання №7: «Чим середнє відрізняється від медіани?»
    # mean — сума / кількість; один дуже дорогий об'єкт (викид) сильно тягне
    # середнє вгору. median — значення "посередині" відсортованого ряду, на
    # викиди майже не реагує. Тому рахуємо обидва показники.
    summary = grouped.agg(
        rows=("y", "size"),  # size() — УСІ рядки групи, разом із пропусками y
        known_y=("y", "count"),  # count() — лише ВІДОМІ (не NaN) значення y
        mean_y=("y", "mean"),  # NaN пропускаються автоматично
        median_y=("y", "median"),
    )
    # Різниця size - count = скільки значень y бракує в групі.
    summary["missing_y"] = summary["rows"] - summary["known_y"]

    # y >= T: умова "від порога ВКЛЮЧНО". Для NaN порівняння дає False,
    # тобто невідомі y автоматично не потрапляють у відбір.
    above = clean["y"].ge(threshold)
    summary["above_count"] = above.groupby(clean["group"]).sum()

    summary = summary.reset_index()
    for column in ("rows", "known_y", "missing_y", "above_count"):
        summary[column] = summary[column].astype(int)
    # Якщо в групі немає відомих y, mean/median лишаються NaN -> у CSV порожньо.
    return summary[SUMMARY_COLUMNS].sort_values("group").reset_index(drop=True)


# ---------------------------------------------------------------------------
# 3. NumPy: середнє та стандартне відхилення всього набору
# ---------------------------------------------------------------------------


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """Рахує середнє та стандартне відхилення (ddof=0) усіх відомих y."""
    values = clean["y"].dropna().to_numpy(dtype=float)  # лише відомі y
    if values.size == 0:
        # Усі y пропущені: це не помилка запуску, просто характеристики = null.
        return {"mean_y": None, "std_y": None}
    if not np.all(np.isfinite(values)):
        raise AnalysisError("масив y містить NaN або нескінченність")

    mean_y = np.mean(values)
    # ===== Контрольне питання №8: «Що вимірює стандартне відхилення?»
    # Воно показує, наскільки значення в середньому розкидані навколо середнього.
    # Виражається в ТИХ САМИХ одиницях, що й y (у нас — гривні орендної плати).
    # ddof=0: ділимо суму квадратів відхилень на N (описуємо саме наш набір).
    std_y = np.std(values, ddof=0)

    if not (math.isfinite(mean_y) and math.isfinite(std_y)):
        raise AnalysisError("середнє або стандартне відхилення не є скінченним")
    # float(...) — перетворюємо numpy.float64 на звичайне число Python для JSON.
    return {"mean_y": float(mean_y), "std_y": float(std_y)}


# ---------------------------------------------------------------------------
# 4. Кореляція Пірсона (SciPy)
# ---------------------------------------------------------------------------


def pearson(x: pd.Series, y: pd.Series) -> dict[str, object]:
    """Рахує r Пірсона для повних пар (x, y) і повертає pairs, r, status."""
    # Повні пари відбираємо ОДНІЄЮ маскою: обидва числа з ТОГО САМОГО рядка.
    mask = x.notna() & y.notna()
    pairs = int(mask.sum())

    # 1) Спочатку перевіряємо кількість пар.
    if pairs < MIN_PAIRS:
        return {"pairs": pairs, "r": None, "status": "insufficient_data"}

    xs = x[mask].to_numpy(dtype=float)
    ys = y[mask].to_numpy(dtype=float)

    # 2) Потім — чи не сталий якийсь стовпець (для сталого r не визначений).
    if np.all(xs == xs[0]) or np.all(ys == ys[0]):
        return {"pairs": pairs, "r": None, "status": "constant_input"}

    # ===== Контрольне питання №9: «Що показує коефіцієнт кореляції Пірсона?»
    # r від -1 до 1 описує ЛІНІЙНИЙ зв'язок x і y. r ≈ 1 — чим більше x, тим
    # більше y (майже пряма лінія вгору); r ≈ -1 — чим більше x, тим менше y;
    # r ≈ 0 — лінійного зв'язку немає. Кореляція НЕ доводить причину.
    result = stats.pearsonr(xs, ys)
    r = float(result.statistic)  # pvalue свідомо НЕ використовуємо
    if not math.isfinite(r):
        raise AnalysisError("pearsonr повернув NaN або нескінченність")
    return {"pairs": pairs, "r": r, "status": "ok"}


def correlation_report(clean: pd.DataFrame) -> dict[str, object]:
    """Кореляція для всього чистого набору та окремо для кожної групи."""
    by_group = {
        str(name): pearson(part["x"], part["y"])
        for name, part in clean.groupby("group", sort=True)
    }
    return {"overall": pearson(clean["x"], clean["y"]), "by_group": by_group}


# ---------------------------------------------------------------------------
# 5. Збирання результатів
# ---------------------------------------------------------------------------


def build_summary(
    variant: int,
    threshold: float,
    quality: dict[str, int],
    numbers: dict[str, float | None],
    correlation: dict[str, object],
) -> dict[str, object]:
    """Формує словник для summary.json (структура з розділу 6.2)."""
    threshold_value = int(threshold) if float(threshold).is_integer() else threshold
    return {
        "variant": int(variant),
        "threshold": threshold_value,
        "quality": {key: int(value) for key, value in quality.items()},
        "numpy_summary": numbers,
        "correlation": correlation,
    }


def top_groups(summary: pd.DataFrame) -> list[str]:
    """Групи з найбільшою кількістю записів, що досягли порога (y >= T)."""
    if summary.empty or summary["above_count"].max() == 0:
        return []
    best = summary["above_count"].max()
    return summary.loc[summary["above_count"] == best, "group"].tolist()
