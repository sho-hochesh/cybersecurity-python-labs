"""Спільні фікстури та ізоляція мережі для тестів ЛР №4."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Видаляє ключ API із середовища та блокує реальні HTTP-запити Requests."""
    monkeypatch.delenv("NVD_API_KEY", raising=False)
    monkeypatch.delattr("requests.sessions.Session.request")


@pytest.fixture
def sample_payload() -> dict[str, Any]:
    """Повертає глибоку копію синтетичної відповіді NVD."""
    data = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    return copy.deepcopy(data)
