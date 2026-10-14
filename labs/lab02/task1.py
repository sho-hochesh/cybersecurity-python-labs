import hashlib
import hmac
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

# Константи для безпеки та сесій
PBKDF2_ITERATIONS = 100_000
SESSION_TIMEOUT_SEC = 900


class User:
    """Клас для моделювання базового користувача."""

    def __init__(
        self, username: str, email: str, role: str = "user", active: bool = True
    ):
        self.username = username
        # Використовуємо setter для валідації email під час ініціалізації
        self.email = email
        self.role = role
        self.active = active
        self.__password_hash: bytes = b""
        self.__password_salt: bytes = b""

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        # Регулярний вираз: починається з латинської літери, 3-64 символи (літери, цифри, крапка), @, домен з крапкою
        pattern = r"^[a-zA-Z][a-zA-Z0-9.]{2,63}@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        if not re.match(pattern, value):
            raise ValueError(f"Некоректний формат email: {value}")
        self._email = value

    def set_password(self, password: str) -> None:
        """Хешує пароль з унікальною сіллю та зберігає їх у приватні атрибути."""
        self.__password_salt = os.urandom(16)
        self.__password_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), self.__password_salt, PBKDF2_ITERATIONS
        )

    def check_password(self, password: str) -> bool:
        """Перевіряє введений пароль з використанням збереженої солі."""
        if not self.__password_hash or not self.__password_salt:
            return False

        computed_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), self.__password_salt, PBKDF2_ITERATIONS
        )
        return hmac.compare_digest(self.__password_hash, computed_hash)

    def deactivate(self) -> None:
        """Деактивує обліковий запис користувача."""
        self.active = False

    def __str__(self) -> str:
        status = "Active" if self.active else "Inactive"
        return f"User(username='{self.username}', email='{self.email}', role='{self.role}', status='{status}')"


class Admin(User):
    """Клас адміністратора, що успадковує User та додає управління дозволами."""

    def __init__(
        self,
        username: str,
        email: str,
        role: str = "admin",
        active: bool = True,
        permissions: set[str] | None = None,
    ):
        super().__init__(username, email, role, active)
        # Уникаємо використання змінюваних колекцій як типових аргументів
        self.permissions: set[str] = permissions if permissions is not None else set()

    def grant_permission(self, permission: str) -> None:
        self.permissions.add(permission)

    def revoke_permission(self, permission: str) -> None:
        self.permissions.discard(permission)

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def __str__(self) -> str:
        base_str = super().__str__()
        return f"{base_str} | Permissions: {self.permissions if self.permissions else 'None'}"


class Session:
    """Моделює безпечну сесію користувача з контролем таймауту."""

    def __init__(self, ip: str):
        self.ip = ip
        self.login_time = datetime.now(timezone.utc)
        self.last_activity = self.login_time

    def touch(self) -> None:
        """Оновлює час останньої активності."""
        self.last_activity = datetime.now(timezone.utc)

    def is_active(self, timeout_sec: int) -> bool:
        """Перевіряє, чи сесія досі активна згідно з таймаутом."""
        if timeout_sec <= 0:
            return False

        elapsed_time = datetime.now(timezone.utc) - self.last_activity
        return elapsed_time <= timedelta(seconds=timeout_sec)


@dataclass
class AuditRecord:
    """Структура даних для одного запису журналу аудиту."""

    timestamp: datetime
    username: str
    action: str


class AuditLog:
    """Журнал для збереження подій безпеки."""

    def __init__(self):
        self.records: list[AuditRecord] = []

    def add_log(self, username: str, action: str) -> None:
        """Додає новий запис аудиту з поточним часом UTC."""
        record = AuditRecord(
            timestamp=datetime.now(timezone.utc), username=username, action=action
        )
        self.records.append(record)

    def show_all(self) -> None:
        """Виводить усі записи журналу на екран."""
        print("\n--- Audit Log ---")
        for record in self.records:
            time_str = record.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
            print(f"[{time_str}] User: {record.username:<12} | Action: {record.action}")
        print("-----------------")


class UserAccount:
    """Об'єднує користувача, його сесію та журнал аудиту (Композиція)."""

    def __init__(self, user: User, audit_log: AuditLog | None = None):
        self.user = user
        self.session: Session | None = None
        self.audit_log = audit_log if audit_log is not None else AuditLog()

    def login(self, username: str, password: str, ip: str) -> bool:
        """Спроба авторизації користувача та створення сесії."""
        if self.user.username != username:
            self.audit_log.add_log(username, "login_failure_unknown_user")
            return False

        if not self.user.active:
            self.audit_log.add_log(self.user.username, "login_failure_inactive")
            return False

        if self.user.check_password(password):
            self.session = Session(ip)
            self.audit_log.add_log(self.user.username, f"login_success (IP: {ip})")
            return True
        else:
            self.audit_log.add_log(self.user.username, "login_failure_wrong_password")
            return False

    def is_authenticated(self) -> bool:
        """Перевіряє, чи є активна сесія у користувача."""
        if self.session is None:
            return False

        if self.session.is_active(SESSION_TIMEOUT_SEC):
            self.session.touch()
            return True
        else:
            # Сесія протермінована
            self.logout(reason="timeout")
            return False

    def logout(self, reason: str = "manual") -> None:
        """Завершує сесію користувача."""
        if self.session:
            self.audit_log.add_log(self.user.username, f"logout_{reason}")
            self.session = None

    def __getitem__(self, key: str) -> Any:
        """Дозволяє отримувати безпечні атрибути через квадратні дужки."""
        allowed_keys = {"username", "email", "role", "active"}
        if key not in allowed_keys:
            raise KeyError(f"Доступ до атрибута '{key}' заборонено або він не існує.")
        return getattr(self.user, key)

    def __setitem__(self, key: str, value: Any) -> None:
        """Дозволяє змінювати безпечні атрибути через квадратні дужки."""
        if key == "email":
            if not isinstance(value, str):
                raise TypeError("Email має бути рядком.")
            self.user.email = value
        elif key == "active":
            if not isinstance(value, bool):
                raise TypeError("Статус active має бути булевим (True/False).")
            self.user.active = value
        else:
            raise KeyError(
                f"Зміна атрибута '{key}' через словниковий доступ заборонена."
            )
