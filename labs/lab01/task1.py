import os
import random
import sys

# Додаємо шлях для імпорту зі спільної папки
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER


def analyze_passwords():
    print(f"Аналіз паролів (Студент: {STUDENT_NAME}, Група: {GROUP_NAME}, Варіант: {VARIANT_NUMBER})\n")
    
    # Вхідні дані для Варіанту 2
    passwords = [
        "Hello123!", "simple", "CompL3x@Pass", "password", "Strong#2023", 
        "weak", "MySecur3!", "12345", "Advanced@1", "basic"
    ]
    criteria = {
        "min_length": 10, "require_digits": True, 
        "require_upper": True, "require_special": True
    }
    forbidden_passwords = {"password", "simple", "weak", "basic", "12345", "hello"}

    # генеруємо 3 випадкові індекси та дублюємо паролі в кінець списку
    random_indices = random.sample(range(len(passwords)), 3)
    for i in random_indices:
        passwords.append(passwords[i])   # pylint: disable=E1126

    print(f"{'Пароль':<20} | {'Статус'}")
    print("-" * 40)

    for p in passwords:
        length = len(p)
        has_digit = any(c.isdigit() for c in p)
        has_upper = any(c.isupper() for c in p)
        has_lower = any(c.islower() for c in p)
        has_special = any(not c.isalnum() for c in p)
        
        # Перевірка на заборонені паролі без урахування регістру або недостатню довжину
        is_forbidden = p.lower() in forbidden_passwords or length < criteria["min_length"]
        
        # Перевірка чи виконуються всі критерії безпеки
        meets_all_criteria = has_digit and has_upper and has_lower and has_special
        
        if is_forbidden:
            status = "Заборонений"
        elif meets_all_criteria and length >= criteria["min_length"] + 4 and passwords.count(p) == 1:
            status = "Дуже сильний"
        elif meets_all_criteria and length < criteria["min_length"] + 4:
            status = "Сильний"
        elif not is_forbidden and length >= criteria["min_length"] and (has_digit or has_upper or has_special or has_lower):
            status = "Середній"
        else:
            status = "Слабкий"

        print(f"{p:<20} | {status}")

if __name__ == '__main__':
    analyze_passwords()