"""Перевірка відповіді NVD API та формування звіту за правилом варіанта."""

import math
from typing import Any

VARIANT_RULES: dict[int, dict[str, Any]] = {
    1: {"threshold": 7.0, "field": "attackVector", "expected": "NETWORK"},
    2: {"threshold": 8.0, "field": "attackComplexity", "expected": "LOW"},
    3: {"threshold": 7.0, "field": "privilegesRequired", "expected": "NONE"},
    4: {"threshold": 8.0, "field": "userInteraction", "expected": "NONE"},
    5: {"threshold": 7.0, "field": "confidentialityImpact", "expected": "HIGH"},
    6: {"threshold": 7.0, "field": "integrityImpact", "expected": "HIGH"},
    7: {"threshold": 7.0, "field": "availabilityImpact", "expected": "HIGH"},
    8: {"threshold": 9.0, "field": "scope", "expected": "CHANGED"},
    9: {"threshold": 5.0, "field": "attackVector", "expected": "LOCAL"},
    10: {"threshold": 6.0, "field": "privilegesRequired", "expected": "LOW"},
    11: {"threshold": 6.0, "field": "userInteraction", "expected": "REQUIRED"},
    12: {"threshold": 6.0, "field": "confidentialityImpact", "expected": "LOW"},
    13: {"threshold": 6.0, "field": "integrityImpact", "expected": "LOW"},
    14: {"threshold": 6.0, "field": "availabilityImpact", "expected": "LOW"},
    15: {"threshold": 8.0, "field": "attackComplexity", "expected": "HIGH"},
}

ALLOWED_CVSS_VALUES: dict[str, set[str]] = {
    "attackVector": {"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"},
    "attackComplexity": {"LOW", "HIGH"},
    "privilegesRequired": {"NONE", "LOW", "HIGH"},
    "userInteraction": {"NONE", "REQUIRED"},
    "scope": {"UNCHANGED", "CHANGED"},
    "confidentialityImpact": {"NONE", "LOW", "HIGH"},
    "integrityImpact": {"NONE", "LOW", "HIGH"},
    "availabilityImpact": {"NONE", "LOW", "HIGH"},
}


def _require_dict(value: Any, message: str) -> dict[str, Any]:
    """Перевіряє, що значення є словником, інакше піднімає ValueError."""
    valid = isinstance(value, dict)
    if not valid:
        raise ValueError(message)
    return value


def _require_list(value: Any, message: str) -> list[Any]:
    """Перевіряє, що значення є списком, інакше піднімає ValueError."""
    valid = isinstance(value, list)
    if not valid:
        raise ValueError(message)
    return value


def _require_str(value: Any, message: str) -> str:
    """Перевіряє, що значення є рядком, інакше піднімає ValueError."""
    valid = isinstance(value, str)
    if not valid:
        raise ValueError(message)
    return value


def _empty_metric_record(
    vuln_status: str | None, description: str | None
) -> dict[str, Any]:
    """Повертає внутрішній запис без метрик CVSS v3.1."""
    return {
        "vuln_status": vuln_status,
        "description": description,
        "has_metric": False,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "cvss_data": None,
    }


def _extract_en_description(cve: dict[str, Any]) -> str | None:
    """Перевіряє список описів та повертає перший непорожній опис англійською."""
    if "descriptions" not in cve:
        return None
    descriptions = _require_list(
        cve["descriptions"], "Поле descriptions має бути списком."
    )
    description: str | None = None
    for raw_entry in descriptions:
        entry = _require_dict(raw_entry, "Елемент descriptions має бути словником.")
        lang = _require_str(
            entry.get("lang"), "Поля lang і value в descriptions мають бути рядками."
        )
        value = _require_str(
            entry.get("value"), "Поля lang і value в descriptions мають бути рядками."
        )
        if description is None and lang == "en" and value.strip():
            description = value
    return description


def extract_record(payload: Any, cve_id: str) -> dict[str, Any] | None:
    """Перевіряє структуру відповіді NVD та витягує внутрішній запис CVE.

    Формат внутрішнього запису (словник):
    - vuln_status: str | None — статус запису NVD;
    - description: str | None — перший непорожній опис англійською;
    - has_metric: bool — чи знайдено коректну оцінку CVSS v3.1;
    - cvss_version: str | None — версія CVSS ("3.1" або None);
    - score: float | None — базова оцінка baseScore;
    - score_source: str | None — джерело вибраної оцінки;
    - vector: str | None — рядок вектора CVSS;
    - cvss_data: dict[str, Any] | None — копія словника cvssData вибраної оцінки.
    """
    root = _require_dict(
        payload, "Відповідь NVD має бути словником із ключем vulnerabilities."
    )
    if "vulnerabilities" not in root:
        raise ValueError("Відповідь NVD має бути словником із ключем vulnerabilities.")

    vulns = _require_list(
        root["vulnerabilities"],
        "Поле vulnerabilities має бути списком із 0 або 1 елемента.",
    )
    if len(vulns) > 1:
        raise ValueError("Поле vulnerabilities має бути списком із 0 або 1 елемента.")

    if not vulns:
        return None

    item = _require_dict(vulns[0], "Елемент vulnerabilities має містити словник cve.")
    cve = _require_dict(
        item.get("cve"), "Елемент vulnerabilities має містити словник cve."
    )
    if cve.get("id") != cve_id:
        raise ValueError("Ідентифікатор cve.id не збігається із запитаним CVE.")

    vuln_status: str | None = None
    if "vulnStatus" in cve:
        vuln_status = _require_str(
            cve["vulnStatus"], "Поле vulnStatus має бути непорожнім рядком."
        )
        if not vuln_status.strip():
            raise ValueError("Поле vulnStatus має бути непорожнім рядком.")

    description = _extract_en_description(cve)

    if vuln_status == "Rejected" or vuln_status is None:
        return _empty_metric_record(vuln_status, description)

    if "metrics" not in cve:
        return _empty_metric_record(vuln_status, description)
    metrics = _require_dict(cve["metrics"], "Поле metrics має бути словником.")

    if "cvssMetricV31" not in metrics:
        return _empty_metric_record(vuln_status, description)
    metric_list = _require_list(
        metrics["cvssMetricV31"], "Поле cvssMetricV31 має бути списком."
    )
    if not metric_list:
        return _empty_metric_record(vuln_status, description)

    typed_metrics = [
        _require_dict(metric, "Елемент cvssMetricV31 має бути словником.")
        for metric in metric_list
    ]

    selected = next(
        (m for m in typed_metrics if m.get("type") == "Primary"),
        typed_metrics[0],
    )

    cvss_data = _require_dict(
        selected.get("cvssData"), "Поле cvssData має бути словником."
    )

    raw_score = cvss_data.get("baseScore")
    if (
        isinstance(raw_score, bool)
        or not isinstance(raw_score, (int, float))
        or not math.isfinite(raw_score)
        or not (0.0 <= float(raw_score) <= 10.0)
    ):
        raise ValueError("Поле baseScore має бути скінченним числом від 0 до 10.")

    cvss_version: str | None = None
    if "version" in cvss_data:
        cvss_version = _require_str(
            cvss_data["version"], "Поле cvssData.version має дорівнювати '3.1'."
        )
        if cvss_version != "3.1":
            raise ValueError("Поле cvssData.version має дорівнювати '3.1'.")

    vector: str | None = None
    if "vectorString" in cvss_data:
        vector = _require_str(
            cvss_data["vectorString"],
            "Поле cvssData.vectorString має бути непорожнім рядком.",
        )
        if not vector.strip():
            raise ValueError("Поле cvssData.vectorString має бути непорожнім рядком.")

    score_source: str | None = None
    if "source" in selected:
        score_source = _require_str(
            selected["source"], "Поле source має бути непорожнім рядком."
        )
        if not score_source.strip():
            raise ValueError("Поле source має бути непорожнім рядком.")

    return {
        "vuln_status": vuln_status,
        "description": description,
        "has_metric": True,
        "cvss_version": cvss_version,
        "score": float(raw_score),
        "score_source": score_source,
        "vector": vector,
        "cvss_data": dict(cvss_data),
    }


def build_report(
    record: dict[str, Any] | None, cve_id: str, variant: int
) -> dict[str, Any]:
    """Застосовує правило варіанта до внутрішнього запису та формує словник звіту."""
    if (
        isinstance(variant, bool)
        or not isinstance(variant, int)
        or variant not in VARIANT_RULES
    ):
        raise ValueError("Номер варіанта має бути цілим числом від 1 до 15.")

    rule = dict(VARIANT_RULES[variant])
    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": rule,
        "observed": None,
        "decision": "not_found",
    }

    if record is None:
        return report

    vuln_status = record["vuln_status"]
    report["description"] = record["description"]
    report["vuln_status"] = vuln_status

    if vuln_status == "Rejected":
        report["decision"] = "rejected"
        return report

    if vuln_status is None or not record["has_metric"]:
        report["decision"] = "insufficient_data"
        return report

    report["cvss_version"] = record["cvss_version"]
    report["score"] = record["score"]
    report["score_source"] = record["score_source"]
    report["vector"] = record["vector"]

    cvss_data = record["cvss_data"]
    field = rule["field"]
    if not isinstance(cvss_data, dict) or field not in cvss_data:
        report["decision"] = "insufficient_data"
        return report

    observed = cvss_data[field]
    if not isinstance(observed, str) or observed not in ALLOWED_CVSS_VALUES[field]:
        raise ValueError(f"Недопустиме значення поля {field}.")

    report["observed"] = observed
    if record["score"] >= rule["threshold"] and observed == rule["expected"]:
        report["decision"] = "review"
    else:
        report["decision"] = "other"

    return report
