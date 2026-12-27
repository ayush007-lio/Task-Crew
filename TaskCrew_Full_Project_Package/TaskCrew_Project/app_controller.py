"""
Application Controller for TASK CREW.
Coordinates Floating Widget Mode, Full Application Mode, System Tray,
keyboard shortcuts, theme updates, offline reminders, auto-backups,
Stop & Save lifecycle, and password-protected wipes.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QWidget

from activity_history import ActivityHistoryManager
from dashboard import FullApplicationWindow
from database import DatabaseManager
from dialogs import (
    CategoryManagerDialog,
    CloseActionDialog,
    OrganizationResetDialog,
    PasswordPromptDialog,
    ShortcutsDialog,
    StopProjectDialog,
    TaskDialog,
)
from floating_widget import FloatingWidgetWindow
from logo_manager import LogoManager
from styles import build_stylesheet
from system_tray import SystemTrayManager
from task_manager import TaskManager
from utils import today_date


class AppController(QObject):
    """Central coordinator tying database, managers, UI modes, tray, and timers together."""

    def __init__(self, app: QApplication, db: Optional[DatabaseManager] = None) -> None:
        super().__init__(app)
        self.app = app
        self.db = db or DatabaseManager()
        self.task_manager = TaskManager(self.db)
        self.history_manager = ActivityHistoryManager(self.db)
        self.logo_manager = LogoManager(self.db)

        self._active_mode: str = self.db.get_setting("last_display_mode", "widget")
        if self._active_mode not in ("widget", "full"):
            self._active_mode = "widget"

        self._notified_approaching_ids: set[int] = set()
        self._overdue_notified_session = False

        self.apply_theme(self.get_theme())
        self.app.setWindowIcon(self.logo_manager.get_app_icon())

        self.tray_manager = SystemTrayManager(self.logo_manager)
        self.widget_window = FloatingWidgetWindow(
            self.db, self.task_manager, self.logo_manager, self.get_theme
        )
        self.full_window = FullApplicationWindow(
            self.db,
            self.task_manager,
            self.history_manager,
            self.logo_manager,
            self.get_theme,
        )

        self._connect_signals()
        self._install_shortcuts(self.widget_window)
        self._install_shortcuts(self.full_window)
        self._sync_aot_state()

        self._bg_timer = QTimer(self)
        self._bg_timer.setInterval(60_000)
        self._bg_timer.timeout.connect(self._on_periodic_tick)
        self._bg_timer.start()

        QTimer.singleShot(3000, self._on_periodic_tick)

    def get_theme(self) -> str:
        return self.db.get_setting("theme", "dark").lower()

    def apply_theme(self, theme: str) -> None:
        self.app.setStyleSheet(build_stylesheet(theme))

    def _connect_signals(self) -> None:
        w = self.widget_window
        w.maximize_requested.connect(self.show_full_mode)
        w.hide_to_tray_requested.connect(self.hide_to_tray)
        w.close_requested.connect(self.handle_close_request)
        w.quick_add_requested.connect(self.quick_add_task)
        w.full_add_requested.connect(lambda: self.open_add_task_dialog(self.widget_window))
        w.complete_task_requested.connect(self.complete_task)
        w.reopen_task_requested.connect(self.reopen_task)
        w.edit_task_requested.connect(lambda tid: self.open_edit_task_dialog(tid, self.widget_window))
        w.delete_task_requested.connect(lambda tid: self.delete_task(tid, self.widget_window))
        w.always_on_top_toggled.connect(self.set_always_on_top)
        w.stop_project_requested.connect(lambda: self.stop_and_save_project(confirm=True))

        f = self.full_window
        f.switch_to_widget_requested.connect(self.show_widget_mode)
        f.close_requested.connect(self.handle_close_request)
        f.add_task_requested.connect(lambda: self.open_add_task_dialog(self.full_window))
        f.edit_task_requested.connect(lambda tid: self.open_edit_task_dialog(tid, self.full_window))
        f.complete_task_requested.connect(self.complete_task)
        f.reopen_task_requested.connect(self.reopen_task)
        f.delete_task_requested.connect(lambda tid: self.delete_task(tid, self.full_window))
        f.restore_task_requested.connect(self.restore_task)
        f.manage_categories_requested.connect(self.open_manage_categories)
        f.show_shortcuts_requested.connect(self.open_shortcuts_dialog)
        f.theme_changed.connect(self._on_theme_changed)
        f.logo_changed.connect(self._on_logo_changed)
        f.widget_settings_changed.connect(self._on_widget_settings_changed)
        f.always_on_top_changed.connect(self.set_always_on_top)
        f.data_restored.connect(self._on_data_restored)
        f.tasks_changed.connect(self.refresh_all_views)
        f.stop_project_requested.connect(lambda: self.stop_and_save_project(confirm=True))
        f.delete_history_requested.connect(self.delete_activity_history_flow)
        f.organization_reset_requested.connect(self.organization_reset_flow)

        t = self.tray_manager
        t.restore_requested.connect(self.restore_from_tray)
        t.show_widget_requested.connect(self.show_widget_mode)
        t.show_full_app_requested.connect(self.show_full_mode)
        t.add_task_requested.connect(lambda: self.open_add_task_dialog(self.active_window()))
        t.toggle_always_on_top_requested.connect(self.toggle_always_on_top)
        t.exit_requested.connect(lambda: self.stop_and_save_project(confirm=False))

    def _install_shortcuts(self, target: QWidget) -> None:
        QShortcut(QKeySequence("Ctrl+N"), target, activated=lambda: self.open_add_task_dialog(target))
        QShortcut(QKeySequence("Ctrl+F"), target, activated=lambda: self._focus_search(target))
        QShortcut(QKeySequence("Ctrl+M"), target, activated=self.toggle_display_mode)
        QShortcut(QKeySequence("Ctrl+T"), target, activated=self.toggle_always_on_top)
        QShortcut(QKeySequence("Ctrl+B"), target, activated=self._quick_backup)
        QShortcut(QKeySequence("F1"), target, activated=self.open_shortcuts_dialog)

    def _focus_search(self, target: QWidget) -> None:
        if target is self.widget_window:
            self.widget_window.search_input.setFocus()
        else:
            self.full_window.focus_search()

    def _quick_backup(self) -> None:
        try:
            saved = self.db.create_backup()
            self.full_window.settings_page.load_from_settings()
            self.tray_manager.show_notification(
                "Task Crew Backup Saved",
                f"Local database backup saved to {saved.name}",
            )
        except Exception as exc:
            QMessageBox.warning(self.active_window(), "Backup Failed", str(exc))

    def active_window(self) -> QWidget:
        if self.full_window.isVisible():
            return self.full_window
        return self.widget_window

    def start(self) -> None:
        self.tray_manager.show()
        if self._active_mode == "full":
            self.show_full_mode()
        else:
            self.show_widget_mode()

    def show_widget_mode(self) -> None:
        self._active_mode = "widget"
        self.db.set_setting("last_display_mode", "widget")
        self.full_window.hide()
        self.widget_window.refresh()
        self.widget_window.show()
        self.widget_window.raise_()
        self.widget_window.activateWindow()

    def show_full_mode(self) -> None:
        self._active_mode = "full"
        self.db.set_setting("last_display_mode", "full")
        self.widget_window.save_geometry_to_settings()
        self.widget_window.hide()
        self.full_window.refresh_all()
        self.full_window.showMaximized()
        self.full_window.raise_()
        self.full_window.activateWindow()

    def toggle_display_mode(self) -> None:
        if self.full_window.isVisible():
            self.show_widget_mode()
        else:
            self.show_full_mode()

    def hide_to_tray(self) -> None:
        if self.widget_window.isVisible():
            self.widget_window.save_geometry_to_settings()
            self.widget_window.hide()
        if self.full_window.isVisible():
            self.full_window.hide()
        self.tray_manager.show_notification(
            "Task Crew Running in Tray",
            "Double-click the Task Crew tray icon anytime to restore.",
        )

    def restore_from_tray(self) -> None:
        if self._active_mode == "full":
            self.show_full_mode()
        else:
            self.show_widget_mode()

    def handle_close_request(self) -> None:
        action = self.db.get_setting("close_action", "ask")
        if action == "tray":
            self.hide_to_tray()
            return
        if action == "exit":
            self.exit_application()
            return

        dlg = CloseActionDialog(self.active_window())
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        if dlg.choice == CloseActionDialog.RESULT_TRAY:
            if dlg.remember_check.isChecked():
                self.db.set_setting("close_action", "tray")
                self.full_window.settings_page.load_from_settings()
            self.hide_to_tray()
        elif dlg.choice == CloseActionDialog.RESULT_EXIT:
            if dlg.remember_check.isChecked():
                self.db.set_setting("close_action", "exit")
            self.exit_application()

    def stop_and_save_project(self, confirm: bool = True) -> None:
        """Save all pending state, checkpoint SQLite to disk, and stop Task Crew cleanly."""
        if confirm:
            dlg = StopProjectDialog(self.active_window())
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
        self.exit_application()

    def exit_application(self) -> None:
        self._bg_timer.stop()
        self.widget_window.save_geometry_to_settings()
        self.db.set_setting("last_display_mode", self._active_mode)
        self.db.save_and_checkpoint()
        self.tray_manager.hide()
        self.app.quit()

    def delete_activity_history_flow(self) -> None:
        """Password-protected flow to permanently delete activity history."""
        dlg = PasswordPromptDialog(
            title="Delete Activity History",
            heading="Activity History Deletion Protected",
            message=(
                "Enter the Activity History deletion password to permanently clear all "
                "activity history records. Active tasks will NOT be affected."
            ),
            verify_fn=self.db.verify_history_password,
            confirm_text="Delete History",
            danger=True,
            parent=self.active_window(),
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        removed = self.db.delete_all_activity_history()
        self.refresh_all_views()
        QMessageBox.information(
            self.active_window(),
            "Activity History Deleted",
            f"Permanently deleted {removed} activity history record(s).",
        )

    def organization_reset_flow(self) -> None:
        """Password-protected master reset to deliver a fresh project with zero demo/personal data."""
        dlg = OrganizationResetDialog(
            verify_fn=self.db.verify_master_password,
            parent=self.active_window(),
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        opts = dlg.get_options()
        summary = self.db.reset_all_data_for_organization(**opts)
        self._on_data_restored()
        QMessageBox.information(
            self.active_window(),
            "Fresh Project Ready",
            f"Organization reset complete!\n\n"
            f"• Tasks & demo data deleted: {summary['tasks_deleted']}\n"
            f"• Activity history records deleted: {summary['history_deleted']}\n"
            f"• Custom categories removed: {summary['custom_categories_deleted']}\n"
            f"• Local backup snapshots removed: {summary['backups_removed']}\n\n"
            "Task IDs are reset to TC-0001 and sample demo tasks will not re-appear.",
        )

    def quick_add_task(self, title: str) -> None:
        try:
            self.task_manager.add_task(title=title)
            self.refresh_all_views()
        except ValueError as exc:
            QMessageBox.warning(self.widget_window, "Invalid Task", str(exc))

    def open_add_task_dialog(self, parent: Optional[QWidget] = None) -> None:
        settings = self.db.get_all_settings()
        dlg = TaskDialog(
            self.task_manager,
            task=None,
            default_category=settings.get("default_category", "Personal"),
            default_priority=settings.get("default_priority", "Medium"),
            parent=parent or self.active_window(),
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            vals = dlg.get_values()
            self.task_manager.add_task(**vals)
            self.refresh_all_views()

    def open_edit_task_dialog(self, task_id: int, parent: Optional[QWidget] = None) -> None:
        task = self.task_manager.get_task(task_id)
        if not task:
            return
        dlg = TaskDialog(self.task_manager, task=task, parent=parent or self.active_window())
        if dlg.exec() == QDialog.DialogCode.Accepted:
            vals = dlg.get_values()
            self.task_manager.update_task(task_id=task_id, **vals)
            self.refresh_all_views()

    def complete_task(self, task_id: int) -> None:
        self.task_manager.complete_task(task_id)
        self.refresh_all_views()

    def reopen_task(self, task_id: int) -> None:
        self.task_manager.reopen_task(task_id)
        self.refresh_all_views()

    def delete_task(self, task_id: int, parent: Optional[QWidget] = None) -> None:
        task = self.task_manager.get_task(task_id)
        if not task:
            return
        reply = QMessageBox.question(
            parent or self.active_window(),
            "Confirm Delete Task",
            f"Delete '{task.title}'?\n\n"
            "It will be removed from active task lists, while its permanent activity history "
            "remains preserved and you can restore it anytime from Deleted Tasks or History.",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.task_manager.delete_task(task_id)
        self.refresh_all_views()

    def restore_task(self, task_id: int) -> None:
        self.task_manager.restore_task(task_id)
        self.refresh_all_views()

    def open_manage_categories(self) -> None:
        dlg = CategoryManagerDialog(self.task_manager, parent=self.full_window)
        dlg.exec()
        if dlg.changed:
            self.refresh_all_views()

    def open_shortcuts_dialog(self) -> None:
        dlg = ShortcutsDialog(parent=self.active_window())
        dlg.exec()

    def _sync_aot_state(self) -> None:
        aot = self.db.get_setting("always_on_top", "1") == "1"
        self.tray_manager.set_always_on_top_checked(aot)

    def set_always_on_top(self, enabled: bool) -> None:
        self.widget_window.set_always_on_top(enabled)
        self.tray_manager.set_always_on_top_checked(enabled)
        self.full_window.settings_page.load_from_settings()

    def toggle_always_on_top(self) -> None:
        current = self.db.get_setting("always_on_top", "1") == "1"
        self.set_always_on_top(not current)

    def _on_theme_changed(self, theme: str) -> None:
        self.db.set_setting("theme", theme)
        self.apply_theme(theme)
        self.refresh_all_views()

    def _on_logo_changed(self) -> None:
        icon = self.logo_manager.get_app_icon()
        self.app.setWindowIcon(icon)
        self.tray_manager.refresh_icon()
        self.widget_window.refresh_logo()
        self.full_window.refresh_logo()

    def _on_widget_settings_changed(self) -> None:
        pos = self.db.get_setting("widget_position", "right")
        if pos in ("left", "right"):
            self.widget_window.dock_to_side(pos)
        self.widget_window.apply_opacity_from_settings()

    def _on_data_restored(self) -> None:
        self.apply_theme(self.get_theme())
        self._on_logo_changed()
        self._sync_aot_state()
        self.widget_window.set_always_on_top(self.db.get_setting("always_on_top", "1") == "1")
        self.widget_window.restore_geometry_from_settings()
        self.refresh_all_views()

    def refresh_all_views(self) -> None:
        self.widget_window.refresh()
        self.full_window.refresh_all()

    def _on_periodic_tick(self) -> None:
        try:
            self.db.maybe_run_auto_backup()
        except Exception:
            pass

        settings = self.db.get_all_settings()
        approaching, overdue = self.task_manager.get_due_notification_candidates(within_minutes=120)

        if settings.get("notify_deadlines", "1") == "1":
            new_approaching = [t for t in approaching if t.id not in self._notified_approaching_ids]
            if new_approaching:
                for t in new_approaching:
                    self._notified_approaching_ids.add(t.id)
                if len(new_approaching) == 1:
                    t = new_approaching[0]
                    self.tray_manager.show_notification(
                        "Upcoming Deadline",
                        f"'{t.title}' is due soon ({t.due_date}).",
                    )
                else:
                    self.tray_manager.show_notification(
                        "Upcoming Deadlines",
                        f"You have {len(new_approaching)} tasks due within 2 hours.",
                    )

        if settings.get("notify_overdue", "1") == "1" and overdue and not self._overdue_notified_session:
            self._overdue_notified_session = True
            self.tray_manager.show_notification(
                "Overdue Task Warning",
                f"You have {len(overdue)} overdue task(s) needing attention.",
                warning=True,
            )

        if settings.get("notify_daily", "1") == "1":
            today_str = today_date().isoformat()
            if settings.get("last_daily_reminder_date") != today_str:
                stats = self.task_manager.get_dashboard_stats()
                self.db.set_setting("last_daily_reminder_date", today_str)
                if stats["ongoing"] > 0:
                    self.tray_manager.show_notification(
                        "Daily Task Crew Summary",
                        f"{stats['ongoing']} ongoing tasks • {stats['today']} due today • {stats['overdue']} overdue.",
                    )
