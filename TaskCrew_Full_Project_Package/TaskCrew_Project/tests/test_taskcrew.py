"""
Comprehensive Automated Test Suite for TASK CREW.
Tests database initialization, Exam Preparation default category & legacy migration,
task CRUD, all 9 activity history events, category management, filters, dashboard stats,
logo persistence (PNG/JPG/SVG), backup & restore, CSV export, PySide6 GUI controller &
widget tick controls, and password-protected history wipe & organization reset.
"""

from __future__ import annotations

import csv
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from activity_history import ActivityHistoryManager
from app_controller import AppController
from database import DEFAULT_CATEGORIES, DatabaseManager
from logo_manager import LogoManager
from task_card import TaskCard
from task_manager import (
    ACTIVITY_CATEGORY_CHANGED,
    ACTIVITY_COMPLETED,
    ACTIVITY_CREATED,
    ACTIVITY_DEADLINE_CHANGED,
    ACTIVITY_DELETED,
    ACTIVITY_EDITED,
    ACTIVITY_PRIORITY_CHANGED,
    ACTIVITY_REOPENED,
    ACTIVITY_RESTORED,
    TaskManager,
)
from utils import DATE_TIME_SHORT_FMT


class TaskCrewTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.qapp = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["TASKCREW_DATA_DIR"] = self._tmp.name
        self.db = DatabaseManager()
        self.tm = TaskManager(self.db)
        self.hm = ActivityHistoryManager(self.db)
        self.lm = LogoManager(self.db)

    def tearDown(self) -> None:
        os.environ.pop("TASKCREW_DATA_DIR", None)
        self._tmp.cleanup()


class TestDatabaseAndTaskLifecycle(TaskCrewTestBase):
    def test_first_launch_initialization_and_sample_tasks(self) -> None:
        cats = self.tm.get_category_names()
        for default_name, _ in DEFAULT_CATEGORIES:
            self.assertIn(default_name, cats)
        self.assertIn("Exam Preparation", cats)
        self.assertNotIn("Government Exam Preparation", cats)

        # Verify legacy category migration works on existing DB rows
        with self.db.transaction() as conn:
            conn.execute("UPDATE categories SET name = 'Government Exam Preparation' WHERE name = 'Exam Preparation'")
            conn.execute("UPDATE tasks SET category = 'Government Exam Preparation' WHERE category = 'Exam Preparation'")
        self.db.initialize()
        cats_after = self.tm.get_category_names()
        self.assertIn("Exam Preparation", cats_after)
        self.assertNotIn("Government Exam Preparation", cats_after)

        tasks = self.tm.list_tasks()
        self.assertGreaterEqual(len(tasks), 5)
        history = self.hm.list_history()
        self.assertGreaterEqual(len(history), 5)

        removed = self.db.remove_sample_tasks()
        self.assertGreaterEqual(removed, 5)
        self.assertEqual(len(self.tm.list_tasks()), 0)
        self.assertGreater(len(self.hm.list_history(event_filter="Deleted")), 0)

    def test_full_crud_and_all_nine_activity_events(self) -> None:
        self.db.remove_sample_tasks()
        due_1 = (datetime.now() + timedelta(days=1)).strftime(DATE_TIME_SHORT_FMT)
        due_2 = (datetime.now() + timedelta(days=3)).strftime(DATE_TIME_SHORT_FMT)

        task = self.tm.add_task(
            title="Study SQLite Internals",
            description="Read WAL docs",
            category="College",
            priority="Medium",
            due_date=due_1,
        )
        self.assertEqual(task.status, "Ongoing")
        self.assertTrue(task.display_id.startswith("TC-"))

        updated = self.tm.update_task(
            task_id=task.id,
            title="Study SQLite Transactions & WAL",
            description="Updated description",
            category="Projects",
            priority="High",
            due_date=due_2,
        )
        self.assertEqual(updated.title, "Study SQLite Transactions & WAL")
        self.assertEqual(updated.priority, "High")
        self.assertEqual(updated.category, "Projects")

        completed = self.tm.complete_task(task.id)
        self.assertEqual(completed.status, "Completed")
        self.assertIsNotNone(completed.completed_at)

        reopened = self.tm.reopen_task(task.id)
        self.assertEqual(reopened.status, "Ongoing")
        self.assertIsNone(reopened.completed_at)

        deleted = self.tm.delete_task(task.id)
        self.assertTrue(deleted.is_deleted)
        self.assertEqual(len(self.tm.list_tasks()), 0)
        self.assertEqual(len(self.tm.list_tasks(only_deleted=True)), 1)

        restored = self.tm.restore_task(task.id)
        self.assertFalse(restored.is_deleted)
        self.assertEqual(len(self.tm.list_tasks()), 1)

        events = [r.activity_type for r in self.hm.list_history(task_id=task.id)]
        expected = {
            ACTIVITY_CREATED,
            ACTIVITY_EDITED,
            ACTIVITY_PRIORITY_CHANGED,
            ACTIVITY_DEADLINE_CHANGED,
            ACTIVITY_CATEGORY_CHANGED,
            ACTIVITY_COMPLETED,
            ACTIVITY_REOPENED,
            ACTIVITY_DELETED,
            ACTIVITY_RESTORED,
        }
        self.assertTrue(expected.issubset(set(events)), f"Missing events: {expected - set(events)}")

        for rec in self.hm.list_history(task_id=task.id):
            self.assertTrue(bool(rec.timestamp))

    def test_categories_crud(self) -> None:
        custom = self.tm.create_category("Research")
        self.assertFalse(custom.is_default)
        t = self.tm.add_task("Read Papers", category="Research")

        renamed = self.tm.rename_category(custom.id, "AI Research")
        self.assertEqual(renamed.name, "AI Research")
        self.assertEqual(self.tm.get_task(t.id).category, "AI Research")

        self.tm.delete_category(custom.id)
        self.assertEqual(self.tm.get_task(t.id).category, "Other")

        default_cat = next(c for c in self.tm.list_categories() if c.is_default)
        with self.assertRaises(ValueError):
            self.tm.delete_category(default_cat.id)

    def test_filters_and_dashboard_stats(self) -> None:
        self.db.remove_sample_tasks()
        now = datetime.now()
        today_due = (now + timedelta(minutes=30)).strftime(DATE_TIME_SHORT_FMT)
        overdue_due = (now - timedelta(days=2)).strftime(DATE_TIME_SHORT_FMT)
        future_due = (now + timedelta(days=4)).strftime(DATE_TIME_SHORT_FMT)

        self.tm.add_task("Due Today High", category="Work", priority="High", due_date=today_due)
        self.tm.add_task("Overdue Task", category="Work", priority="Low", due_date=overdue_due)
        t3 = self.tm.add_task("Future Task", category="Personal", priority="Medium", due_date=future_due)
        self.tm.complete_task(t3.id)

        self.assertEqual(len(self.tm.list_tasks("All Tasks")), 3)
        self.assertEqual(len(self.tm.list_tasks("Ongoing")), 2)
        self.assertEqual(len(self.tm.list_tasks("Completed")), 1)
        self.assertEqual(len(self.tm.list_tasks("Overdue")), 1)
        self.assertEqual(len(self.tm.list_tasks("High Priority")), 1)
        self.assertEqual(len(self.tm.list_tasks("Upcoming")), 1)
        self.assertEqual(len(self.tm.list_tasks("All Tasks", search_text="Overdue")), 1)

        stats = self.tm.get_dashboard_stats()
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["completed"], 1)
        self.assertEqual(stats["ongoing"], 2)
        self.assertEqual(stats["overdue"], 1)
        self.assertAlmostEqual(stats["completion_pct"], 33.3, places=1)
        self.assertEqual(len(stats["weekly_completions"]), 7)


class TestLogoBackupAndExport(TaskCrewTestBase):
    def test_logo_upload_resize_and_restart_persistence(self) -> None:
        default_pix = self.lm.get_pixmap(36)
        self.assertFalse(default_pix.isNull())

        tmp_dir = Path(self._tmp.name)
        png_src = tmp_dir / "sample_logo.png"
        Image.new("RGBA", (128, 128), (37, 99, 235, 255)).save(png_src)
        ok, _, saved_png = self.lm.upload_logo(png_src)
        self.assertTrue(ok)
        self.assertTrue(saved_png.exists())

        jpg_src = tmp_dir / "sample_logo.jpg"
        Image.new("RGB", (100, 100), (16, 185, 129)).save(jpg_src)
        ok, _, saved_jpg = self.lm.upload_logo(jpg_src)
        self.assertTrue(ok)
        self.assertTrue(saved_jpg.exists())
        self.assertFalse(saved_png.exists())

        svg_src = tmp_dir / "sample_logo.svg"
        svg_src.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="28" fill="#3B82F6"/></svg>',
            encoding="utf-8",
        )
        ok, _, saved_svg = self.lm.upload_logo(svg_src)
        self.assertTrue(ok)
        self.lm.set_logo_size(48)

        db2 = DatabaseManager()
        lm2 = LogoManager(db2)
        self.assertEqual(lm2.get_logo_size(), 48)
        self.assertEqual(lm2.get_active_logo_path(), saved_svg)
        self.assertFalse(lm2.get_pixmap(48).isNull())

    def test_backup_restore_and_csv_export(self) -> None:
        self.db.remove_sample_tasks()
        kept = self.tm.add_task("Important Persistent Task", priority="High")
        backup_file = Path(self._tmp.name) / "manual_backup.db"
        self.db.create_backup(backup_file)
        self.assertTrue(backup_file.exists())

        self.tm.delete_task(kept.id)
        self.tm.add_task("Temporary Post-Backup Task")
        self.assertEqual(len(self.tm.list_tasks()), 1)

        ok, _ = self.db.restore_backup(backup_file)
        self.assertTrue(ok)
        tasks_after = self.tm.list_tasks()
        self.assertEqual(len(tasks_after), 1)
        self.assertEqual(tasks_after[0].title, "Important Persistent Task")

        tasks_csv = Path(self._tmp.name) / "tasks.csv"
        hist_csv = Path(self._tmp.name) / "history.csv"
        self.assertEqual(self.tm.export_tasks_csv(tasks_csv), 1)
        self.assertGreaterEqual(self.hm.export_history_csv(hist_csv), 1)

        with tasks_csv.open("r", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
            self.assertEqual(rows[0]["title"], "Important Persistent Task")


class TestGUIControllerAndWindows(TaskCrewTestBase):
    def test_controller_modes_aot_compact_and_theme(self) -> None:
        controller = AppController(self.qapp, db=self.db)
        try:
            controller.start()
            self.assertTrue(controller.widget_window.isVisible())
            self.assertFalse(controller.full_window.isVisible())

            self.assertTrue(
                bool(controller.widget_window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
            )
            controller.set_always_on_top(False)
            self.assertFalse(
                bool(controller.widget_window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
            )
            controller.set_always_on_top(True)

            controller.widget_window.toggle_compact_mode()
            self.assertTrue(controller.widget_window.logo_label.isVisible())
            self.assertTrue(controller.widget_window.compact_task_bar.isVisible())
            if controller.widget_window.compact_tick_btn.isVisible():
                top_id = controller.widget_window._compact_top_task_id
                controller.widget_window.compact_tick_btn.click()
                self.assertEqual(self.tm.get_task(top_id).status, "Completed")
            controller.widget_window.toggle_compact_mode()

            before_count = len(self.tm.list_tasks())
            controller.quick_add_task("GUI Test Task")
            tasks = self.tm.list_tasks()
            self.assertEqual(len(tasks), before_count + 1)
            new_task = next(t for t in tasks if t.title == "GUI Test Task")
            widget_cards = controller.widget_window.findChildren(TaskCard)
            target_card = next(c for c in widget_cards if c.task.id == new_task.id)
            target_card.tick_btn.click()
            self.assertEqual(self.tm.get_task(new_task.id).status, "Completed")

            controller.show_full_mode()
            self.assertTrue(controller.full_window.isVisible())
            self.assertFalse(controller.widget_window.isVisible())

            for page in (
                "dashboard",
                "my_tasks",
                "ongoing",
                "completed",
                "history",
                "deleted",
                "statistics",
                "settings",
            ):
                controller.full_window.navigate_to(page)

            # Verify "Designed & Developed by Ayush" credit is visible in both modes & settings
            from PySide6.QtWidgets import QLabel
            from utils import APP_CREDIT
            self.assertTrue(
                any(lbl.text() == APP_CREDIT and lbl.isVisible() for lbl in controller.full_window.findChildren(QLabel))
            )
            self.assertIn(APP_CREDIT, controller.full_window.settings_page.info_label.text())

            controller._on_theme_changed("light")
            self.assertEqual(controller.get_theme(), "light")
            controller._on_theme_changed("dark")
            self.assertEqual(controller.get_theme(), "dark")

            controller.show_widget_mode()
            self.assertTrue(controller.widget_window.isVisible())
            self.assertTrue(
                any(lbl.text() == APP_CREDIT and lbl.isVisible() for lbl in controller.widget_window.findChildren(QLabel))
            )

            controller.db.save_and_checkpoint()
            db_check = DatabaseManager()
            tm_check = TaskManager(db_check)
            self.assertTrue(any(t.title == "GUI Test Task" for t in tm_check.list_tasks()))
        finally:
            controller._bg_timer.stop()
            controller.tray_manager.hide()
            controller.widget_window.close()
            controller.full_window.close()
            controller.widget_window.deleteLater()
            controller.full_window.deleteLater()


class TestSecurityHistoryWipeAndOrgReset(TaskCrewTestBase):
    def test_default_passwords_are_hashed_and_changeable(self) -> None:
        self.assertTrue(self.db.verify_history_password("beml12345"))
        self.assertFalse(self.db.verify_history_password("wrong"))
        self.assertTrue(self.db.verify_master_password("beml54321"))
        self.assertFalse(self.db.verify_master_password("beml12345"))

        raw_hist = self.db.get_setting("history_delete_password_hash")
        raw_master = self.db.get_setting("master_reset_password_hash")
        self.assertTrue(raw_hist.startswith("pbkdf2_sha256$"))
        self.assertNotIn("beml12345", raw_hist)
        self.assertTrue(raw_master.startswith("pbkdf2_sha256$"))
        self.assertNotIn("beml54321", raw_master)

        ok, _ = self.db.change_history_password("wrong", "newpass99")
        self.assertFalse(ok)
        ok, _ = self.db.change_history_password("beml12345", "12")
        self.assertFalse(ok)
        ok, _ = self.db.change_history_password("beml12345", "histNew#2026")
        self.assertTrue(ok)
        self.assertFalse(self.db.verify_history_password("beml12345"))
        self.assertTrue(self.db.verify_history_password("histNew#2026"))

        ok, _ = self.db.change_master_password("beml54321", "orgMaster#2026")
        self.assertTrue(ok)
        db2 = DatabaseManager()
        self.assertTrue(db2.verify_history_password("histNew#2026"))
        self.assertTrue(db2.verify_master_password("orgMaster#2026"))

    def test_delete_activity_history_keeps_tasks_intact(self) -> None:
        t = self.tm.add_task("Keep This Task Active")
        self.assertGreater(len(self.hm.list_history()), 0)

        deleted_count = self.db.delete_all_activity_history()
        self.assertGreater(deleted_count, 0)
        self.assertEqual(len(self.hm.list_history()), 0)
        self.assertIsNotNone(self.tm.get_task(t.id))

    def test_organization_reset_gives_fresh_project_without_demo_data(self) -> None:
        self.tm.create_category("Client Demo")
        self.tm.add_task("Temp User Task", category="Client Demo")
        tmp_png = Path(self._tmp.name) / "temp_logo.png"
        Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(tmp_png)
        ok, _, saved_logo = self.lm.upload_logo(tmp_png)
        self.assertTrue(ok)
        self.assertTrue(saved_logo.exists())
        backup_file = self.db.create_backup()
        self.assertTrue(backup_file.exists())

        summary = self.db.reset_all_data_for_organization(
            clear_logo=True,
            clear_backups=True,
            reset_preferences=True,
            reset_passwords=False,
        )
        self.assertGreater(summary["tasks_deleted"], 0)
        self.assertGreater(summary["history_deleted"], 0)
        self.assertEqual(summary["custom_categories_deleted"], 1)
        self.assertGreaterEqual(summary["backups_removed"], 1)
        self.assertFalse(saved_logo.exists())
        self.assertFalse(self.lm.has_custom_logo())

        db_fresh = DatabaseManager()
        tm_fresh = TaskManager(db_fresh)
        hm_fresh = ActivityHistoryManager(db_fresh)
        self.assertEqual(len(tm_fresh.list_tasks(include_deleted=True)), 0)
        self.assertEqual(len(hm_fresh.list_history()), 0)
        self.assertEqual(len(tm_fresh.list_categories()), len(DEFAULT_CATEGORIES))

        first_org_task = tm_fresh.add_task("Organization First Task")
        self.assertEqual(first_org_task.id, 1)
        self.assertEqual(first_org_task.display_id, "TC-0001")


if __name__ == "__main__":
    unittest.main(verbosity=2)
