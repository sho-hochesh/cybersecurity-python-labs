import sys
from datetime import datetime, timedelta, timezone

from labs.lab02.task1 import Admin, AuditLog, User, UserAccount
from labs.lab02.task2 import main as task2_main


def run_demo() -> None:
    """Сценарій демонстрації для Завдання 1 (ООП)."""
    print("\n" + "=" * 50)
    print("=== Демонстрація Завдання 1 (ООП) ===")
    print("=" * 50)

    # 1. Створення користувача та валідація email
    print("\n[1] Створення користувача та валідація email:")
    user = User("max_malenko", "old.email@student.com")
    print(f"Створено: {user}")

    print("Спроба встановити некоректний email ('invalid-email'):")
    try:
        user.email = "invalid-email"
    except ValueError as e:
        print(f"  -> Очікувана помилка: {e}")

    user.email = "max.new@student.com"
    print(f"Email успішно змінено на: {user.email}")
    user.set_password("SecurePass123!")

    # 2. Права адміністратора
    print("\n[2] Створення адміністратора та управління дозволами:")
    admin = Admin("superadmin", "admin@company.com")
    admin.grant_permission("READ_LOGS")
    admin.grant_permission("DELETE_USERS")
    print(admin)

    # 3. Аутентифікація та сесії
    print("\n[3] Тестування UserAccount та входів:")
    audit = AuditLog()
    account = UserAccount(user, audit_log=audit)

    account.login("max_malenko", "WrongPass", "192.168.1.10")
    account.login("max_malenko", "SecurePass123!", "192.168.1.10")

    # 4. Імітація таймауту сесії
    print("\n[4] Імітація таймауту сесії (900 секунд):")
    if account.session:
        account.session.last_activity = datetime.now(timezone.utc) - timedelta(
            seconds=1000
        )
    print(f"  -> Чи авторизовано зараз? {account.is_authenticated()}")

    # 5. Вихід із системи
    account.login("max_malenko", "SecurePass123!", "10.0.0.5")
    account.logout(reason="user_request")

    # 6. Вивід журналу AuditLog
    audit.show_all()


def main() -> None:
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == "demo":
            run_demo()
            return
        elif command == "analyze":
            # Передаємо решту аргументів до task2
            sys.argv.pop(1)
            task2_main()
            return

    print("Використання:")
    print("  python -m labs.lab02.main demo")
    print(
        "  python -m labs.lab02.main analyze --dir <шлях> --baseline <шлях> --mode <generate|check>"
    )


if __name__ == "__main__":
    main()
