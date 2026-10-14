import os
import sys

# Додаємо шлях для імпорту зі спільної папки
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER


def access_control_system():
    print(f"Система контролю доступу (Студент: {STUDENT_NAME}, Група: {GROUP_NAME}, Варіант: {VARIANT_NUMBER})\n")
    
    # Вхідні дані для Варіанту 2 (Завдання 2)
    users = {
        "sysadmin02": {"role": "system_admin", "clearance": 4, "department": "Infrastructure", "active": True},
        "analyst234": {"role": "security_analyst", "clearance": 3, "department": "SOC", "active": True},
        "developer567": {"role": "developer", "clearance": 2, "department": "Development", "active": True},
        "intern890": {"role": "intern", "clearance": 1, "department": "HR", "active": True},
        "external123": {"role": "external", "clearance": 1, "department": "Vendor", "active": False}
    }
    
    resources = [
        ("prod_database", 4), ("dev_environment", 2), ("documentation", 1),
        ("source_code", 3), ("server_configs", 4), ("test_data", 2),
        ("compliance_docs", 3), ("system_logs", 4), ("project_files", 2),
        ("public_wiki", 1)
    ]
    
    security_levels = ("Open", "Internal", "Restricted", "Top Secret")
    blocked_users = {"external123", "old_account", "test_user"}

    print(f"{'Користувач':<15} | {'Статус':<15} | {'Рівень (Назва)':<20} | {'Доступ до ресурсів'}")
    print("-" * 80)

    for username, info in users.items():
        # Перевірка, чи користувач активний і чи не знаходиться в списку заблокованих
        is_active = info["active"]
        is_blocked = username in blocked_users
        
        if not is_active or is_blocked:
            status = "Заблоковано"
            level_name = "N/A"
            accessible_resources = "Відмовлено"
        else:
            status = "Активний"
            clearance = info["clearance"]
            
            # Визначаємо назву рівня безпеки
            level_name = f"{clearance} ({security_levels[clearance - 1]})"
            
            # Шукаємо ресурси, до яких є доступ 
            allowed = [res[0] for res in resources if clearance >= res[1]]
            accessible_resources = f"Дозволено ({len(allowed)} з {len(resources)})"
            
        print(f"{username:<15} | {status:<15} | {level_name:<20} | {accessible_resources}")

if __name__ == '__main__':
    access_control_system()