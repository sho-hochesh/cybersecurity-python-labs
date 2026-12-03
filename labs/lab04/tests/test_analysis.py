"""Модульні тести перевірки структури даних та правила Варіанта №2."""

import copy
from typing import Any

import pytest

from labs.lab04.analysis import build_report, extract_record


@pytest.mark.parametrize(
    ("score", "complexity", "expected_decision"),
    [
        (7.9, "LOW", "other"),
        (8.0, "LOW", "review"),
        (8.1, "LOW", "review"),
        (9.8, "HIGH", "other"),
    ],
)
def test_variant2_threshold_and_complexity(
    sample_payload: dict[str, Any],
    score: float,
    complexity: str,
    expected_decision: str,
) -> None:
    """Перевіряє межу порога 8.0 та умову attackComplexity == 'LOW'."""
    original = copy.deepcopy(sample_payload)
    cvss = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0][
        "cvssData"
    ]
    cvss["baseScore"] = score
    cvss["attackComplexity"] = complexity

    record = extract_record(sample_payload, "CVE-2099-10001")
    report = build_report(record, "CVE-2099-10001", variant=2)

    assert report["decision"] == expected_decision
    assert report["score"] == score
    assert report["observed"] == complexity
    assert report["rule"] == {
        "threshold": 8.0,
        "field": "attackComplexity",
        "expected": "LOW",
    }
    assert (
        original["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0][
            "cvssData"
        ]["baseScore"]
        == 9.8
    )


def test_not_found_record() -> None:
    """Порожній список vulnerabilities формує стан not_found."""
    payload = {"vulnerabilities": []}
    record = extract_record(payload, "CVE-2099-99999")
    report = build_report(record, "CVE-2099-99999", variant=2)

    assert record is None
    assert report["decision"] == "not_found"
    assert report["score"] is None
    assert report["observed"] is None
    assert report["vuln_status"] is None


def test_rejected_ignores_metrics(sample_payload: dict[str, Any]) -> None:
    """Статус Rejected формує стан rejected навіть за високої оцінки."""
    sample_payload["vulnerabilities"][0]["cve"]["vulnStatus"] = "Rejected"
    record = extract_record(sample_payload, "CVE-2099-10001")
    report = build_report(record, "CVE-2099-10001", variant=2)

    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["score"] is None
    assert report["observed"] is None


def test_insufficient_data_without_metrics(sample_payload: dict[str, Any]) -> None:
    """Відсутність оцінок CVSS v3.1 формує стан insufficient_data."""
    sample_payload["vulnerabilities"][0]["cve"]["metrics"] = {}
    record = extract_record(sample_payload, "CVE-2099-10001")
    report = build_report(record, "CVE-2099-10001", variant=2)

    assert report["decision"] == "insufficient_data"
    assert report["score"] is None
    assert report["observed"] is None


def test_insufficient_data_missing_variant_field(
    sample_payload: dict[str, Any],
) -> None:
    """Відсутність поля attackComplexity у cvssData дає insufficient_data."""
    cvss = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0][
        "cvssData"
    ]
    del cvss["attackComplexity"]

    record = extract_record(sample_payload, "CVE-2099-10001")
    report = build_report(record, "CVE-2099-10001", variant=2)

    assert report["decision"] == "insufficient_data"
    assert report["observed"] is None


@pytest.mark.parametrize("bad_value", [None, "MEDIUM", 123])
def test_invalid_field_value_raises(
    sample_payload: dict[str, Any], bad_value: Any
) -> None:
    """Некоректний тип або значення поля варіанта викликає ValueError."""
    cvss = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0][
        "cvssData"
    ]
    cvss["attackComplexity"] = bad_value

    record = extract_record(sample_payload, "CVE-2099-10001")
    with pytest.raises(ValueError):
        build_report(record, "CVE-2099-10001", variant=2)


@pytest.mark.parametrize("bad_score", [True, "9.8", 10.5, -1.0, float("nan")])
def test_invalid_score_raises(sample_payload: dict[str, Any], bad_score: Any) -> None:
    """Нечисловий, булевий або позамежний baseScore викликає ValueError."""
    cvss = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0][
        "cvssData"
    ]
    cvss["baseScore"] = bad_score

    with pytest.raises(ValueError):
        extract_record(sample_payload, "CVE-2099-10001")


def test_primary_metric_priority_and_fallback(sample_payload: dict[str, Any]) -> None:
    """Оцінка Primary має пріоритет над Secondary; без Primary береться перша."""
    primary = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]
    secondary = copy.deepcopy(primary)
    secondary["type"] = "Secondary"
    secondary["source"] = "secondary@example.com"
    secondary["cvssData"]["baseScore"] = 5.0
    secondary["cvssData"]["attackComplexity"] = "HIGH"

    sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"] = [
        secondary,
        primary,
    ]
    record = extract_record(sample_payload, "CVE-2099-10001")
    assert record is not None
    assert record["score"] == 9.8
    assert record["score_source"] == "nvd@nist.gov"

    sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"] = [
        secondary
    ]
    fallback_record = extract_record(sample_payload, "CVE-2099-10001")
    assert fallback_record is not None
    assert fallback_record["score"] == 5.0
    assert fallback_record["score_source"] == "secondary@example.com"
