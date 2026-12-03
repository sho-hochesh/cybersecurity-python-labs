# Лабораторна робота №4: Інтеграція із зовнішніми Web API та автоматизоване тестування

Консольна утиліта для отримання записів про вразливості з **NVD CVE API 2.0**, перевірки структури відповіді, застосування правила **Варіанта №2** та формування JSON-звіту.

## Варіант та правило відбору
* **Варіант:** №2
* **Умова статусу `review`:** `baseScore >= 8.0` та `attackComplexity == "LOW"` для вибраної оцінки CVSS v3.1.

## Встановлення залежностей
```bash
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Команди запуску

**Локальний режим (офлайн, із синтетичного файлу):**
```bash
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
```

**Мережевий режим (запит до NVD API 2.0):**
```bash
python -m labs.lab04.main --cve CVE-2021-44228
```
*(За потреби ключ доступу задається через змінну середовища `NVD_API_KEY` і передається в заголовку `apiKey`.)*

## Формат звіту
У разі успішного виконання програма виводить у `stdout` JSON-об'єкт із полями:
* `cve_id` — ідентифікатор вразливості;
* `variant` — номер варіанта (`2`);
* `description` — англійський опис вразливості або `null`;
* `vuln_status` — статус запису в NVD або `null`;
* `cvss_version` — версія метрики (`"3.1"` або `null`);
* `score` — базова оцінка `baseScore` або `null`;
* `score_source` — джерело оцінки або `null`;
* `vector` — рядок вектора CVSS або `null`;
* `rule` — параметри правила (`threshold`, `field`, `expected`);
* `observed` — фактичне значення поля `attackComplexity` або `null`;
* `decision` — підсумковий стан (`not_found`, `rejected`, `insufficient_data`, `review`, `other`).

## Команди перевірки (тести та лінтер)
```bash
python -m pytest labs/lab04/tests -q
ruff check labs/lab04
ruff format --check labs/lab04
```