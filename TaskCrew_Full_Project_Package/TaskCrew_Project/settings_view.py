"""
Settings Page for TASK CREW Full Application Mode.
Covers Personal Logo upload/resize/reset, Theme, Floating Widget Position & Opacity,
Always on Top, Start with Windows, Close Action, Default Priority & Category,
Offline Reminders, Automatic & Manual Backup/Restore, CSV Exports,
Project Stop & Save, Security Password Management, Organization Reset, and App Info.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from activity_history import ActivityHistoryManager
from database import DatabaseManager
from dialogs import ChangePasswordDialog
from logo_manager import LogoManager
from task_manager import VALID_PRIORITIES, TaskManager
from utils import (
    APP_CREDIT,
    APP_DISPLAY_NAME,
    APP_VERSION,
    get_app_data_dir,
    get_db_path,
    get_default_backup_dir,
    get_default_export_dir,
    is_windows_startup_enabled,
    set_windows_startup,
)


class SettingsView(QWidget):
    """Comprehensive offline settings view."""

    theme_changed = Signal(str)
    logo_changed = Signal()
    widget_settings_changed = Signal()
    always_on_top_changed = Signal(bool)
    data_restored = Signal()
    tasks_changed = Signal()
    stop_project_requested = Signal()
    delete_history_requested = Signal()
    organization_reset_requested = Signal()

    def __init__(
        self,
        db: DatabaseManager,
        task_manager: TaskManager,
        history_manager: ActivityHistoryManager,
        logo_manager: LogoManager,
        get_theme: Callable[[], str],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.task_manager = task_manager
        self.history_manager = history_manager
        self.logo_manager = logo_manager
        self.get_theme = get_theme
        self._loading = False
        self._build_ui()
        self.load_from_settings()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        header = QLabel("Settings & Preferences")
        header.setObjectName("TitleLarge")
        sub = QLabel("Configure personal branding, floating widget, offline storage, backups, and Windows integration.")
        sub.setObjectName("MutedText")
        outer.addWidget(header)
        outer.addWidget(sub)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        self.main_layout = QVBoxLayout(container)
        self.main_layout.setContentsMargins(0, 4, 8, 16)
        self.main_layout.setSpacing(14)

        logo_group = self._create_group("Personal Logo System")
        logo_row = QHBoxLayout()
        logo_row.setSpacing(14)
        self.logo_preview = QLabel()
        self.logo_preview.setFixedSize(72, 72)
        self.logo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_preview.setStyleSheet("border: 1px dashed #64748B; border-radius: 12px;")
        logo_row.addWidget(self.logo_preview)

        logo_controls = QVBoxLayout()
        logo_controls.setSpacing(8)
        btn_row = QHBoxLayout()
        upload_btn = QPushButton("Upload / Change Logo")
        upload_btn.setObjectName("PrimaryButton")
        upload_btn.clicked.connect(self._upload_logo)
        reset_logo_btn = QPushButton("Reset Default")
        reset_logo_btn.clicked.connect(self._reset_logo)
        btn_row.addWidget(upload_btn)
        btn_row.addWidget(reset_logo_btn)
        btn_row.addStretch()
        logo_controls.addLayout(btn_row)

        size_row = QHBoxLayout()
        size_row.addWidget(QLabel("Logo Size (px):"))
        self.logo_size_slider = QSlider(Qt.Orientation.Horizontal)
        self.logo_size_slider.setRange(24, 64)
        self.logo_size_slider.valueChanged.connect(self._on_logo_size_changed)
        self.logo_size_val = QLabel("36 px")
        size_row.addWidget(self.logo_size_slider, 1)
        size_row.addWidget(self.logo_size_val)
        logo_controls.addLayout(size_row)

        logo_hint = QLabel("Supports PNG, JPG, JPEG, SVG. Stored permanently in local application assets.")
        logo_hint.setObjectName("SubtleText")
        logo_controls.addWidget(logo_hint)
        logo_row.addLayout(logo_controls, 1)
        logo_group.layout().addLayout(logo_row)
        self.main_layout.addWidget(logo_group)

        ui_group = self._create_group("Appearance & Floating Widget")
        ui_form = QFormLayout()
        ui_form.setSpacing(10)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"])
        self.theme_combo.currentTextChanged.connect(self._on_theme_changed)
        ui_form.addRow("Theme:", self.theme_combo)

        self.widget_pos_combo = QComboBox()
        self.widget_pos_combo.addItems(["Right Side", "Left Side", "Remember Last Custom Position"])
        self.widget_pos_combo.currentIndexChanged.connect(self._on_widget_pos_changed)
        ui_form.addRow("Floating Widget Position:", self.widget_pos_combo)

        op_row = QHBoxLayout()
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(60, 100)
        self.opacity_slider.valueChanged.connect(self._on_opacity_changed)
        self.opacity_val = QLabel("96%")
        op_row.addWidget(self.opacity_slider, 1)
        op_row.addWidget(self.opacity_val)
        ui_form.addRow("Widget Opacity:", op_row)

        self.aot_check = QCheckBox("Keep floating widget Always on Top of other windows")
        self.aot_check.toggled.connect(self._on_aot_toggled)
        ui_form.addRow("Window Stacking:", self.aot_check)

        ui_group.layout().addLayout(ui_form)
        self.main_layout.addWidget(ui_group)

        sys_group = self._create_group("Windows Behavior & Task Defaults")
        sys_form = QFormLayout()
        sys_form.setSpacing(10)

        self.startup_check = QCheckBox("Start Task Crew automatically with Windows")
        self.startup_check.toggled.connect(self._on_startup_toggled)
        sys_form.addRow("Startup:", self.startup_check)

        self.close_combo = QComboBox()
        self.close_combo.addItems(
            ["Ask every time", "Minimize to System Tray", "Exit completely"]
        )
        self.close_combo.currentIndexChanged.connect(self._on_close_action_changed)
        sys_form.addRow("Close Button Behavior:", self.close_combo)

        self.def_prio_combo = QComboBox()
        self.def_prio_combo.addItems(list(VALID_PRIORITIES))
        self.def_prio_combo.currentTextChanged.connect(
            lambda t: self._save_simple("default_priority", t)
        )
        sys_form.addRow("Default Task Priority:", self.def_prio_combo)

        self.def_cat_combo = QComboBox()
        self.def_cat_combo.currentTextChanged.connect(
            lambda t: self._save_simple("default_category", t)
        )
        sys_form.addRow("Default Category:", self.def_cat_combo)

        self.notify_deadlines_check = QCheckBox("Notify for approaching deadlines (within 2 hours)")
        self.notify_deadlines_check.toggled.connect(
            lambda c: self._save_simple("notify_deadlines", "1" if c else "0")
        )
        self.notify_daily_check = QCheckBox("Show daily offline task summary notification")
        self.notify_daily_check.toggled.connect(
            lambda c: self._save_simple("notify_daily", "1" if c else "0")
        )
        self.notify_overdue_check = QCheckBox("Warn about overdue tasks")
        self.notify_overdue_check.toggled.connect(
            lambda c: self._save_simple("notify_overdue", "1" if c else "0")
        )
        notif_col = QVBoxLayout()
        notif_col.setSpacing(4)
        notif_col.addWidget(self.notify_deadlines_check)
        notif_col.addWidget(self.notify_daily_check)
        notif_col.addWidget(self.notify_overdue_check)
        sys_form.addRow("Offline Notifications:", notif_col)

        sys_group.layout().addLayout(sys_form)
        self.main_layout.addWidget(sys_group)

        data_group = self._create_group("Local Database Backup, Restore & Export")
        data_form = QFormLayout()
        data_form.setSpacing(10)

        dir_row = QHBoxLayout()
        self.backup_dir_label = QLabel()
        self.backup_dir_label.setWordWrap(True)
        self.backup_dir_label.setObjectName("MutedText")
        change_dir_btn = QPushButton("Change Folder...")
        change_dir_btn.clicked.connect(self._choose_backup_dir)
        dir_row.addWidget(self.backup_dir_label, 1)
        dir_row.addWidget(change_dir_btn)
        data_form.addRow("Backup Location:", dir_row)

        auto_row = QHBoxLayout()
        self.auto_backup_check = QCheckBox("Enable automatic local backup every")
        self.auto_backup_check.toggled.connect(
            lambda c: self._save_simple("auto_backup_enabled", "1" if c else "0")
        )
        self.auto_backup_hours = QSpinBox()
        self.auto_backup_hours.setRange(1, 168)
        self.auto_backup_hours.setSuffix(" hrs")
        self.auto_backup_hours.valueChanged.connect(
            lambda v: self._save_simple("auto_backup_interval_hours", str(v))
        )
        auto_row.addWidget(self.auto_backup_check)
        auto_row.addWidget(self.auto_backup_hours)
        auto_row.addStretch()
        data_form.addRow("Auto Backup:", auto_row)

        actions_row = QHBoxLayout()
        backup_now_btn = QPushButton("Backup Database Now")
        backup_now_btn.setObjectName("PrimaryButton")
        backup_now_btn.clicked.connect(self._backup_now)

        restore_btn = QPushButton("Restore from Backup...")
        restore_btn.clicked.connect(self._restore_backup)

        export_tasks_btn = QPushButton("Export Tasks CSV")
        export_tasks_btn.clicked.connect(self._export_tasks_csv)

        export_hist_btn = QPushButton("Export History CSV")
        export_hist_btn.clicked.connect(self._export_history_csv)

        actions_row.addWidget(backup_now_btn)
        actions_row.addWidget(restore_btn)
        actions_row.addWidget(export_tasks_btn)
        actions_row.addWidget(export_hist_btn)
        actions_row.addStretch()
        data_form.addRow("Actions:", actions_row)

        sample_row = QHBoxLayout()
        remove_sample_btn = QPushButton("Remove Sample Demo Tasks")
        remove_sample_btn.clicked.connect(self._remove_samples)
        add_sample_btn = QPushButton("Restore Sample Demo Tasks")
        add_sample_btn.clicked.connect(self._add_samples)
        sample_row.addWidget(remove_sample_btn)
        sample_row.addWidget(add_sample_btn)
        sample_row.addStretch()
        data_form.addRow("Demo Tasks:", sample_row)

        data_group.layout().addLayout(data_form)
        self.main_layout.addWidget(data_group)

        sec_group = self._create_group("Project Control, Security & Organization Reset")
        sec_form = QFormLayout()
        sec_form.setSpacing(10)

        stop_row = QHBoxLayout()
        stop_btn = QPushButton("Stop & Save Project")
        stop_btn.setObjectName("PrimaryButton")
        stop_btn.clicked.connect(self.stop_project_requested.emit)
        stop_hint = QLabel("Saves all tasks, activity history, and settings into local SQLite storage and stops Task Crew.")
        stop_hint.setObjectName("MutedText")
        stop_hint.setWordWrap(True)
        stop_row.addWidget(stop_btn)
        stop_row.addWidget(stop_hint, 1)
        sec_form.addRow("Stop Project:", stop_row)

        hist_sec_row = QHBoxLayout()
        del_hist_btn = QPushButton("Delete Activity History...")
        del_hist_btn.setObjectName("DangerButton")
        del_hist_btn.clicked.connect(self.delete_history_requested.emit)
        chg_hist_pw_btn = QPushButton("Change History Password...")
        chg_hist_pw_btn.clicked.connect(self._change_history_password)
        hist_sec_row.addWidget(del_hist_btn)
        hist_sec_row.addWidget(chg_hist_pw_btn)
        hist_sec_row.addStretch()
        sec_form.addRow("Activity History:", hist_sec_row)

        org_sec_row = QHBoxLayout()
        org_reset_btn = QPushButton("Delete All Data (Fresh Organization Reset)...")
        org_reset_btn.setObjectName("DangerButton")
        org_reset_btn.clicked.connect(self.organization_reset_requested.emit)
        chg_master_pw_btn = QPushButton("Change Delete-All Password...")
        chg_master_pw_btn.clicked.connect(self._change_master_password)
        org_sec_row.addWidget(org_reset_btn)
        org_sec_row.addWidget(chg_master_pw_btn)
        org_sec_row.addStretch()
        sec_form.addRow("Organization Handoff:", org_sec_row)

        sec_note = QLabel(
            "Both Activity History deletion and Organization Reset are password-protected. "
            "Organization Reset clears all tasks, demo data, and history so the project starts completely fresh."
        )
        sec_note.setObjectName("SubtleText")
        sec_note.setWordWrap(True)
        sec_form.addRow("", sec_note)

        sec_group.layout().addLayout(sec_form)
        self.main_layout.addWidget(sec_group)

        info_group = self._create_group("Application Information")
        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        self.info_label.setObjectName("MutedText")
        info_layout.addWidget(self.info_label)
        info_group.layout().addLayout(info_layout)
        self.main_layout.addWidget(info_group)

        self.main_layout.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll, 1)

    @staticmethod
    def _create_group(title: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("SettingsGroup")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        lbl = QLabel(title)
        lbl.setObjectName("SectionTitle")
        layout.addWidget(lbl)
        return frame

    def load_from_settings(self) -> None:
        self._loading = True
        try:
            s = self.db.get_all_settings()
            self._refresh_logo_preview()
            sz = self.logo_manager.get_logo_size()
            self.logo_size_slider.setValue(sz)
            self.logo_size_val.setText(f"{sz} px")

            self.theme_combo.setCurrentText("Light" if s.get("theme") == "light" else "Dark")

            pos = s.get("widget_position", "right")
            if pos == "left":
                self.widget_pos_combo.setCurrentIndex(1)
            elif pos == "custom":
                self.widget_pos_combo.setCurrentIndex(2)
            else:
                self.widget_pos_combo.setCurrentIndex(0)

            try:
                op = max(60, min(100, int(s.get("widget_opacity", "96"))))
            except ValueError:
                op = 96
            self.opacity_slider.setValue(op)
            self.opacity_val.setText(f"{op}%")

            self.aot_check.setChecked(s.get("always_on_top", "1") == "1")

            reg_enabled = is_windows_startup_enabled()
            self.startup_check.setChecked(reg_enabled or s.get("start_with_windows") == "1")

            close_act = s.get("close_action", "ask")
            self.close_combo.setCurrentIndex({"ask": 0, "tray": 1, "exit": 2}.get(close_act, 0))

            self.def_prio_combo.setCurrentText(s.get("default_priority", "Medium"))

            self.def_cat_combo.clear()
            cats = self.task_manager.get_category_names()
            self.def_cat_combo.addItems(cats)
            def_cat = s.get("default_category", "Personal")
            if def_cat in cats:
                self.def_cat_combo.setCurrentText(def_cat)

            self.notify_deadlines_check.setChecked(s.get("notify_deadlines", "1") == "1")
            self.notify_daily_check.setChecked(s.get("notify_daily", "1") == "1")
            self.notify_overdue_check.setChecked(s.get("notify_overdue", "1") == "1")

            bdir = s.get("backup_dir") or str(get_default_backup_dir())
            self.backup_dir_label.setText(bdir)
            self.auto_backup_check.setChecked(s.get("auto_backup_enabled", "1") == "1")
            try:
                hrs = max(1, min(168, int(s.get("auto_backup_interval_hours", "24"))))
            except ValueError:
                hrs = 24
            self.auto_backup_hours.setValue(hrs)

            last_bk = s.get("last_auto_backup_at") or "Never"
            self.info_label.setText(
                f"{APP_DISPLAY_NAME}  •  Version {APP_VERSION}\n"
                f"{APP_CREDIT}\n"
                f"Mode: 100% Offline Local Desktop Application (SQLite + PySide6)\n"
                f"Data Directory: {get_app_data_dir()}\n"
                f"Database File: {get_db_path()}\n"
                f"Last Backup: {last_bk}"
            )
        finally:
            self._loading = False

    def _refresh_logo_preview(self) -> None:
        self.logo_preview.setPixmap(self.logo_manager.get_pixmap(56, rounded=True))

    def _save_simple(self, key: str, val: str) -> None:
        if self._loading:
            return
        self.db.set_setting(key, val)

    def _upload_logo(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Personal Logo",
            "",
            "Images (*.png *.jpg *.jpeg *.svg)",
        )
        if not file_path:
            return
        ok, msg, _ = self.logo_manager.upload_logo(file_path)
        if ok:
            self._refresh_logo_preview()
            self.logo_changed.emit()
            QMessageBox.information(self, "Logo Updated", msg)
        else:
            QMessageBox.warning(self, "Logo Upload Failed", msg)

    def _reset_logo(self) -> None:
        self.logo_manager.reset_to_default()
        self._refresh_logo_preview()
        self.logo_changed.emit()

    def _on_logo_size_changed(self, value: int) -> None:
        self.logo_size_val.setText(f"{value} px")
        if self._loading:
            return
        self.logo_manager.set_logo_size(value)
        self.logo_changed.emit()

    def _on_theme_changed(self, text: str) -> None:
        if self._loading:
            return
        theme = text.lower()
        self.db.set_setting("theme", theme)
        self.theme_changed.emit(theme)

    def _on_widget_pos_changed(self, idx: int) -> None:
        if self._loading:
            return
        mapping = {0: "right", 1: "left", 2: "custom"}
        pos = mapping.get(idx, "right")
        self.db.set_setting("widget_position", pos)
        if pos in ("left", "right"):
            self.db.set_settings({"widget_x": "", "widget_y": ""})
        self.widget_settings_changed.emit()

    def _on_opacity_changed(self, value: int) -> None:
        self.opacity_val.setText(f"{value}%")
        if self._loading:
            return
        self.db.set_setting("widget_opacity", str(value))
        self.widget_settings_changed.emit()

    def _on_aot_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.always_on_top_changed.emit(checked)

    def _on_startup_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        ok, msg = set_windows_startup(checked)
        self.db.set_setting("start_with_windows", "1" if checked else "0")
        if not ok:
            QMessageBox.warning(self, "Startup Setting", msg)

    def _on_close_action_changed(self, idx: int) -> None:
        if self._loading:
            return
        val = {0: "ask", 1: "tray", 2: "exit"}.get(idx, "ask")
        self.db.set_setting("close_action", val)

    def _choose_backup_dir(self) -> None:
        current = self.db.get_setting("backup_dir") or str(get_default_backup_dir())
        chosen = QFileDialog.getExistingDirectory(self, "Select Backup Folder", current)
        if not chosen:
            return
        self.db.set_setting("backup_dir", chosen)
        self.backup_dir_label.setText(chosen)

    def _backup_now(self) -> None:
        default_dir = Path(self.db.get_setting("backup_dir") or get_default_backup_dir())
        default_name = default_dir / f"taskcrew_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Database Backup",
            str(default_name),
            "SQLite Backup (*.db);;All Files (*)",
        )
        if not file_path:
            return
        try:
            saved = self.db.create_backup(Path(file_path))
            self.load_from_settings()
            QMessageBox.information(self, "Backup Created", f"Database backed up safely to:\n{saved}")
        except Exception as exc:
            QMessageBox.critical(self, "Backup Failed", f"Could not create backup:\n{exc}")

    def _restore_backup(self) -> None:
        default_dir = self.db.get_setting("backup_dir") or str(get_default_backup_dir())
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Restore Task Crew Database Backup",
            default_dir,
            "SQLite Backup (*.db);;All Files (*)",
        )
        if not file_path:
            return
        reply = QMessageBox.question(
            self,
            "Confirm Database Restore",
            "Restoring a backup will replace current tasks, categories, settings, and history "
            "(a safety snapshot of your current database will be saved first).\n\nContinue?",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        ok, msg = self.db.restore_backup(Path(file_path))
        if ok:
            self.load_from_settings()
            self.data_restored.emit()
            QMessageBox.information(self, "Restore Successful", msg)
        else:
            QMessageBox.warning(self, "Restore Failed", msg)

    def _export_tasks_csv(self) -> None:
        default_file = (
            get_default_export_dir()
            / f"taskcrew_tasks_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Tasks to CSV",
            str(default_file),
            "CSV Files (*.csv);;All Files (*)",
        )
        if not file_path:
            return
        try:
            cnt = self.task_manager.export_tasks_csv(Path(file_path), include_deleted=True)
            QMessageBox.information(self, "Export Complete", f"Exported {cnt} tasks to:\n{file_path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not export tasks:\n{exc}")

    def _export_history_csv(self) -> None:
        default_file = (
            get_default_export_dir()
            / f"taskcrew_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Activity History to CSV",
            str(default_file),
            "CSV Files (*.csv);;All Files (*)",
        )
        if not file_path:
            return
        try:
            cnt = self.history_manager.export_history_csv(Path(file_path))
            QMessageBox.information(
                self, "Export Complete", f"Exported {cnt} history events to:\n{file_path}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not export history:\n{exc}")

    def _remove_samples(self) -> None:
        removed = self.db.remove_sample_tasks()
        self.tasks_changed.emit()
        QMessageBox.information(
            self,
            "Sample Tasks Removed",
            f"Removed {removed} sample demonstration task(s) from active lists. Activity history remains preserved.",
        )

    def _add_samples(self) -> None:
        added = self.db.seed_sample_tasks()
        self.tasks_changed.emit()
        QMessageBox.information(
            self,
            "Sample Tasks Added",
            f"Added {added} sample demonstration task(s).",
        )

    def _change_history_password(self) -> None:
        dlg = ChangePasswordDialog(
            title="Change Activity History Password",
            heading="Update Activity History Deletion Password",
            change_fn=self.db.change_history_password,
            parent=self,
        )
        if dlg.exec() == ChangePasswordDialog.DialogCode.Accepted:
            QMessageBox.information(self, "Password Updated", dlg.result_message)

    def _change_master_password(self) -> None:
        dlg = ChangePasswordDialog(
            title="Change Delete-All / Reset Password",
            heading="Update Master Organization Reset Password",
            change_fn=self.db.change_master_password,
            parent=self,
        )
        if dlg.exec() == ChangePasswordDialog.DialogCode.Accepted:
            QMessageBox.information(self, "Password Updated", dlg.result_message)
