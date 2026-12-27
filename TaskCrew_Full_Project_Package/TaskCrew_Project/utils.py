"""
Utility functions, local path management, Windows startup integration,
date/time helpers, password hashing, and CSV export utilities for TASK CREW.
All operations are 100% offline.
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import os
import secrets
import shutil
import sys
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Iterable, Mapping, Any, Optional

APP_NAME = "Task Crew"
APP_DIR_NAME = "TaskCrew"
APP_DISPLAY_NAME = "TASK CREW – Smart Offline Desktop To-Do Manager"
APP_CREDIT = "Designed & Developed by Ayush"
APP_VERSION = "1.1.0"

DATE_TIME_FMT = "%Y-%m-%d %H:%M:%S"
DATE_TIME_SHORT_FMT = "%Y-%m-%d %H:%M"
DATE_FMT = "%Y-%m-%d"


def is_frozen() -> bool:
    """Return True if running inside a PyInstaller bundle."""
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


def get_resource_dir() -> Path:
    """Return directory containing bundled read-only resources."""
    if is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent


def _migrate_legacy_taskflow_dir(target_dir: Path) -> None:
    """One-time offline migration from legacy %LOCALAPPDATA%\\TaskFlow if TaskCrew is new."""
    if sys.platform != "win32":
        return
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return
    legacy_dir = Path(local_app_data) / "TaskFlow"
    legacy_db = legacy_dir / "taskflow.db"
    target_db = target_dir / "taskcrew.db"
    if target_db.exists() or not legacy_db.exists():
        return
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(legacy_db, target_db)
        for sub in ("assets", "backups", "exports"):
            src_sub = legacy_dir / sub
            dst_sub = target_dir / sub
            if src_sub.exists() and not dst_sub.exists():
                shutil.copytree(src_sub, dst_sub)
    except Exception:
        pass


def get_app_data_dir() -> Path:
    """
    Return persistent local application data directory.
    Respects TASKCREW_DATA_DIR / TASKFLOW_DATA_DIR env vars for isolated testing.
    Uses %LOCALAPPDATA%\\TaskCrew on Windows (never temp dir).
    """
    override = os.environ.get("TASKCREW_DATA_DIR") or os.environ.get("TASKFLOW_DATA_DIR")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            base = Path(local_app_data) / APP_DIR_NAME
        else:
            base = Path.home() / "AppData" / "Local" / APP_DIR_NAME
        _migrate_legacy_taskflow_dir(base)
    else:
        base = Path.home() / f".{APP_DIR_NAME.lower()}"

    base.mkdir(parents=True, exist_ok=True)
    return base


def get_assets_dir() -> Path:
    path = get_app_data_dir() / "assets"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_logo_dir() -> Path:
    path = get_assets_dir() / "logos"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_default_backup_dir() -> Path:
    path = get_app_data_dir() / "backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_default_export_dir() -> Path:
    path = get_app_data_dir() / "exports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_db_path() -> Path:
    return get_app_data_dir() / "taskcrew.db"


def now_str() -> str:
    """Return current local timestamp string YYYY-MM-DD HH:MM:SS."""
    return datetime.now().strftime(DATE_TIME_FMT)


def today_date() -> date:
    return datetime.now().date()


def parse_datetime(value: Optional[str]) -> Optional[datetime]:
    """Parse ISO-like date or datetime strings stored in SQLite."""
    if not value:
        return None
    val = value.strip()
    for fmt in (DATE_TIME_FMT, DATE_TIME_SHORT_FMT, DATE_FMT):
        try:
            dt = datetime.strptime(val, fmt)
            if fmt == DATE_FMT:
                dt = dt.replace(hour=23, minute=59, second=59)
            return dt
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(val)
    except ValueError:
        return None


def format_display_datetime(value: Optional[str]) -> str:
    """Format timestamp or due date cleanly for UI display."""
    if not value:
        return "No deadline"
    dt = parse_datetime(value)
    if not dt:
        return value
    if value.strip() and len(value.strip()) == 10:
        return dt.strftime("%b %d, %Y")
    return dt.strftime("%b %d, %Y • %I:%M %p")


def format_relative_due(due_str: Optional[str], status: str = "Ongoing") -> tuple[str, str]:
    """
    Return (label, urgency_state) where urgency_state is one of:
    'none', 'completed', 'overdue', 'today', 'upcoming'.
    """
    if status == "Completed":
        return (format_display_datetime(due_str) if due_str else "Completed", "completed")
    if not due_str:
        return ("No due date", "none")
    dt = parse_datetime(due_str)
    if not dt:
        return (due_str, "none")

    now = datetime.now()
    today = now.date()
    due_d = dt.date()

    if dt < now:
        diff = now - dt
        if diff.days >= 1:
            return (f"Overdue by {diff.days}d", "overdue")
        hours = max(1, diff.seconds // 3600)
        return (f"Overdue by {hours}h", "overdue")

    if due_d == today:
        return (f"Today, {dt.strftime('%I:%M %p')}", "today")
    if due_d == today + timedelta(days=1):
        return (f"Tomorrow, {dt.strftime('%I:%M %p')}", "upcoming")
    return (dt.strftime("%b %d, %Y %I:%M %p") if len(due_str.strip()) > 10 else dt.strftime("%b %d, %Y"), "upcoming")


def is_overdue(due_str: Optional[str], status: str) -> bool:
    if status == "Completed" or not due_str:
        return False
    dt = parse_datetime(due_str)
    return bool(dt and dt < datetime.now())


def is_due_today(due_str: Optional[str]) -> bool:
    if not due_str:
        return False
    dt = parse_datetime(due_str)
    return bool(dt and dt.date() == today_date())


def is_upcoming(due_str: Optional[str], status: str) -> bool:
    if status == "Completed" or not due_str:
        return False
    dt = parse_datetime(due_str)
    return bool(dt and dt >= datetime.now())


def export_rows_to_csv(file_path: str | Path, headers: list[str], rows: Iterable[Mapping[str, Any]]) -> int:
    """Write a sequence of dict-like rows to UTF-8 CSV with BOM for Excel compatibility."""
    target = Path(file_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with target.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({h: row.get(h, "") for h in headers})
            count += 1
    return count


def get_startup_command() -> str:
    """Build the command string registered in Windows Run key."""
    if is_frozen():
        return f'"{sys.executable}"'
    main_script = Path(__file__).resolve().parent / "main.py"
    python_exe = sys.executable
    if sys.platform == "win32" and python_exe.lower().endswith("python.exe"):
        pythonw = Path(python_exe).with_name("pythonw.exe")
        if pythonw.exists():
            python_exe = str(pythonw)
    return f'"{python_exe}" "{main_script}"'


def set_windows_startup(enabled: bool) -> tuple[bool, str]:
    """Enable or disable Start with Windows via HKCU Run registry key."""
    if sys.platform != "win32":
        return False, "Windows startup registration is only supported on Windows."
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_ALL_ACCESS) as key:
            if enabled:
                winreg.SetValueEx(key, APP_DIR_NAME, 0, winreg.REG_SZ, get_startup_command())
            else:
                for reg_name in (APP_DIR_NAME, "TaskFlow"):
                    try:
                        winreg.DeleteValue(key, reg_name)
                    except FileNotFoundError:
                        pass
        return True, "Startup preference updated."
    except Exception as exc:
        return False, f"Failed to update Windows startup: {exc}"


def is_windows_startup_enabled() -> bool:
    """Check whether Task Crew is currently registered in Windows Run registry."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_DIR_NAME)
            return True
    except FileNotFoundError:
        return False
    except Exception:
        return False


def hash_password(password: str, iterations: int = 120_000) -> str:
    """Hash a password offline using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2-HMAC-SHA256 hash in constant time."""
    if not stored_hash or not password:
        return False
    try:
        scheme, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False
