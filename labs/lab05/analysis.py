"""Очищення даних, групові зведення, статистика та кореляція для ЛР №5."""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

ALLOWED_GROUPS = ("group-1", "group-2", "group-3", "group-4")
MISSING_Y_MARKERS = ("", "—")
DATE_PATTERN = r"\d{4}-\d{2}-\d{2}"
MIN_PAIRS = 3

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


class AnalysisError(Exception):
    """Помилка обчислення (NaN або нескінченність)."""


@dataclass
class CleaningResult:
    """Чиста таблиця, відхилені рядки та показники якості."""

    clean: pd.DataFrame
    rejected: pd.DataFrame
    quality: dict[str, int]


def _as_text(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def to_number(text: pd.Series) -> pd.Series:
    """Перетворює текст на числа; десяткова кома замінюється крапкою."""
    normalized = _as_text(text).str.replace(",", ".", regex=False)
    return pd.to_numeric(normalized, errors="coerce").astype("float64")


def _number_problem(values: pd.Series, name: str) -> pd.Series:
    """Повертає причину, чому число неправильне, або порожній рядок."""
    problem = pd.Series("", index=values.index, dtype=object)
    problem[values.isna()] = f"{name}: не є числом"
    problem[values.notna() & ~np.isfinite(values)] = f"{name}: нескінченність"
    problem[np.isfinite(values) & (values < 0)] = f"{name}: від'ємне число"
    return problem


def clean_records(raw: pd.DataFrame) -> CleaningResult:
    """Перевіряє поля, відхиляє непридатні рядки та прибирає дублікати."""
    raw = raw.reset_index(drop=True)
    record_id = _as_text(raw["record_id"])
    observed_text = _as_text(raw["observed_at"])
    group = _as_text(raw["group"])
    x_text = _as_text(raw["x"])
    y_text = _as_text(raw["y"])

    reason = pd.Series("", index=raw.index, dtype=object)

    def add_reason(mask: pd.Series, text: str | pd.Series) -> None:
        # зберігаємо лише першу причину для рядка
        target = mask & (reason == "")
        if isinstance(text, pd.Series):
            reason[target] = text[target]
        else:
            reason[target] = text

    add_reason(record_id == "", "record_id: порожній ідентифікатор")

    observed_at = pd.to_datetime(observed_text, format="%Y-%m-%d", errors="coerce")
    bad_date = ~observed_text.str.fullmatch(DATE_PATTERN) | observed_at.isna()
    add_reason(bad_date, "observed_at: неправильна дата")

    add_reason(~group.isin(ALLOWED_GROUPS), "group: невідома група")

    x = to_number(x_text)
    add_reason(x_text == "", "x: відсутнє обов'язкове значення")
    add_reason(x_text != "", _number_problem(x, "x"))

    # пропуск визначаємо до перетворення: після coerce і "—", і "abc" стають NaN
    y_missing = y_text.isin(MISSING_Y_MARKERS)
    y = to_number(y_text)
    y[y_missing] = np.nan
    add_reason(~y_missing, _number_problem(y, "y"))

    is_bad = reason != ""
    rejected = raw.loc[is_bad].copy()
    rejected["reason"] = reason[is_bad]

    valid = raw.loc[~is_bad, ["source_file", "card_index"]].copy()
    valid["record_id"] = record_id[~is_bad]
    valid["observed_at"] = observed_at[~is_bad]
    valid["group"] = group[~is_bad]
    valid["x"] = x[~is_bad]
    valid["y"] = y[~is_bad]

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
    balance = (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    )
    if quality["raw_count"] != balance:
        raise AnalysisError("порушено баланс raw = rejected + duplicate + clean")

    return CleaningResult(
        clean=clean, rejected=rejected.reset_index(drop=True), quality=quality
    )


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Будує зведення за групами для group_summary.csv."""
    grouped = clean.groupby("group", sort=True)
    summary = grouped.agg(
        rows=("y", "size"),
        known_y=("y", "count"),
        mean_y=("y", "mean"),
        median_y=("y", "median"),
    )
    summary["missing_y"] = summary["rows"] - summary["known_y"]

    # для NaN порівняння дає False, тому невідомі y не рахуються
    above = clean["y"].ge(threshold)
    summary["above_count"] = above.groupby(clean["group"]).sum()

    summary = summary.reset_index()
    for column in ("rows", "known_y", "missing_y", "above_count"):
        summary[column] = summary[column].astype(int)
    return summary[SUMMARY_COLUMNS].sort_values("group").reset_index(drop=True)


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """Середнє та стандартне відхилення (ddof=0) усіх відомих y."""
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    if not np.all(np.isfinite(values)):
        raise AnalysisError("масив y містить NaN або нескінченність")

    mean_y = np.mean(values)
    std_y = np.std(values, ddof=0)
    if not (math.isfinite(mean_y) and math.isfinite(std_y)):
        raise AnalysisError("середнє або стандартне відхилення не є скінченним")
    return {"mean_y": float(mean_y), "std_y": float(std_y)}


def pearson(x: pd.Series, y: pd.Series) -> dict[str, object]:
    """Коефіцієнт Пірсона для повних пар (x, y)."""
    mask = x.notna() & y.notna()
    pairs = int(mask.sum())

    if pairs < MIN_PAIRS:
        return {"pairs": pairs, "r": None, "status": "insufficient_data"}

    xs = x[mask].to_numpy(dtype=float)
    ys = y[mask].to_numpy(dtype=float)
    if np.all(xs == xs[0]) or np.all(ys == ys[0]):
        return {"pairs": pairs, "r": None, "status": "constant_input"}

    r = float(stats.pearsonr(xs, ys).statistic)
    if not math.isfinite(r):
        raise AnalysisError("pearsonr повернув NaN або нескінченність")
    return {"pairs": pairs, "r": r, "status": "ok"}


def correlation_report(clean: pd.DataFrame) -> dict[str, object]:
    """Кореляція для всього набору та для кожної групи."""
    by_group = {
        str(name): pearson(part["x"], part["y"])
        for name, part in clean.groupby("group", sort=True)
    }
    return {"overall": pearson(clean["x"], clean["y"]), "by_group": by_group}


def build_summary(
    variant: int,
    threshold: float,
    quality: dict[str, int],
    numbers: dict[str, float | None],
    correlation: dict[str, object],
) -> dict[str, object]:
    """Формує словник для summary.json."""
    threshold_value = int(threshold) if float(threshold).is_integer() else threshold
    return {
        "variant": int(variant),
        "threshold": threshold_value,
        "quality": {key: int(value) for key, value in quality.items()},
        "numpy_summary": numbers,
        "correlation": correlation,
    }


def top_groups(summary: pd.DataFrame) -> list[str]:
    """Групи з найбільшою кількістю записів з y >= T."""
    if summary.empty or summary["above_count"].max() == 0:
        return []
    best = summary["above_count"].max()
    return summary.loc[summary["above_count"] == best, "group"].tolist()
