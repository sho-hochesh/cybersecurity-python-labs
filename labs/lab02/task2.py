import argparse
import hashlib
import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

# Окремий логер для усунення зауважень LOG015
logger = logging.getLogger("FIM")


@dataclass
class FileRecord:
    """Структура даних для збереження інформації про файл."""

    filepath: str
    file_hash: str
    size: int
    mod_date: str


def compute_sha256(filepath: Path) -> str:
    """Обчислює SHA-256 хеш-суму файлу."""
    hasher = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    except OSError:
        return ""


def scan_directory(directory: Path) -> dict[str, dict]:
    """Рекурсивно сканує директорію та створює словник із записами про файли."""
    records = {}
    for filepath in directory.rglob("*"):
        if filepath.is_file():
            file_hash = compute_sha256(filepath)
            stat = filepath.stat()
            # Передаємо tz=timezone.utc для виправлення DTZ006
            mod_date = datetime.fromtimestamp(
                stat.st_mtime, tz=timezone.utc
            ).isoformat()

            rel_path = str(filepath.relative_to(directory))

            record = FileRecord(
                filepath=rel_path,
                file_hash=file_hash,
                size=stat.st_size,
                mod_date=mod_date,
            )
            records[rel_path] = asdict(record)
    return records


def generate_baseline(directory: Path, baseline_path: Path) -> None:
    """Створює еталонний JSON-файл зі станом директорії."""
    print(f"[INFO] Scanning directory: {directory.resolve()}")
    records = scan_directory(directory)

    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    with open(baseline_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=4, ensure_ascii=False)

    print(f"[INFO] Baseline successfully generated at {baseline_path}")
    print(f"[INFO] Total files recorded: {len(records)}")


def check_integrity(directory: Path, baseline_path: Path, log_file: Path) -> None:
    """Перевіряє цілісність директорії, порівнюючи її з еталонним файлом."""
    print(f"[INFO] Loading baseline file: {baseline_path}")

    if not baseline_path.exists():
        print(f"[ERROR] Baseline file not found: {baseline_path}")
        return

    with open(baseline_path, "r", encoding="utf-8") as f:
        baseline_records = json.load(f)

    print(f"[INFO] Scanning directory: {directory.resolve()}\n")
    current_records = scan_directory(directory)

    unchanged = 0
    modified = []
    created = []
    deleted = []

    # Перевіряємо видалені та змінені файли
    for rel_path, base_data in baseline_records.items():
        if rel_path not in current_records:
            deleted.append(rel_path)
            logger.warning(f"File DELETED: {rel_path}")
        else:
            curr_data = current_records[rel_path]
            if base_data["file_hash"] != curr_data["file_hash"]:
                modified.append(
                    (rel_path, base_data["file_hash"], curr_data["file_hash"])
                )
                logger.warning(f"File MODIFIED: {rel_path}")
            else:
                unchanged += 1

    # Перевіряємо створені файли
    for rel_path, curr_data in current_records.items():
        if rel_path not in baseline_records:
            created.append((rel_path, curr_data["size"]))
            logger.warning(f"File CREATED: {rel_path}")

    # Вивід загального підсумку
    total_monitored = len(baseline_records)
    print("=== File Integrity Inspection Summary ===")
    print(f"Total monitored files : {total_monitored}")
    print(f"Unchanged files       : {unchanged}")
    print(f"Modified files        : {len(modified)}")
    print(f"Created files         : {len(created)}")
    print(f"Deleted files         : {len(deleted)}\n")

    # Вивід аномалій
    if modified or created or deleted:
        print("=== Detected Anomalies ===")
        for path, old_hash, new_hash in modified:
            print(f"[MODIFIED] {path}")
            print(f"  Expected SHA-256 : {old_hash}")
            print(f"  Actual SHA-256   : {new_hash}")
        for path, size in created:
            print(f"[CREATED]  {path} (Size: {size} B)")
        for path in deleted:
            print(f"[DELETED]  {path}")

        print(f"\n[WARNING] Security alerts detected! Check audit log at {log_file}")
    else:
        print("[INFO] No anomalies detected. Integrity is intact.")


def main() -> None:
    parser = argparse.ArgumentParser(description="File Integrity Monitor (FIM)")
    parser.add_argument("--dir", type=str, required=True, help="Directory to monitor")
    parser.add_argument(
        "--baseline", type=str, required=True, help="Path to baseline JSON file"
    )
    parser.add_argument(
        "--mode",
        type=str,
        choices=["generate", "check"],
        required=True,
        help="Mode: generate or check",
    )
    parser.add_argument(
        "--log-file",
        type=str,
        default="data/fim_audit.log",
        help="Path to audit log file",
    )

    args = parser.parse_args()

    target_dir = Path(args.dir)
    baseline_file = Path(args.baseline)
    log_file = Path(args.log_file)

    if not target_dir.is_dir():
        print(f"[ERROR] Invalid directory: {target_dir}")
        return

    # Налаштування логування
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_file,
        level=logging.WARNING,
        format="[%(asctime)s] %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    if args.mode == "generate":
        generate_baseline(target_dir, baseline_file)
    elif args.mode == "check":
        check_integrity(target_dir, baseline_file, log_file)


if __name__ == "__main__":
    main()
