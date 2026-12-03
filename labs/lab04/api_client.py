import os
from typing import Any

import requests

NVD_API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
REQUEST_TIMEOUT = (3.05, 10)


class UnexpectedStatusError(Exception):
    """Виняток для HTTP-статусів, відмінних від 200 OK (наприклад, перенаправлень)."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"Неочікуваний HTTP-статус: {status_code}")


def build_headers() -> dict[str, str]:
    """Формує HTTP-заголовки запиту з опціональним ключем NVD_API_KEY."""
    headers: dict[str, str] = {"Accept": "application/json"}
    api_key = os.getenv("NVD_API_KEY")
    if api_key and api_key.strip():
        headers["apiKey"] = api_key.strip()
    return headers


def fetch_response(cve_id: str) -> Any:
    """Виконує GET-запит до NVD API 2.0 для заданого CVE та повертає декодований JSON."""
    response = requests.get(
        NVD_API_URL,
        params={"cveId": cve_id},
        headers=build_headers(),
        timeout=REQUEST_TIMEOUT,
        allow_redirects=False,
    )
    response.raise_for_status()
    if response.status_code != 200:
        raise UnexpectedStatusError(response.status_code)
    return response.json()
