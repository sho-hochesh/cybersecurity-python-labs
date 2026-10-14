# cybersecurity-python-labs
# Лабораторна робота №2. Варіант 2: Детектор цілісності файлів та каталогів (FIM)

## 1. Опис проєкту
- **Завдання 1 (ООП):** Реалізація класів `User`, `Admin`, `Session`, `AuditLog` та `UserAccount` з інкапсуляцією, наслідуванням, валідацією email через `@property` та безпечним хешуванням паролів (`labs/lab02/task1.py`).
- **Завдання 2 (CLI):** Консольна утиліта для контролю цілісності файлів (FIM) за допомогою `argparse`, `pathlib`, `dataclasses` та обчислення SHA-256 хеш-сум (`labs/lab02/task2.py`).

## 2. Установлення залежностей
```bash
pip install -r requirements.txt

labs/lab02/data/data_v02/
├── baseline.json          # Еталонний файл із SHA-256 хешами
└── monitored/             # Моніторювана директорія
    ├── README.txt
    ├── config/
    │   ├── app.conf
    │   └── firewall.conf
    ├── new/
    │   └── agent.conf
    └── scripts/
        └── backup.sh


Демонстрація Завдання 1 (ООП):
python -m labs.lab02.main demo

Генерація еталону цілісності (Завдання 2 / generate):
python -m labs.lab02.main analyze --dir labs/lab02/data/data_v02/monitored --baseline labs/lab02/data/data_v02/baseline.json --mode generate --log-file labs/lab02/data/data_v02/fim_audit.log

Перевірка цілісності файлів (Завдання 2 / check):
python -m labs.lab02.main analyze --dir labs/lab02/data/data_v02/monitored --baseline labs/lab02/data/data_v02/baseline.json --mode check --log-file labs/lab02/data/data_v02/fim_audit.log


5. Опис параметрів CLI
--dir: Шлях до директорії для моніторингу (обов'язковий).

--baseline: Шлях до JSON-файлу еталону (обов'язковий).

--mode: Режим роботи (generate або check) (обов'язковий).

--log-file: Шлях до файлу аудит-логу (за замовчуванням: data/fim_audit.log).

6. Поведінка при помилках
Вказано неіснуючу директорію: Виводиться [ERROR] Invalid directory: ... і програма завершує роботу.

Відсутній baseline.json під час перевірки: Виводиться [ERROR] Baseline file not found: ....

Виявлення аномалій (зміна, створення, видалення файлів): Зміни фіксуються рівнем WARNING у fim_audit.log та виводяться в консоль.