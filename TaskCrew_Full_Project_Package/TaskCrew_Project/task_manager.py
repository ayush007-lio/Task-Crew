"""
Task & Category Management Service for TASK CREW.
Implements full CRUD, soft-delete & restore, category management,
filtering, sorting, dashboard statistics, and CSV export.
Every state mutation atomically logs to activity_history in the same SQLite transaction.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from database import DatabaseManager
from utils import (
    export_rows_to_csv,
    is_due_today,
    is_overdue,
    is_upcoming,
    now_str,
    parse_datetime,
    today_date,
)

PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}
VALID_PRIORITIES = ("High", "Medium", "Low")

ACTIVITY_CREATED = "Task Created"
ACTIVITY_EDITED = "Task Edited"
ACTIVITY_COMPLETED = "Task Marked Completed"
ACTIVITY_REOPENED = "Task Reopened"
ACTIVITY_DELETED = "Task Deleted"
ACTIVITY_RESTORED = "Task Restored"
ACTIVITY_PRIORITY_CHANGED = "Task Priority Changed"
ACTIVITY_DEADLINE_CHANGED = "Task Deadline Changed"
ACTIVITY_CATEGORY_CHANGED = "Task Category Changed"


@dataclass
class Task:
    id: int
    title: str
    description: str
    category: str
    priority: str
    due_date: Optional[str]
    created_at: str
    updated_at: str
    completed_at: Optional[str]
    status: str
    is_deleted: bool
    deleted_at: Optional[str]
    is_sample: bool

    @property
    def display_id(self) -> str:
        return f"TC-{self.id:04d}"

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Task":
        return cls(
            id=int(row["id"]),
            title=row["title"],
            description=row["description"] or "",
            category=row["category"] or "Personal",
            priority=row["priority"] or "Medium",
            due_date=row["due_date"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            completed_at=row["completed_at"],
            status=row["status"] or "Ongoing",
            is_deleted=bool(row["is_deleted"]),
            deleted_at=row["deleted_at"],
            is_sample=bool(row["is_sample"]),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "display_id": self.display_id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "priority": self.priority,
            "due_date": self.due_date or "",
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at or "",
            "status": self.status,
            "is_deleted": int(self.is_deleted),
            "deleted_at": self.deleted_at or "",
        }


@dataclass
class Category:
    id: int
    name: str
    is_default: bool
    color: str
    created_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Category":
        return cls(
            id=int(row["id"]),
            name=row["name"],
            is_default=bool(row["is_default"]),
            color=row["color"] or "#3B82F6",
            created_at=row["created_at"],
        )


class TaskManager:
    """Business logic for tasks, categories, statistics, and history logging."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    @staticmethod
    def _log_activity(
        conn: sqlite3.Connection,
        task_id: int,
        task_title: str,
        activity_type: str,
        previous_value: str = "",
        new_value: str = "",
        description: str = "",
        timestamp: Optional[str] = None,
    ) -> None:
        conn.execute(
            """
            INSERT INTO activity_history (
                task_id, task_title, activity_type, previous_value, new_value, timestamp, description
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task_id,
                task_title,
                activity_type,
                previous_value or "",
                new_value or "",
                timestamp or now_str(),
                description or "",
            ),
        )

    def add_task(
        self,
        title: str,
        description: str = "",
        category: Optional[str] = None,
        priority: Optional[str] = None,
        due_date: Optional[str] = None,
    ) -> Task:
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Task title is required.")

        settings = self.db.get_all_settings()
        chosen_cat = (category or settings.get("default_category") or "Personal").strip()
        chosen_prio = (priority or settings.get("default_priority") or "Medium").strip()
        if chosen_prio not in VALID_PRIORITIES:
            chosen_prio = "Medium"
        clean_due = due_date.strip() if due_date and due_date.strip() else None
        clean_desc = description.strip()
        ts = now_str()

        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO tasks (
                    title, description, category, priority, due_date,
                    created_at, updated_at, completed_at, status, is_deleted, is_sample
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 'Ongoing', 0, 0)
                """,
                (clean_title, clean_desc, chosen_cat, chosen_prio, clean_due, ts, ts),
            )
            task_id = int(cur.lastrowid)
            due_info = clean_due or "No deadline"
            self._log_activity(
                conn,
                task_id=task_id,
                task_title=clean_title,
                activity_type=ACTIVITY_CREATED,
                previous_value="",
                new_value=f"{chosen_cat} | {chosen_prio} | {due_info}",
                description=f"Created task in '{chosen_cat}' with {chosen_prio} priority.",
                timestamp=ts,
            )
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return Task.from_row(row)

    def get_task(self, task_id: int) -> Optional[Task]:
        with self.db.read_only() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return Task.from_row(row) if row else None

    def update_task(
        self,
        task_id: int,
        title: str,
        description: str = "",
        category: str = "Personal",
        priority: str = "Medium",
        due_date: Optional[str] = None,
    ) -> Task:
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Task title cannot be empty.")
        if priority not in VALID_PRIORITIES:
            priority = "Medium"
        clean_desc = description.strip()
        clean_cat = category.strip() or "Personal"
        clean_due = due_date.strip() if due_date and due_date.strip() else None
        ts = now_str()

        with self.db.transaction() as conn:
            existing_row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if not existing_row:
                raise ValueError(f"Task #{task_id} not found.")
            old = Task.from_row(existing_row)

            conn.execute(
                """
                UPDATE tasks
                SET title = ?, description = ?, category = ?, priority = ?, due_date = ?, updated_at = ?
                WHERE id = ?
                """,
                (clean_title, clean_desc, clean_cat, priority, clean_due, ts, task_id),
            )

            changes: List[str] = []
            if old.title != clean_title:
                changes.append("title")
            if old.description != clean_desc:
                changes.append("description")

            if old.priority != priority:
                self._log_activity(
                    conn,
                    task_id=task_id,
                    task_title=clean_title,
                    activity_type=ACTIVITY_PRIORITY_CHANGED,
                    previous_value=old.priority,
                    new_value=priority,
                    description=f"Priority changed from {old.priority} to {priority}.",
                    timestamp=ts,
                )

            old_due_str = old.due_date or "No deadline"
            new_due_str = clean_due or "No deadline"
            if old_due_str != new_due_str:
                self._log_activity(
                    conn,
                    task_id=task_id,
                    task_title=clean_title,
                    activity_type=ACTIVITY_DEADLINE_CHANGED,
                    previous_value=old_due_str,
                    new_value=new_due_str,
                    description=f"Deadline changed from '{old_due_str}' to '{new_due_str}'.",
                    timestamp=ts,
                )

            if old.category != clean_cat:
                self._log_activity(
                    conn,
                    task_id=task_id,
                    task_title=clean_title,
                    activity_type=ACTIVITY_CATEGORY_CHANGED,
                    previous_value=old.category,
                    new_value=clean_cat,
                    description=f"Category changed from '{old.category}' to '{clean_cat}'.",
                    timestamp=ts,
                )

            if changes:
                prev_summary = f"Title: {old.title}" if old.title != clean_title else "Description updated"
                new_summary = f"Title: {clean_title}" if old.title != clean_title else "Description updated"
                desc_msg = f"Updated {', '.join(changes)}."
                self._log_activity(
                    conn,
                    task_id=task_id,
                    task_title=clean_title,
                    activity_type=ACTIVITY_EDITED,
                    previous_value=prev_summary,
                    new_value=new_summary,
                    description=desc_msg,
                    timestamp=ts,
                )

            updated_row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return Task.from_row(updated_row)

    def complete_task(self, task_id: int) -> Task:
        ts = now_str()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if not row:
                raise ValueError(f"Task #{task_id} not found.")
            task = Task.from_row(row)
            if task.status != "Completed":
                conn.execute(
                    """
                    UPDATE tasks
                    SET status = 'Completed', completed_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (ts, ts, task_id),
                )
                self._log_activity(
                    conn,
                    task_id=task_id,
                    task_title=task.title,
                    activity_type=ACTIVITY_COMPLETED,
                    previous_value=task.status,
                    new_value="Completed",
                    description=f"Task marked completed at {ts}.",
                    timestamp=ts,
                )
            updated = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return Task.from_row(updated)

    def reopen_task(self, task_id: int) -> Task:
        ts = now_str()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if not row:
                raise ValueError(f"Task #{task_id} not found.")
            task = Task.from_row(row)
            if task.status != "Ongoing":
                conn.execute(
                    """
                    UPDATE tasks
                    SET status = 'Ongoing', completed_at = NULL, updated_at = ?
                    WHERE id = ?
                    """,
                    (ts, task_id),
                )
                self._log_activity(
                    conn,
                    task_id=task_id,
                    task_title=task.title,
                    activity_type=ACTIVITY_REOPENED,
                    previous_value=task.status,
                    new_value="Ongoing",
                    description="Task reopened and moved back to Ongoing.",
                    timestamp=ts,
                )
            updated = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return Task.from_row(updated)

    def delete_task(self, task_id: int) -> Task:
        """
        Soft-delete a task: removes it from active task lists while NEVER
        deleting its activity history and allowing full restoration later.
        """
        ts = now_str()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if not row:
                raise ValueError(f"Task #{task_id} not found.")
            task = Task.from_row(row)
            if not task.is_deleted:
                conn.execute(
                    """
                    UPDATE tasks
                    SET is_deleted = 1, deleted_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (ts, ts, task_id),
                )
                self._log_activity(
                    conn,
                    task_id=task_id,
                    task_title=task.title,
                    activity_type=ACTIVITY_DELETED,
                    previous_value=task.status,
                    new_value="Deleted",
                    description="Task deleted from active lists (recoverable from Deleted Tasks / History).",
                    timestamp=ts,
                )
            updated = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return Task.from_row(updated)

    def restore_task(self, task_id: int) -> Task:
        """Restore a previously soft-deleted task back to active lists."""
        ts = now_str()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if not row:
                raise ValueError(f"Task #{task_id} not found.")
            task = Task.from_row(row)
            if task.is_deleted:
                conn.execute(
                    """
                    UPDATE tasks
                    SET is_deleted = 0, deleted_at = NULL, updated_at = ?
                    WHERE id = ?
                    """,
                    (ts, task_id),
                )
                self._log_activity(
                    conn,
                    task_id=task_id,
                    task_title=task.title,
                    activity_type=ACTIVITY_RESTORED,
                    previous_value="Deleted",
                    new_value=task.status,
                    description=f"Task restored to '{task.status}' list.",
                    timestamp=ts,
                )
            updated = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return Task.from_row(updated)

    def list_tasks(
        self,
        filter_mode: str = "All Tasks",
        category: str = "All Categories",
        search_text: str = "",
        sort_by: str = "Deadline",
        include_deleted: bool = False,
        only_deleted: bool = False,
    ) -> List[Task]:
        with self.db.read_only() as conn:
            if only_deleted:
                rows = conn.execute("SELECT * FROM tasks WHERE is_deleted = 1").fetchall()
            elif include_deleted:
                rows = conn.execute("SELECT * FROM tasks").fetchall()
            else:
                rows = conn.execute("SELECT * FROM tasks WHERE is_deleted = 0").fetchall()

        tasks = [Task.from_row(r) for r in rows]

        if category and category != "All Categories":
            tasks = [t for t in tasks if t.category == category]

        q = search_text.strip().lower()
        if q:
            tasks = [
                t
                for t in tasks
                if q in t.title.lower()
                or q in t.description.lower()
                or q in t.category.lower()
                or q in t.display_id.lower()
            ]

        if not only_deleted:
            if filter_mode == "Today":
                tasks = [t for t in tasks if is_due_today(t.due_date)]
            elif filter_mode == "Upcoming":
                tasks = [t for t in tasks if is_upcoming(t.due_date, t.status)]
            elif filter_mode == "Completed":
                tasks = [t for t in tasks if t.status == "Completed"]
            elif filter_mode == "Ongoing":
                tasks = [t for t in tasks if t.status == "Ongoing"]
            elif filter_mode == "Overdue":
                tasks = [t for t in tasks if is_overdue(t.due_date, t.status)]
            elif filter_mode == "High Priority":
                tasks = [t for t in tasks if t.priority == "High" and t.status == "Ongoing"]

        return self._sort_tasks(tasks, sort_by)

    @staticmethod
    def _sort_tasks(tasks: List[Task], sort_by: str) -> List[Task]:
        if sort_by == "Priority":
            return sorted(
                tasks,
                key=lambda t: (
                    0 if t.status == "Ongoing" else 1,
                    PRIORITY_ORDER.get(t.priority, 9),
                    parse_datetime(t.due_date) or datetime.max,
                    -t.id,
                ),
            )
        if sort_by == "Newest First":
            return sorted(tasks, key=lambda t: (t.created_at, t.id), reverse=True)
        if sort_by == "Title":
            return sorted(tasks, key=lambda t: t.title.lower())
        return sorted(
            tasks,
            key=lambda t: (
                0 if t.status == "Ongoing" else 1,
                0 if t.due_date else 1,
                parse_datetime(t.due_date) or datetime.max,
                PRIORITY_ORDER.get(t.priority, 9),
                -t.id,
            ),
        )

    def list_categories(self) -> List[Category]:
        with self.db.read_only() as conn:
            rows = conn.execute(
                "SELECT * FROM categories ORDER BY is_default DESC, name COLLATE NOCASE ASC"
            ).fetchall()
            return [Category.from_row(r) for r in rows]

    def get_category_names(self) -> List[str]:
        return [c.name for c in self.list_categories()]

    def create_category(self, name: str, color: str = "#3B82F6") -> Category:
        clean = name.strip()
        if not clean:
            raise ValueError("Category name cannot be empty.")
        ts = now_str()
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT id FROM categories WHERE LOWER(name) = LOWER(?)", (clean,)
            ).fetchone()
            if existing:
                raise ValueError(f"Category '{clean}' already exists.")
            cur = conn.execute(
                "INSERT INTO categories (name, is_default, color, created_at) VALUES (?, 0, ?, ?)",
                (clean, color or "#3B82F6", ts),
            )
            row = conn.execute("SELECT * FROM categories WHERE id = ?", (cur.lastrowid,)).fetchone()
            return Category.from_row(row)

    def rename_category(self, category_id: int, new_name: str) -> Category:
        clean = new_name.strip()
        if not clean:
            raise ValueError("New category name cannot be empty.")
        ts = now_str()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()
            if not row:
                raise ValueError("Category not found.")
            old_name = row["name"]
            dup = conn.execute(
                "SELECT id FROM categories WHERE LOWER(name) = LOWER(?) AND id != ?",
                (clean, category_id),
            ).fetchone()
            if dup:
                raise ValueError(f"Category '{clean}' already exists.")

            conn.execute("UPDATE categories SET name = ? WHERE id = ?", (clean, category_id))
            conn.execute(
                "UPDATE tasks SET category = ?, updated_at = ? WHERE category = ?",
                (clean, ts, old_name),
            )
            setting_row = conn.execute(
                "SELECT value FROM application_settings WHERE key = 'default_category'"
            ).fetchone()
            if setting_row and setting_row["value"] == old_name:
                conn.execute(
                    "UPDATE application_settings SET value = ?, updated_at = ? WHERE key = 'default_category'",
                    (clean, ts),
                )
            updated = conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()
            return Category.from_row(updated)

    def delete_category(self, category_id: int) -> str:
        """Delete a custom category and reassign its tasks to 'Other'."""
        ts = now_str()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()
            if not row:
                raise ValueError("Category not found.")
            if row["is_default"]:
                raise ValueError(f"Default category '{row['name']}' cannot be deleted.")
            old_name = row["name"]
            conn.execute(
                "UPDATE tasks SET category = 'Other', updated_at = ? WHERE category = ?",
                (ts, old_name),
            )
            setting_row = conn.execute(
                "SELECT value FROM application_settings WHERE key = 'default_category'"
            ).fetchone()
            if setting_row and setting_row["value"] == old_name:
                conn.execute(
                    "UPDATE application_settings SET value = 'Other', updated_at = ? WHERE key = 'default_category'",
                    (ts,),
                )
            conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
            return old_name

    def get_dashboard_stats(self) -> Dict[str, Any]:
        tasks = self.list_tasks(filter_mode="All Tasks")
        total = len(tasks)
        completed = sum(1 for t in tasks if t.status == "Completed")
        ongoing = sum(1 for t in tasks if t.status == "Ongoing")
        overdue = sum(1 for t in tasks if is_overdue(t.due_date, t.status))
        today_tasks = sum(1 for t in tasks if is_due_today(t.due_date))
        high_priority_ongoing = sum(
            1 for t in tasks if t.status == "Ongoing" and t.priority == "High"
        )
        completion_pct = round((completed / total) * 100, 1) if total > 0 else 0.0

        today = today_date()
        completed_today = 0
        for t in tasks:
            if t.status == "Completed" and t.completed_at:
                dt = parse_datetime(t.completed_at)
                if dt and dt.date() == today:
                    completed_today += 1

        weekly = []
        for offset in range(6, -1, -1):
            d = today - timedelta(days=offset)
            label = d.strftime("%a")
            cnt = 0
            for t in tasks:
                if t.status == "Completed" and t.completed_at:
                    dt = parse_datetime(t.completed_at)
                    if dt and dt.date() == d:
                        cnt += 1
            weekly.append((label, cnt))

        cat_counts: Dict[str, Dict[str, int]] = {}
        for t in tasks:
            entry = cat_counts.setdefault(t.category, {"total": 0, "completed": 0, "ongoing": 0})
            entry["total"] += 1
            if t.status == "Completed":
                entry["completed"] += 1
            else:
                entry["ongoing"] += 1

        prio_counts = {"High": 0, "Medium": 0, "Low": 0}
        for t in tasks:
            if t.status == "Ongoing":
                prio_counts[t.priority] = prio_counts.get(t.priority, 0) + 1

        upcoming_list = [
            t for t in tasks if t.status == "Ongoing" and t.due_date
        ]
        upcoming_list.sort(key=lambda t: parse_datetime(t.due_date) or datetime.max)

        deleted_count = len(self.list_tasks(only_deleted=True))

        return {
            "total": total,
            "completed": completed,
            "ongoing": ongoing,
            "overdue": overdue,
            "today": today_tasks,
            "completed_today": completed_today,
            "high_priority_ongoing": high_priority_ongoing,
            "completion_pct": completion_pct,
            "weekly_completions": weekly,
            "category_breakdown": cat_counts,
            "priority_distribution": prio_counts,
            "upcoming_deadlines": upcoming_list[:6],
            "deleted_count": deleted_count,
        }

    def get_due_notification_candidates(self, within_minutes: int = 120):
        """Return (approaching_tasks, overdue_tasks) for offline desktop notifications."""
        tasks = self.list_tasks(filter_mode="Ongoing")
        now = datetime.now()
        horizon = now + timedelta(minutes=within_minutes)
        approaching: List[Task] = []
        overdue_list: List[Task] = []
        for t in tasks:
            if not t.due_date:
                continue
            dt = parse_datetime(t.due_date)
            if not dt:
                continue
            if dt < now:
                overdue_list.append(t)
            elif dt <= horizon:
                approaching.append(t)
        return approaching, overdue_list

    def export_tasks_csv(self, file_path: Path, include_deleted: bool = True) -> int:
        tasks = self.list_tasks(include_deleted=include_deleted, sort_by="Newest First")
        headers = [
            "id",
            "display_id",
            "title",
            "description",
            "category",
            "priority",
            "status",
            "due_date",
            "created_at",
            "updated_at",
            "completed_at",
            "is_deleted",
            "deleted_at",
        ]
        return export_rows_to_csv(file_path, headers, [t.to_dict() for t in tasks])
