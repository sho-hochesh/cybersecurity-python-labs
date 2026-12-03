"""Інтеграційні тести CLI-інтерфейсу з використанням tmp_path та capsys."""

import json
from pathlib import Path
from typing import Any

import pytest

from labs.lab04 import main as main_mod

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"


def test_cli_local_file_success(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Локальний запуск з --input формує коректний JSON-звіт без мережі."""
    monkeypatch.setattr(main_mod, "VARIANT_NUMBER", 2)

    exit_code = main_mod.main(["--cve", "CVE-2099-10001", "--input", str(SAMPLE_PATH)])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.err == ""
    report = json.loads(captured.out)
    assert report["cve_id"] == "CVE-2099-10001"
    assert report["variant"] == 2
    assert report["decision"] == "review"


def test_cli_missing_and_invalid_json_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Неіснуючий або пошкоджений JSON-файл повертає код 1 і помилку в stderr."""
    monkeypatch.setattr(main_mod, "VARIANT_NUMBER", 2)

    missing = tmp_path / "absent.json"
    code_missing = main_mod.main(["--cve", "CVE-2099-10001", "--input", str(missing)])
    err_missing = capsys.readouterr().err
    assert code_missing == 1
    assert err_missing.strip() != ""

    broken = tmp_path / "broken.json"
    broken.write_text("{not-valid-json", encoding="utf-8")
    code_broken = main_mod.main(["--cve", "CVE-2099-10001", "--input", str(broken)])
    err_broken = capsys.readouterr().err
    assert code_broken == 1
    assert err_broken.strip() != ""


def test_cli_invalid_arguments_and_variant(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Некоректний формат CVE або номер варіанта повертає код 2."""
    monkeypatch.setattr(main_mod, "VARIANT_NUMBER", 2)
    code_bad_cve = main_mod.main(["--cve", "cve-2021-44228"])
    assert code_bad_cve == 2
    assert capsys.readouterr().err.strip() != ""

    monkeypatch.setattr(main_mod, "VARIANT_NUMBER", 99)
    code_bad_variant = main_mod.main(["--cve", "CVE-2099-10001"])
    assert code_bad_variant == 2
    assert capsys.readouterr().err.strip() != ""


def test_cli_online_mode_with_mocked_fetch(
    sample_payload: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Перевіряє роботу CLI без --input із підміною fetch_response."""
    monkeypatch.setattr(main_mod, "VARIANT_NUMBER", 2)
    monkeypatch.setattr(
        main_mod.api_client, "fetch_response", lambda _cve: sample_payload
    )

    exit_code = main_mod.main(["--cve", "CVE-2099-10001"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert json.loads(captured.out)["decision"] == "review"
