"""
SQLite Database Manager for TASK CREW.
Provides automatic initialization, transactional safety, default categories
(with Exam Preparation), application settings, backup/restore, password protection,
and organization reset. 100% offline local storage.
"""

from __future__ import annotations

import shutil
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from utils import (
    DATE_TIME_FMT,
    DATE_TIME_SHORT_FMT,
    get_db_path,
    get_default_backup_dir,
    get_logo_dir,
    hash_password,
    now_str,
    verify_password,
)

DEFAULT_HISTORY_DELETE_PASSWORD = "beml12345"
DEFAULT_MASTER_RESET_PASSWORD = "beml54321"
KEY_HISTORY_PASSWORD = "history_delete_password_hash"
KEY_MASTER_PASSWORD = "master_reset_password_hash"

DEFAULT_CATEGORIES: List[Tuple[str, str]] = [
    ("Personal", "#3B82F6"),
    ("College", "#8B5CF6"),
    ("Projects", "#10B981"),
    ("Internship", "#F59E0B"),
    ("Exam Preparation", "#EF4444"),
    ("Work", "#06B6D4"),
    ("Other", "#64748B"),
]


def get_default_settings() -> Dict[str, str]:
    return {
        "theme": "dark",
        "widget_position": "right",
        "widget_x": "",
        "widget_y": "",
        "widget_width": "390",
        "widget_height": "660",
        "widget_compact": "0",
        "widget_opacity": "96",
        "always_on_top": "1",
        "start_with_windows": "0",
        "default_priority": "Medium",
        "default_category": "Personal",
        "close_action": "ask",
        "logo_path": "",
        "logo_size": "36",
        "notify_deadlines": "1",
        "notify_daily": "1",
        "notify_overdue": "1",
        "last_daily_reminder_date": "",
        "auto_backup_enabled": "1",
        "auto_backup_interval_hours": "24",
        "last_auto_backup_at": "",
        "backup_dir": str(get_default_backup_dir()),
        "full_window_geometry": "",
        "last_display_mode": "widget",
        "completed_collapsed": "0",
        "sample_seeded": "0",
    }


class DatabaseManager:
    """Manages SQLite connections, schema migrations, transactions, and backups."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path) if db_path else get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Provide an atomic transaction context manager."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    @contextmanager
    def read_only(self) -> Iterator[sqlite3.Connection]:
        """Provide a read connection."""
        with self._lock:
            conn = self._connect()
            try:
                yield conn
            finally:
                conn.close()

    def initialize(self) -> None:
        """Create required tables, indexes, defaults, migrations, and seed demo tasks on first launch."""
        with self.transaction() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    category TEXT NOT NULL DEFAULT 'Personal',
                    priority TEXT NOT NULL DEFAULT 'Medium',
                    due_date TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    completed_at TEXT,
                    status TEXT NOT NULL DEFAULT 'Ongoing',
                    is_deleted INTEGER NOT NULL DEFAULT 0,
                    deleted_at TEXT,
                    is_sample INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS activity_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL,
                    task_title TEXT NOT NULL,
                    activity_type TEXT NOT NULL,
                    previous_value TEXT NOT NULL DEFAULT '',
                    new_value TEXT NOT NULL DEFAULT '',
                    timestamp TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    is_default INTEGER NOT NULL DEFAULT 0,
                    color TEXT NOT NULL DEFAULT '#3B82F6',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS application_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status, is_deleted);
                CREATE INDEX IF NOT EXISTS idx_tasks_due ON tasks(due_date);
                CREATE INDEX IF NOT EXISTS idx_tasks_category ON tasks(category);
                CREATE INDEX IF NOT EXISTS idx_history_timestamp ON activity_history(timestamp);
                CREATE INDEX IF NOT EXISTS idx_history_type ON activity_history(activity_type);
                CREATE INDEX IF NOT EXISTS idx_history_task_id ON activity_history(task_id);
                """
            )

            ts = now_str()

            # Migrate legacy "Government Exam Preparation" category to "Exam Preparation"
            legacy_cat = conn.execute(
                "SELECT id FROM categories WHERE name = 'Government Exam Preparation'"
            ).fetchone()
            if legacy_cat:
                new_cat = conn.execute(
                    "SELECT id FROM categories WHERE name = 'Exam Preparation'"
                ).fetchone()
                if new_cat:
                    conn.execute("DELETE FROM categories WHERE id = ?", (legacy_cat["id"],))
                else:
                    conn.execute(
                        "UPDATE categories SET name = 'Exam Preparation', is_default = 1 WHERE id = ?",
                        (legacy_cat["id"],),
                    )
            conn.execute(
                "UPDATE tasks SET category = 'Exam Preparation' WHERE category = 'Government Exam Preparation'"
            )
            conn.execute(
                "UPDATE application_settings SET value = 'Exam Preparation', updated_at = ? "
                "WHERE key = 'default_category' AND value = 'Government Exam Preparation'",
                (ts,),
            )

            for cat_name, cat_color in DEFAULT_CATEGORIES:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO categories (name, is_default, color, created_at)
                    VALUES (?, 1, ?, ?)
                    """,
                    (cat_name, cat_color, ts),
                )

            defaults = get_default_settings()
            for k, v in defaults.items():
                conn.execute(
                    """
                    INSERT OR IGNORE INTO application_settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    """,
                    (k, v, ts),
                )

            for pw_key, default_pw in (
                (KEY_HISTORY_PASSWORD, DEFAULT_HISTORY_DELETE_PASSWORD),
                (KEY_MASTER_PASSWORD, DEFAULT_MASTER_RESET_PASSWORD),
            ):
                existing_pw = conn.execute(
                    "SELECT value FROM application_settings WHERE key = ?", (pw_key,)
                ).fetchone()
                if not existing_pw or not existing_pw["value"]:
                    conn.execute(
                        """
                        INSERT INTO application_settings (key, value, updated_at)
                        VALUES (?, ?, ?)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                        """,
                        (pw_key, hash_password(default_pw), ts),
                    )

            row = conn.execute(
                "SELECT value FROM application_settings WHERE key = 'sample_seeded'"
            ).fetchone()
            task_count = conn.execute("SELECT COUNT(*) AS cnt FROM tasks").fetchone()["cnt"]
            if row and row["value"] == "0" and task_count == 0:
                self._seed_sample_tasks_conn(conn)
                conn.execute(
                    "UPDATE application_settings SET value = '1', updated_at = ? WHERE key = 'sample_seeded'",
                    (ts,),
                )

    def _seed_sample_tasks_conn(self, conn: sqlite3.Connection) -> None:
        """Insert realistic sample tasks across categories for immediate onboarding."""
        now = datetime.now()
        ts = now.strftime(DATE_TIME_FMT)
        today_evening = now.replace(hour=20, minute=0, second=0).strftime(DATE_TIME_SHORT_FMT)
        if now.hour >= 20:
            today_evening = (now + timedelta(hours=2)).strftime(DATE_TIME_SHORT_FMT)
        tomorrow_morning = (now + timedelta(days=1)).replace(hour=10, minute=30, second=0).strftime(DATE_TIME_SHORT_FMT)
        next_week = (now + timedelta(days=5)).replace(hour=17, minute=0, second=0).strftime(DATE_TIME_SHORT_FMT)
        yesterday = (now - timedelta(days=1)).replace(hour=18, minute=0, second=0).strftime(DATE_TIME_SHORT_FMT)
        earlier_today = (now - timedelta(hours=3)).strftime(DATE_TIME_FMT)

        samples = [
            (
                "Finalize Project Architecture Document",
                "Review module boundaries and SQLite transaction schema before code freeze.",
                "Projects",
                "High",
                today_evening,
                ts,
                ts,
                None,
                "Ongoing",
            ),
            (
                "Revise Quantitative Aptitude & Mock Test",
                "Complete 40 timed reasoning and arithmetic questions and log accuracy.",
                "Exam Preparation",
                "High",
                tomorrow_morning,
                ts,
                ts,
                None,
                "Ongoing",
            ),
            (
                "Submit Weekly Internship Progress Log",
                "Summarize API testing results and UI polish tasks completed this week.",
                "Internship",
                "Medium",
                next_week,
                ts,
                ts,
                None,
                "Ongoing",
            ),
            (
                "Prepare Operating Systems Lab Notes",
                "Write concise summary on CPU scheduling and deadlock avoidance.",
                "College",
                "Medium",
                yesterday,
                ts,
                ts,
                None,
                "Ongoing",
            ),
            (
                "Organize Local Workspace & Backup Drive",
                "Clean desktop folders and verify offline backup archive.",
                "Personal",
                "Low",
                today_evening,
                earlier_today,
                ts,
                ts,
                "Completed",
            ),
        ]

        for title, desc, cat, prio, due, created, updated, completed, status in samples:
            cur = conn.execute(
                """
                INSERT INTO tasks (
                    title, description, category, priority, due_date,
                    created_at, updated_at, completed_at, status, is_deleted, is_sample
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1)
                """,
                (title, desc, cat, prio, due, created, updated, completed, status),
            )
            task_id = cur.lastrowid
            conn.execute(
                """
                INSERT INTO activity_history (
                    task_id, task_title, activity_type, previous_value, new_value, timestamp, description
                ) VALUES (?, ?, 'Task Created', '', ?, ?, ?)
                """,
                (task_id, title, f"{cat} | {prio}", created, "Sample task initialized"),
            )
            if status == "Completed" and completed:
                conn.execute(
                    """
                    INSERT INTO activity_history (
                        task_id, task_title, activity_type, previous_value, new_value, timestamp, description
                    ) VALUES (?, ?, 'Task Marked Completed', 'Ongoing', 'Completed', ?, ?)
                    """,
                    (task_id, title, completed, "Sample task marked completed"),
                )

    def seed_sample_tasks(self) -> int:
        """Allow user to add sample tasks manually if desired."""
        with self.transaction() as conn:
            before = conn.execute("SELECT COUNT(*) FROM tasks WHERE is_sample = 1 AND is_deleted = 0").fetchone()[0]
            self._seed_sample_tasks_conn(conn)
            after = conn.execute("SELECT COUNT(*) FROM tasks WHERE is_sample = 1 AND is_deleted = 0").fetchone()[0]
            return after - before

    def remove_sample_tasks(self) -> int:
        """
        Remove all sample demonstration tasks from the tasks table so they do not
        clutter active or trash lists, while preserving permanent activity history.
        """
        ts = now_str()
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT id, title, is_deleted FROM tasks WHERE is_sample = 1"
            ).fetchall()
            for row in rows:
                if not row["is_deleted"]:
                    conn.execute(
                        """
                        INSERT INTO activity_history (
                            task_id, task_title, activity_type, previous_value, new_value, timestamp, description
                        ) VALUES (?, ?, 'Task Deleted', 'Active', 'Removed', ?, 'Sample demonstration task removed by user')
                        """,
                        (row["id"], row["title"], ts),
                    )
            conn.execute("DELETE FROM tasks WHERE is_sample = 1")
            return len(rows)

    def get_setting(self, key: str, default: str = "") -> str:
        with self.read_only() as conn:
            row = conn.execute(
                "SELECT value FROM application_settings WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else default

    def get_all_settings(self) -> Dict[str, str]:
        defaults = get_default_settings()
        with self.read_only() as conn:
            rows = conn.execute("SELECT key, value FROM application_settings").fetchall()
            for r in rows:
                defaults[r["key"]] = r["value"]
        return defaults

    def set_setting(self, key: str, value: Any) -> None:
        ts = now_str()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO application_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, str(value), ts),
            )

    def set_settings(self, items: Dict[str, Any]) -> None:
        ts = now_str()
        with self.transaction() as conn:
            for key, value in items.items():
                conn.execute(
                    """
                    INSERT INTO application_settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (key, str(value), ts),
                )

    def create_backup(self, destination: Optional[Path] = None) -> Path:
        """Create a consistent SQLite hot backup using sqlite3 backup API."""
        if destination is None:
            backup_dir = Path(self.get_setting("backup_dir") or get_default_backup_dir())
            backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            destination = backup_dir / f"taskcrew_backup_{stamp}.db"
        else:
            destination = Path(destination)
            destination.parent.mkdir(parents=True, exist_ok=True)

        with self._lock:
            src = self._connect()
            dst = sqlite3.connect(str(destination))
            try:
                src.backup(dst)
                dst.commit()
            finally:
                dst.close()
                src.close()

        self.set_setting("last_auto_backup_at", now_str())
        return destination

    def validate_backup_file(self, backup_path: Path) -> Tuple[bool, str]:
        """Verify that a selected file is a valid Task Crew SQLite database."""
        backup_path = Path(backup_path)
        if not backup_path.exists() or not backup_path.is_file():
            return False, "Backup file does not exist."
        try:
            conn = sqlite3.connect(str(backup_path))
            try:
                tables = {
                    row[0]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                required = {"tasks", "activity_history", "categories", "application_settings"}
                missing = required - tables
                if missing:
                    return False, f"Invalid backup file (missing tables: {', '.join(sorted(missing))})."
                integrity = conn.execute("PRAGMA integrity_check;").fetchone()
                if not integrity or integrity[0] != "ok":
                    return False, "Backup database failed integrity check."
                return True, "Valid Task Crew backup."
            finally:
                conn.close()
        except Exception as exc:
            return False, f"Could not read backup file: {exc}"

    def restore_backup(self, backup_path: Path) -> Tuple[bool, str]:
        """
        Safely restore database from a validated backup file.
        Creates an automatic pre-restore safety backup first.
        """
        backup_path = Path(backup_path)
        ok, msg = self.validate_backup_file(backup_path)
        if not ok:
            return False, msg

        try:
            safety_dir = get_default_backup_dir()
            safety_path = safety_dir / f"pre_restore_safety_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            self.create_backup(safety_path)

            with self._lock:
                src = sqlite3.connect(str(backup_path))
                dst = self._connect()
                try:
                    src.backup(dst)
                    dst.commit()
                finally:
                    dst.close()
                    src.close()

            self.initialize()
            return True, f"Database restored successfully. Safety copy saved at {safety_path.name}."
        except Exception as exc:
            return False, f"Restore failed: {exc}"

    def maybe_run_auto_backup(self) -> Optional[Path]:
        """Run automatic backup if enabled and interval has elapsed."""
        settings = self.get_all_settings()
        if settings.get("auto_backup_enabled", "1") != "1":
            return None
        try:
            hours = max(1, int(settings.get("auto_backup_interval_hours", "24")))
        except ValueError:
            hours = 24

        last_str = settings.get("last_auto_backup_at", "")
        should_backup = False
        if not last_str:
            should_backup = True
        else:
            try:
                last_dt = datetime.strptime(last_str, DATE_TIME_FMT)
                if datetime.now() - last_dt >= timedelta(hours=hours):
                    should_backup = True
            except ValueError:
                should_backup = True

        if not should_backup:
            return None

        backup_path = self.create_backup()
        backup_dir = backup_path.parent
        auto_files = sorted(
            backup_dir.glob("taskcrew_backup_*.db"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in auto_files[15:]:
            try:
                old.unlink()
            except OSError:
                pass
        return backup_path

    def export_full_snapshot_copy(self, target_path: Path) -> Path:
        """Copy backup file to user-chosen location."""
        created = self.create_backup(target_path)
        if not created.exists():
            shutil.copy2(self.db_path, target_path)
        return Path(target_path)

    def _verify_setting_password(self, setting_key: str, candidate: str) -> bool:
        stored = self.get_setting(setting_key, "")
        return verify_password(candidate, stored)

    def _change_setting_password(
        self,
        setting_key: str,
        current_password: str,
        new_password: str,
        label: str,
    ) -> Tuple[bool, str]:
        if not self._verify_setting_password(setting_key, current_password):
            return False, f"Current {label} password is incorrect."
        clean_new = new_password.strip()
        if len(clean_new) < 4:
            return False, "New password must be at least 4 characters long."
        self.set_setting(setting_key, hash_password(clean_new))
        return True, f"{label} password updated successfully."

    def verify_history_password(self, password: str) -> bool:
        return self._verify_setting_password(KEY_HISTORY_PASSWORD, password)

    def change_history_password(self, current_password: str, new_password: str) -> Tuple[bool, str]:
        return self._change_setting_password(
            KEY_HISTORY_PASSWORD,
            current_password,
            new_password,
            "Activity History deletion",
        )

    def verify_master_password(self, password: str) -> bool:
        return self._verify_setting_password(KEY_MASTER_PASSWORD, password)

    def change_master_password(self, current_password: str, new_password: str) -> Tuple[bool, str]:
        return self._change_setting_password(
            KEY_MASTER_PASSWORD,
            current_password,
            new_password,
            "Delete All Data / Master Reset",
        )

    def delete_all_activity_history(self) -> int:
        """Permanently delete all rows from activity_history and reset its sequence."""
        with self.transaction() as conn:
            cnt = int(conn.execute("SELECT COUNT(*) FROM activity_history").fetchone()[0])
            conn.execute("DELETE FROM activity_history")
            try:
                conn.execute("DELETE FROM sqlite_sequence WHERE name = 'activity_history'")
            except sqlite3.OperationalError:
                pass
        self.save_and_checkpoint()
        return cnt

    def reset_all_data_for_organization(
        self,
        clear_logo: bool = True,
        clear_backups: bool = True,
        reset_preferences: bool = True,
        reset_passwords: bool = False,
    ) -> Dict[str, int]:
        """
        Completely wipe all tasks, demo data, activity history, and custom categories
        to prepare a clean, fresh project ready for organization handoff.
        Marks sample_seeded='1' so demo tasks do not re-appear on next launch.
        """
        ts = now_str()
        with self.transaction() as conn:
            tasks_deleted = int(conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0])
            history_deleted = int(conn.execute("SELECT COUNT(*) FROM activity_history").fetchone()[0])
            custom_cats_deleted = int(
                conn.execute("SELECT COUNT(*) FROM categories WHERE is_default = 0").fetchone()[0]
            )

            conn.execute("DELETE FROM tasks")
            conn.execute("DELETE FROM activity_history")
            conn.execute("DELETE FROM categories WHERE is_default = 0")
            try:
                conn.execute(
                    "DELETE FROM sqlite_sequence WHERE name IN ('tasks', 'activity_history')"
                )
            except sqlite3.OperationalError:
                pass

            for cat_name, cat_color in DEFAULT_CATEGORIES:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO categories (name, is_default, color, created_at)
                    VALUES (?, 1, ?, ?)
                    """,
                    (cat_name, cat_color, ts),
                )

            if reset_preferences:
                defaults = get_default_settings()
                defaults["sample_seeded"] = "1"
                for k, v in defaults.items():
                    conn.execute(
                        """
                        INSERT INTO application_settings (key, value, updated_at)
                        VALUES (?, ?, ?)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                        """,
                        (k, v, ts),
                    )
            else:
                conn.execute(
                    """
                    INSERT INTO application_settings (key, value, updated_at)
                    VALUES ('sample_seeded', '1', ?)
                    ON CONFLICT(key) DO UPDATE SET value = '1', updated_at = excluded.updated_at
                    """,
                    (ts,),
                )

            if reset_passwords:
                conn.execute(
                    """
                    INSERT INTO application_settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (KEY_HISTORY_PASSWORD, hash_password(DEFAULT_HISTORY_DELETE_PASSWORD), ts),
                )
                conn.execute(
                    """
                    INSERT INTO application_settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (KEY_MASTER_PASSWORD, hash_password(DEFAULT_MASTER_RESET_PASSWORD), ts),
                )

        if clear_logo:
            self.set_setting("logo_path", "")
            logo_dir = get_logo_dir()
            for item in logo_dir.iterdir():
                if item.is_file() and item.name != "default_taskcrew_logo.svg":
                    try:
                        item.unlink()
                    except OSError:
                        pass

        backups_removed = 0
        if clear_backups:
            backup_dirs = {get_default_backup_dir()}
            configured_bdir = self.get_setting("backup_dir", "").strip()
            if configured_bdir:
                backup_dirs.add(Path(configured_bdir))
            for bdir in backup_dirs:
                if bdir.exists() and bdir.is_dir():
                    for f in bdir.glob("*.db"):
                        try:
                            f.unlink()
                            backups_removed += 1
                        except OSError:
                            pass
            self.set_setting("last_auto_backup_at", "")

        with self._lock:
            conn = self._connect()
            try:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
                conn.execute("VACUUM;")
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            finally:
                conn.close()

        return {
            "tasks_deleted": tasks_deleted,
            "history_deleted": history_deleted,
            "custom_categories_deleted": custom_cats_deleted,
            "backups_removed": backups_removed,
        }

    def save_and_checkpoint(self) -> None:
        """Flush SQLite WAL frames safely into the main database file."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            finally:
                conn.close()
