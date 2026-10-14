import csv
import hashlib
import json
import os
import sys
from datetime import datetime
from functools import wraps

# Додаємо шлях для імпорту зі спільної папки
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER  # type: ignore

# Параметри Варіанту 2 (згідно з таблицею методички)
HASH_ALGO = "sha3_224"
MIN_PASSWORD_LENGTH = 10

# Крок 2
PERSONAL_SALT = str(VARIANT_NUMBER).zfill(5)

# Налаштування шляхів до файлів у папці 
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(CURRENT_DIR, "data")
USERS_CSV_PATH = os.path.join(DATA_DIR, "users.csv")
LOG_JSON_PATH = os.path.join(DATA_DIR, "log.json")

# Глобальний список для збереження зчитаної бази даних Крок 4 та 5
users_db: list[tuple[str, str]] = []


# Крок 1: Власний виняток ValidationError успадкований від Exception
class ValidationError(Exception):
    """Власний виняток, що виникає, коли пароль коротший за мінімальну довжину."""


# Крок 1: Функція хешування з точними анотаціями типів
def generate_hash(password: str, salt: str = "00000") -> str:
    """Повертає шістнадцятковий хеш від конкатенації пароля та солі."""
    if password is None or salt is None or password == "" or salt == "":
        raise ValueError("Пароль або сіль не можуть бути порожніми.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationError(
            f"Пароль закороткий (мінімум {MIN_PASSWORD_LENGTH} символів)."
        )

    salted_data = f"{password}{salt}"
    return hashlib.new(HASH_ALGO, salted_data.encode("utf-8")).hexdigest()


# Крок 3: Функція створення одного користувача
def create_user(username: str, password: str) -> tuple[str, str]:
    """Викликає generate_hash із персональною сіллю та повертає кортеж."""
    if not username:
        raise ValueError("Логін не може бути порожнім.")
    hash_value = generate_hash(password, PERSONAL_SALT)
    return (username, hash_value)


# Крок 3: Функція обробки списку користувачів та запису у CSV
def create_users(users_list: tuple[tuple[str, str], ...]) -> None:
    """Обробляє список користувачів та записує успішних у файл users.csv."""
    os.makedirs(DATA_DIR, exist_ok=True)
    valid_records: list[tuple[str, str]] = []

    print("1. Реєстрація користувачів:")
    print(f"{'Логін':<15} | {'Пароль':<18} | {'Результат реєстрації'}")
    print("-" * 78)

    for username, password in users_list:
        try:
            user_tuple = create_user(username, password)
            valid_records.append(user_tuple)
            status = f"Успішно (Хеш: {user_tuple[1][:14]}...)"
        except (ValidationError, ValueError) as err:
            status = f"Помилка: {err}"

        print(f"{username:<15} | {password:<18} | {status}")

    try:
        with open(USERS_CSV_PATH, mode="w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerows(valid_records)
        print("\n[+] Базу даних успішно створено: labs/lab01/data/users.csv")
    except (OSError, FileNotFoundError, PermissionError) as err:
        print(f"[-] Помилка запису у файл CSV: {err}")


# Крок 4: Читання бази даних у список users_db та вивід таблиці
def read_database() -> list[tuple[str, str]]:
    """Зчитує вміст CSV-файлу у список users_db та виводить таблицю на екран."""
    users_db.clear()
    try:
        with open(USERS_CSV_PATH, mode="r", newline="", encoding="utf-8") as file:
            reader = csv.reader(file)
            for row in reader:
                if len(row) >= 2:
                    users_db.append((row[0], row[1]))

        print("\n2. Зчитана база даних (users_db):")
        print(f"{'Логін':<15} | {'Хеш пароля (sha3_224)'}")
        print("-" * 78)
        for login_name, pwd_hash in users_db:
            print(f"{login_name:<15} | {pwd_hash}")
    except (OSError, FileNotFoundError, PermissionError) as err:
        print(f"[-] Помилка читання CSV-файлу: {err}")

    return users_db


# Крок 6: Декоратор  для логування кожної спроби входу у log.json
def log_event(func):
    """Записує кожну спробу входу у файл labs/lab01/data/log.json."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        username = args[0] if args else kwargs.get("username", "")
        result_status = "failure"

        try:
            is_authenticated = func(*args, **kwargs)
            if is_authenticated:
                result_status = "success"
            return is_authenticated
        finally:
            os.makedirs(DATA_DIR, exist_ok=True)
            log_record = {
                "event": "login",
                "user": username,
                "result": result_status,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),  # noqa: DTZ005
                "args": list(args),
                "kwargs": kwargs,
            }

            logs_data = []
            if os.path.exists(LOG_JSON_PATH):
                try:
                    with open(LOG_JSON_PATH, mode="r", encoding="utf-8") as file:
                        logs_data = json.load(file)
                except (OSError, FileNotFoundError, PermissionError, ValueError):
                    logs_data = []

            logs_data.append(log_record)
            try:
                with open(LOG_JSON_PATH, mode="w", encoding="utf-8") as file:
                    json.dump(logs_data, file, indent=4, ensure_ascii=False)
            except (OSError, FileNotFoundError, PermissionError) as err:
                print(f"[-] Помилка запису у журнал log.json: {err}")

    return wrapper


# Крок 5: Функція автентифікації з точною сигнатурою login(username: str, password: str) -> bool
@log_event
def login(username: str, password: str) -> bool:
    """Перевіряє існування користувача в users_db та збіг хешу пароля з сіллю."""
    if not username or not password:
        raise ValueError("Логін та пароль не можуть бути порожніми.")

    computed_hash = generate_hash(password, PERSONAL_SALT)
    return any(
        db_user == username and db_hash == computed_hash
        for db_user, db_hash in users_db
    )


# Крок 7 та 8: Головна функція main() із повною обробкою винятків
def main() -> None:
    """Головна функція для організації запуску Завдання 3."""
    print(
        f"Завдання 3 (Студент: {STUDENT_NAME}, Група: {GROUP_NAME}, "
        f"Варіант: {VARIANT_NUMBER})"
    )
    print(
        f"Алгоритм: {HASH_ALGO} | Мін. довжина: {MIN_PASSWORD_LENGTH} | "
        f"Персональна сіль: '{PERSONAL_SALT}'\n"
    )

    # Очищуємо старий лог перед новою демонстрацією
    if os.path.exists(LOG_JSON_PATH):
        try:
            os.remove(LOG_JSON_PATH)
        except OSError:
            pass

    # Крок 3: Кортеж users_to_register на 10 записів (логін, пароль)
    users_to_register: tuple[tuple[str, str], ...] = (
        ("sysadmin02", "AdminSecret#2026"),
        ("analyst234", "SocAnalyst_Pass1"),
        ("developer567", "DevCode@Strong9"),
        ("intern890", "short123"),  # Закороткий (< 10) -> ValidationError
        ("external123", "VendorAccess!22"),
        ("sec_officer", "TopSecret_Key99"),
        ("net_admin", "12345"),  # Закороткий (< 10) -> ValidationError
        ("auditor_lviv", "AuditReport#2026"),
        ("support_ua", "HelpDesk_Lviv10"),
        ("guest_user", ""),  # Порожній пароль -> ValueError
    )

    try:
        # Створення бази даних користувачів
        create_users(users_to_register)

        # Читання бази даних у users_db
        read_database()

        # Тестування автентифікації та логування
        print("\n3. Тестування входу в систему (login + @log_event):")
        print("-" * 78)

        login_attempts = [
            ("sysadmin02", "AdminSecret#2026"),  # Правильний пароль -> success
            ("analyst234", "WrongPassword111"),  # Неправильний пароль -> failure
            ("developer567", "DevCode@Strong9"),  # Правильний пароль -> success
            ("intern890", "short123"),  # Закороткий пароль -> ValidationError
            ("unknown_usr", "SomeValidPass!1"),  # Неіснуючий логін -> failure
            ("", "AdminSecret#2026"),  # Порожній логін -> ValueError
        ]

        for user, pwd in login_attempts:
            try:
                auth_result = login(user, pwd)
                status_str = "УСПІШНО (ALLOW)" if auth_result else "ВІДМОВА (DENY)"
                print(f"Користувач '{user:<12}' -> {status_str}")
            except (OSError, FileNotFoundError, PermissionError, ValidationError, ValueError) as err:
                print(f"Користувач '{user:<12}' -> ВИНЯТОК ({type(err).__name__}): {err}")

        print("\n[+] Всі спроби входу залоговано у: labs/lab01/data/log.json")

    except (OSError, FileNotFoundError, PermissionError, ValidationError, ValueError) as err:
        print(f"[-] Критична помилка виконання: {err}")


if __name__ == "__main__":
    main()