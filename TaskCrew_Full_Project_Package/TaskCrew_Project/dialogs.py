"""
Reusable Dialogs for TASK CREW:
- Add / Edit Task Dialog
- Manage Categories Dialog (create, rename, delete custom categories)
- Close Confirmation Dialog (Minimize to Tray vs Exit Completely + Remember)
- Keyboard Shortcuts Reference Dialog
- PasswordPromptDialog, ChangePasswordDialog, OrganizationResetDialog, StopProjectDialog
"""

from __future__ import annotations

from typing import Callable, Optional, Tuple

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from task_manager import VALID_PRIORITIES, Task, TaskManager
from utils import APP_CREDIT, DATE_TIME_SHORT_FMT, parse_datetime


class TaskDialog(QDialog):
    """Modal dialog for creating or editing a task."""

    def __init__(
        self,
        task_manager: TaskManager,
        task: Optional[Task] = None,
        default_category: str = "Personal",
        default_priority: str = "Medium",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.task_manager = task_manager
        self.task = task
        self.default_category = default_category
        self.default_priority = default_priority
        self.setWindowTitle("Edit Task" if task else "Add New Task")
        self.setMinimumWidth(440)
        self._build_ui()
        if task:
            self._populate(task)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        heading = QLabel("Edit Task Details" if self.task else "Create New Task")
        heading.setObjectName("TitleLarge")
        layout.addWidget(heading)

        form = QFormLayout()
        form.setSpacing(10)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Enter task title (required)...")
        self.title_input.setMaxLength(180)
        form.addRow("Title *", self.title_input)

        self.desc_input = QTextEdit()
        self.desc_input.setPlaceholderText("Optional notes, subtasks, or context...")
        self.desc_input.setFixedHeight(84)
        form.addRow("Description", self.desc_input)

        self.category_combo = QComboBox()
        categories = self.task_manager.get_category_names()
        self.category_combo.addItems(categories)
        if self.default_category in categories:
            self.category_combo.setCurrentText(self.default_category)
        form.addRow("Category", self.category_combo)

        self.priority_combo = QComboBox()
        self.priority_combo.addItems(list(VALID_PRIORITIES))
        if self.default_priority in VALID_PRIORITIES:
            self.priority_combo.setCurrentText(self.default_priority)
        form.addRow("Priority", self.priority_combo)

        due_row = QHBoxLayout()
        self.has_due_check = QCheckBox("Set deadline")
        self.has_due_check.setChecked(True)
        self.due_edit = QDateTimeEdit()
        self.due_edit.setCalendarPopup(True)
        self.due_edit.setDisplayFormat("yyyy-MM-dd hh:mm AP")
        default_dt = QDateTime.currentDateTime().addSecs(3600 * 3)
        self.due_edit.setDateTime(default_dt)
        self.has_due_check.toggled.connect(self.due_edit.setEnabled)
        due_row.addWidget(self.has_due_check)
        due_row.addWidget(self.due_edit, 1)
        form.addRow("Due Date", due_row)

        layout.addLayout(form)

        if self.task:
            meta = QLabel(
                f"Task ID: {self.task.display_id}  •  Created: {self.task.created_at}  •  Status: {self.task.status}"
            )
            meta.setObjectName("SubtleText")
            layout.addWidget(meta)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Save Changes" if self.task else "Create Task")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._on_save)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

    def _populate(self, task: Task) -> None:
        self.title_input.setText(task.title)
        self.desc_input.setPlainText(task.description)
        if self.category_combo.findText(task.category) == -1:
            self.category_combo.addItem(task.category)
        self.category_combo.setCurrentText(task.category)
        self.priority_combo.setCurrentText(task.priority)
        if task.due_date:
            dt = parse_datetime(task.due_date)
            if dt:
                self.has_due_check.setChecked(True)
                self.due_edit.setDateTime(
                    QDateTime(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)
                )
            else:
                self.has_due_check.setChecked(False)
        else:
            self.has_due_check.setChecked(False)

    def _on_save(self) -> None:
        if not self.title_input.text().strip():
            QMessageBox.warning(self, "Missing Title", "Please enter a task title.")
            self.title_input.setFocus()
            return
        self.accept()

    def get_values(self) -> dict:
        due_str: Optional[str] = None
        if self.has_due_check.isChecked():
            due_str = self.due_edit.dateTime().toPython().strftime(DATE_TIME_SHORT_FMT)
        return {
            "title": self.title_input.text().strip(),
            "description": self.desc_input.toPlainText().strip(),
            "category": self.category_combo.currentText(),
            "priority": self.priority_combo.currentText(),
            "due_date": due_str,
        }


class CategoryManagerDialog(QDialog):
    """Dialog to create, rename, and delete custom categories."""

    def __init__(self, task_manager: TaskManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.task_manager = task_manager
        self.changed = False
        self.setWindowTitle("Manage Task Categories")
        self.setMinimumSize(420, 380)
        self._build_ui()
        self._load_categories()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        title = QLabel("Task Categories")
        title.setObjectName("TitleLarge")
        info = QLabel("Default categories are protected. Custom categories can be added, renamed, or deleted.")
        info.setObjectName("MutedText")
        info.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(info)

        add_row = QHBoxLayout()
        self.new_cat_input = QLineEdit()
        self.new_cat_input.setPlaceholderText("New custom category name...")
        add_btn = QPushButton("Add Category")
        add_btn.setObjectName("PrimaryButton")
        add_btn.clicked.connect(self._add_category)
        add_row.addWidget(self.new_cat_input, 1)
        add_row.addWidget(add_btn)
        layout.addLayout(add_row)

        self.cat_list = QListWidget()
        layout.addWidget(self.cat_list, 1)

        action_row = QHBoxLayout()
        self.rename_btn = QPushButton("Rename Selected")
        self.rename_btn.clicked.connect(self._rename_selected)
        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.setObjectName("DangerButton")
        self.delete_btn.clicked.connect(self._delete_selected)
        close_btn = QPushButton("Done")
        close_btn.clicked.connect(self.accept)
        action_row.addWidget(self.rename_btn)
        action_row.addWidget(self.delete_btn)
        action_row.addStretch()
        action_row.addWidget(close_btn)
        layout.addLayout(action_row)

    def _load_categories(self) -> None:
        self.cat_list.clear()
        for cat in self.task_manager.list_categories():
            suffix = "  (Default)" if cat.is_default else "  (Custom)"
            item = QListWidgetItem(f"{cat.name}{suffix}")
            item.setData(Qt.ItemDataRole.UserRole, cat.id)
            item.setData(Qt.ItemDataRole.UserRole + 1, cat.name)
            item.setData(Qt.ItemDataRole.UserRole + 2, cat.is_default)
            self.cat_list.addItem(item)

    def _add_category(self) -> None:
        name = self.new_cat_input.text().strip()
        if not name:
            return
        try:
            self.task_manager.create_category(name)
            self.new_cat_input.clear()
            self.changed = True
            self._load_categories()
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot Create Category", str(exc))

    def _rename_selected(self) -> None:
        item = self.cat_list.currentItem()
        if not item:
            return
        cat_id = item.data(Qt.ItemDataRole.UserRole)
        old_name = item.data(Qt.ItemDataRole.UserRole + 1)
        new_name, ok = QInputDialog.getText(
            self, "Rename Category", f"Rename '{old_name}' to:", text=old_name
        )
        if not ok or not new_name.strip() or new_name.strip() == old_name:
            return
        try:
            self.task_manager.rename_category(cat_id, new_name.strip())
            self.changed = True
            self._load_categories()
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot Rename Category", str(exc))

    def _delete_selected(self) -> None:
        item = self.cat_list.currentItem()
        if not item:
            return
        cat_id = item.data(Qt.ItemDataRole.UserRole)
        name = item.data(Qt.ItemDataRole.UserRole + 1)
        is_default = item.data(Qt.ItemDataRole.UserRole + 2)
        if is_default:
            QMessageBox.information(
                self,
                "Protected Category",
                f"'{name}' is a built-in default category and cannot be deleted.",
            )
            return
        reply = QMessageBox.question(
            self,
            "Delete Category",
            f"Delete custom category '{name}'?\nAny tasks in this category will be moved to 'Other'.",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.task_manager.delete_category(cat_id)
            self.changed = True
            self._load_categories()
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot Delete Category", str(exc))


class CloseActionDialog(QDialog):
    """Asks the user whether to minimize to System Tray or exit completely."""

    RESULT_TRAY = 1
    RESULT_EXIT = 2

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.choice: int = 0
        self.setWindowTitle("Close Task Crew")
        self.setFixedWidth(400)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        title = QLabel("What would you like to do?")
        title.setObjectName("SectionTitle")
        msg = QLabel(
            "You can hide Task Crew to the Windows system tray to keep deadline alerts active, or exit completely."
        )
        msg.setObjectName("MutedText")
        msg.setWordWrap(True)

        self.remember_check = QCheckBox("Remember my choice (can be changed in Settings)")

        btn_row = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        tray_btn = QPushButton("Minimize to Tray")
        tray_btn.setObjectName("PrimaryButton")
        tray_btn.clicked.connect(self._choose_tray)

        exit_btn = QPushButton("Exit Completely")
        exit_btn.setObjectName("DangerButton")
        exit_btn.clicked.connect(self._choose_exit)

        btn_row.addWidget(cancel_btn)
        btn_row.addStretch()
        btn_row.addWidget(tray_btn)
        btn_row.addWidget(exit_btn)

        layout.addWidget(title)
        layout.addWidget(msg)
        layout.addWidget(self.remember_check)
        layout.addLayout(btn_row)

    def _choose_tray(self) -> None:
        self.choice = self.RESULT_TRAY
        self.accept()

    def _choose_exit(self) -> None:
        self.choice = self.RESULT_EXIT
        self.accept()


class ShortcutsDialog(QDialog):
    """Displays offline keyboard shortcuts available in Task Crew."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Keyboard Shortcuts")
        self.setFixedWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        title = QLabel("TASK CREW Keyboard Shortcuts")
        title.setObjectName("TitleLarge")
        layout.addWidget(title)

        card = QFrame()
        card.setObjectName("Card")
        cl = QFormLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(8)
        shortcuts = [
            ("Ctrl + N", "Add a new task"),
            ("Ctrl + F", "Focus search input"),
            ("Ctrl + M", "Switch between Floating Widget and Full Mode"),
            ("Ctrl + T", "Toggle Always on Top"),
            ("Ctrl + B", "Create immediate database backup"),
            ("F1", "Open Keyboard Shortcuts"),
        ]
        for key, desc in shortcuts:
            k_lbl = QLabel(key)
            k_lbl.setStyleSheet("font-weight: 700;")
            cl.addRow(k_lbl, QLabel(desc))

        layout.addWidget(card)
        credit_lbl = QLabel(APP_CREDIT)
        credit_lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: #3B82F6;")
        layout.addWidget(credit_lbl, 0, Qt.AlignmentFlag.AlignCenter)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("PrimaryButton")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignRight)


class PasswordPromptDialog(QDialog):
    """Masked password verification dialog for protected operations."""

    def __init__(
        self,
        title: str,
        heading: str,
        message: str,
        verify_fn: Callable[[str], bool],
        confirm_text: str = "Verify & Delete",
        danger: bool = True,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._verify_fn = verify_fn
        self.setWindowTitle(title)
        self.setFixedWidth(430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        h = QLabel(heading)
        h.setObjectName("SectionTitle")
        layout.addWidget(h)

        m = QLabel(message)
        m.setObjectName("MutedText")
        m.setWordWrap(True)
        layout.addWidget(m)

        self.pw_input = QLineEdit()
        self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_input.setPlaceholderText("Enter password...")
        self.pw_input.returnPressed.connect(self._on_submit)
        layout.addWidget(self.pw_input)

        self.show_check = QCheckBox("Show password")
        self.show_check.toggled.connect(
            lambda checked: self.pw_input.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        layout.addWidget(self.show_check)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #EF4444; font-size: 12px; font-weight: 600;")
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        confirm_btn = QPushButton(confirm_text)
        confirm_btn.setObjectName("DangerButton" if danger else "PrimaryButton")
        confirm_btn.clicked.connect(self._on_submit)
        btns.addWidget(cancel_btn)
        btns.addWidget(confirm_btn)
        layout.addLayout(btns)

    def _on_submit(self) -> None:
        pw = self.pw_input.text()
        if not pw:
            self.error_label.setText("Please enter the password.")
            self.error_label.setVisible(True)
            return
        if not self._verify_fn(pw):
            self.error_label.setText("Incorrect password. Please try again.")
            self.error_label.setVisible(True)
            self.pw_input.selectAll()
            self.pw_input.setFocus()
            return
        self.accept()


class ChangePasswordDialog(QDialog):
    """Dialog to change a protected Task Crew password safely."""

    def __init__(
        self,
        title: str,
        heading: str,
        change_fn: Callable[[str, str], Tuple[bool, str]],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._change_fn = change_fn
        self.result_message = ""
        self.setWindowTitle(title)
        self.setFixedWidth(440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        h = QLabel(heading)
        h.setObjectName("SectionTitle")
        layout.addWidget(h)

        form = QFormLayout()
        form.setSpacing(8)
        self.current_input = QLineEdit()
        self.current_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.current_input.setPlaceholderText("Current password")
        form.addRow("Current Password:", self.current_input)

        self.new_input = QLineEdit()
        self.new_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_input.setPlaceholderText("New password (min 4 chars)")
        form.addRow("New Password:", self.new_input)

        self.confirm_input = QLineEdit()
        self.confirm_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_input.setPlaceholderText("Re-enter new password")
        form.addRow("Confirm Password:", self.confirm_input)
        layout.addLayout(form)

        self.show_check = QCheckBox("Show passwords")
        self.show_check.toggled.connect(self._toggle_echo)
        layout.addWidget(self.show_check)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #EF4444; font-size: 12px; font-weight: 600;")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Update Password")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._on_submit)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

    def _toggle_echo(self, checked: bool) -> None:
        mode = QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        self.current_input.setEchoMode(mode)
        self.new_input.setEchoMode(mode)
        self.confirm_input.setEchoMode(mode)

    def _on_submit(self) -> None:
        curr = self.current_input.text()
        new_pw = self.new_input.text().strip()
        conf = self.confirm_input.text().strip()
        if not curr or not new_pw:
            self._show_error("Current and new passwords are required.")
            return
        if len(new_pw) < 4:
            self._show_error("New password must be at least 4 characters long.")
            return
        if new_pw != conf:
            self._show_error("New password and confirmation do not match.")
            return
        ok, msg = self._change_fn(curr, new_pw)
        if not ok:
            self._show_error(msg)
            return
        self.result_message = msg
        self.accept()

    def _show_error(self, msg: str) -> None:
        self.error_label.setText(msg)
        self.error_label.setVisible(True)


class OrganizationResetDialog(QDialog):
    """
    Protected Master Reset dialog for wiping all demo & personal data
    to hand over a completely fresh Task Crew project to an organization.
    """

    def __init__(
        self,
        verify_fn: Callable[[str], bool],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._verify_fn = verify_fn
        self.setWindowTitle("Prepare Fresh Project (Delete All Data)")
        self.setFixedWidth(480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        title = QLabel("Delete All Data & Reset for Organization")
        title.setObjectName("TitleLarge")
        layout.addWidget(title)

        desc = QLabel(
            "This permanently deletes ALL tasks (including sample demo data), ALL activity history, "
            "and custom categories, and resets Task IDs back to TC-0001 so the application is "
            "completely fresh for organization delivery."
        )
        desc.setObjectName("MutedText")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        opts_card = QFrame()
        opts_card.setObjectName("Card")
        ol = QVBoxLayout(opts_card)
        ol.setContentsMargins(12, 10, 12, 10)
        ol.setSpacing(6)

        self.clear_logo_check = QCheckBox("Remove custom uploaded logo (revert to default Task Crew logo)")
        self.clear_logo_check.setChecked(True)
        self.clear_backups_check = QCheckBox("Delete local SQLite backup files in backups folder")
        self.clear_backups_check.setChecked(True)
        self.reset_prefs_check = QCheckBox("Reset UI & task preferences to factory defaults")
        self.reset_prefs_check.setChecked(True)
        self.reset_passwords_check = QCheckBox("Also reset security passwords to factory defaults")
        self.reset_passwords_check.setChecked(False)

        ol.addWidget(self.clear_logo_check)
        ol.addWidget(self.clear_backups_check)
        ol.addWidget(self.reset_prefs_check)
        ol.addWidget(self.reset_passwords_check)
        layout.addWidget(opts_card)

        pw_lbl = QLabel("Enter Master Delete-All Password to confirm:")
        pw_lbl.setStyleSheet("font-weight: 600;")
        layout.addWidget(pw_lbl)

        self.pw_input = QLineEdit()
        self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_input.setPlaceholderText("Master Delete-All password...")
        self.pw_input.returnPressed.connect(self._on_submit)
        layout.addWidget(self.pw_input)

        self.show_check = QCheckBox("Show password")
        self.show_check.toggled.connect(
            lambda checked: self.pw_input.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        layout.addWidget(self.show_check)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #EF4444; font-size: 12px; font-weight: 600;")
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        reset_btn = QPushButton("Delete All & Reset Fresh")
        reset_btn.setObjectName("DangerButton")
        reset_btn.clicked.connect(self._on_submit)
        btns.addWidget(cancel_btn)
        btns.addWidget(reset_btn)
        layout.addLayout(btns)

    def _on_submit(self) -> None:
        pw = self.pw_input.text()
        if not pw:
            self.error_label.setText("Master password is required.")
            self.error_label.setVisible(True)
            return
        if not self._verify_fn(pw):
            self.error_label.setText("Incorrect master password. Operation cancelled.")
            self.error_label.setVisible(True)
            self.pw_input.selectAll()
            self.pw_input.setFocus()
            return
        self.accept()

    def get_options(self) -> dict:
        return {
            "clear_logo": self.clear_logo_check.isChecked(),
            "clear_backups": self.clear_backups_check.isChecked(),
            "reset_preferences": self.reset_prefs_check.isChecked(),
            "reset_passwords": self.reset_passwords_check.isChecked(),
        }


class StopProjectDialog(QDialog):
    """Confirmation dialog for safely saving all local data and stopping Task Crew."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Stop & Save Task Crew")
        self.setFixedWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        title = QLabel("Save All Data & Stop Project?")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        msg = QLabel(
            "Task Crew will save your current window position, settings, tasks, and activity history, "
            "flush the local SQLite database to disk, and stop the application cleanly."
        )
        msg.setObjectName("MutedText")
        msg.setWordWrap(True)
        layout.addWidget(msg)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        stop_btn = QPushButton("Save & Stop Project")
        stop_btn.setObjectName("PrimaryButton")
        stop_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(stop_btn)
        layout.addLayout(btns)
