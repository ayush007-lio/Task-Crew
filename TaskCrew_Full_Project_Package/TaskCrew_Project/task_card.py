"""
Reusable Task Card Widget for TASK CREW.
Displays task metadata cleanly in both compact Floating Widget and Full Mode,
providing left-side tick-mark ✔ checkbox, ✔ Complete, ❌ Reopen, Edit, Delete, and Restore actions.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from styles import get_palette
from task_manager import Task
from utils import format_relative_due


class TaskCard(QFrame):
    """Attractive, low-overhead card representing a single Task."""

    complete_requested = Signal(int)
    reopen_requested = Signal(int)
    edit_requested = Signal(int)
    delete_requested = Signal(int)
    restore_requested = Signal(int)

    def __init__(
        self,
        task: Task,
        theme: str = "dark",
        compact: bool = False,
        deleted_mode: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.task = task
        self.theme = theme
        self.compact = compact
        self.deleted_mode = deleted_mode
        is_completed = task.status == "Completed"
        self.setObjectName("TaskCardCompleted" if is_completed else "TaskCard")
        self._build_ui()

    def _build_ui(self) -> None:
        p = get_palette(self.theme)
        is_completed = self.task.status == "Completed"

        outer = QHBoxLayout(self)
        outer.setContentsMargins(10 if self.compact else 12, 8 if self.compact else 10, 10, 8 if self.compact else 10)
        outer.setSpacing(10)

        prio_color = {
            "High": p["danger"],
            "Medium": p["warning"],
            "Low": p["success"],
        }.get(self.task.priority, p["accent"])

        bar = QFrame()
        bar.setFixedWidth(4)
        bar.setStyleSheet(
            f"background-color: {p['text_muted'] if is_completed else prio_color}; border-radius: 2px;"
        )
        outer.addWidget(bar)

        if not self.deleted_mode:
            self.tick_btn = QPushButton("✔")
            self.tick_btn.setFixedSize(26, 26)
            self.tick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if is_completed:
                self.tick_btn.setToolTip("Completed ✔ (click to reopen)")
                self.tick_btn.setStyleSheet(
                    f"QPushButton {{ background-color: {p['success']}; color: #FFFFFF; "
                    f"border: 1px solid {p['success']}; border-radius: 7px; font-weight: 700; font-size: 13px; padding: 0px; }}"
                    f"QPushButton:hover {{ background-color: {p['success_hover']}; }}"
                )
                self.tick_btn.clicked.connect(lambda: self.reopen_requested.emit(self.task.id))
            else:
                self.tick_btn.setToolTip("Tick ✔ to mark task completed")
                self.tick_btn.setStyleSheet(
                    f"QPushButton {{ background-color: {p['bg_input']}; color: {p['text_muted']}; "
                    f"border: 2px solid {p['success']}; border-radius: 7px; font-weight: 700; font-size: 13px; padding: 0px; }}"
                    f"QPushButton:hover {{ background-color: {p['success']}; color: #FFFFFF; }}"
                )
                self.tick_btn.clicked.connect(lambda: self.complete_requested.emit(self.task.id))
            outer.addWidget(self.tick_btn, 0, Qt.AlignmentFlag.AlignTop)

        body = QVBoxLayout()
        body.setSpacing(4)

        title_lbl = QLabel(self.task.title)
        title_lbl.setWordWrap(True)
        if is_completed:
            title_lbl.setStyleSheet(
                f"font-size: 13px; font-weight: 600; color: {p['text_muted']}; text-decoration: line-through;"
            )
        else:
            title_lbl.setStyleSheet(
                f"font-size: 13px; font-weight: 600; color: {p['text_primary']};"
            )
        body.addWidget(title_lbl)

        if self.task.description and not self.compact:
            desc_lbl = QLabel(self.task.description)
            desc_lbl.setWordWrap(True)
            desc_lbl.setStyleSheet(f"font-size: 12px; color: {p['text_secondary']};")
            body.addWidget(desc_lbl)

        meta = QHBoxLayout()
        meta.setSpacing(6)

        cat_text = self.task.category
        if self.compact and len(cat_text) > 15:
            cat_text = cat_text[:14] + "…"
        cat_badge = QLabel(cat_text)
        cat_badge.setToolTip(self.task.category)
        cat_badge.setStyleSheet(
            f"background-color: {p['accent_soft']}; color: {p['accent']}; "
            f"border-radius: 6px; padding: 1px 7px; font-size: 11px; font-weight: 600;"
        )
        meta.addWidget(cat_badge)

        prio_bg = {
            "High": p["danger_soft"],
            "Medium": p["warning_soft"],
            "Low": p["success_soft"],
        }.get(self.task.priority, p["accent_soft"])
        prio_badge = QLabel(self.task.priority)
        prio_badge.setStyleSheet(
            f"background-color: {prio_bg}; color: {prio_color}; "
            f"border-radius: 6px; padding: 1px 7px; font-size: 11px; font-weight: 600;"
        )
        meta.addWidget(prio_badge)

        due_text, urgency = format_relative_due(self.task.due_date, self.task.status)
        due_color = {
            "overdue": p["danger"],
            "today": p["warning"],
            "upcoming": p["text_secondary"],
            "completed": p["success"],
            "none": p["text_muted"],
        }.get(urgency, p["text_secondary"])
        due_lbl = QLabel(due_text)
        due_lbl.setStyleSheet(f"color: {due_color}; font-size: 11px; font-weight: 600;")
        meta.addWidget(due_lbl)

        if not self.compact:
            id_lbl = QLabel(self.task.display_id)
            id_lbl.setObjectName("SubtleText")
            meta.addWidget(id_lbl)

        meta.addStretch()
        body.addLayout(meta)
        outer.addLayout(body, 1)

        actions = QHBoxLayout()
        actions.setSpacing(5)

        if self.deleted_mode:
            restore_btn = QPushButton("Restore")
            restore_btn.setObjectName("PrimaryButton")
            restore_btn.setFixedHeight(28)
            restore_btn.setToolTip("Restore task back to active list")
            restore_btn.clicked.connect(lambda: self.restore_requested.emit(self.task.id))
            actions.addWidget(restore_btn)
        else:
            if not is_completed:
                done_btn = QPushButton("✔")
                done_btn.setObjectName("CompleteBtn")
                done_btn.setFixedSize(30, 28)
                done_btn.setToolTip("Mark task completed (✔)")
                done_btn.clicked.connect(lambda: self.complete_requested.emit(self.task.id))
                actions.addWidget(done_btn)
            else:
                reopen_btn = QPushButton("❌")
                reopen_btn.setObjectName("ReopenBtn")
                reopen_btn.setFixedSize(30, 28)
                reopen_btn.setToolTip("Not completed / Reopen task (❌)")
                reopen_btn.clicked.connect(lambda: self.reopen_requested.emit(self.task.id))
                actions.addWidget(reopen_btn)

            edit_btn = QPushButton("✎")
            edit_btn.setObjectName("IconBtn")
            edit_btn.setFixedSize(28, 28)
            edit_btn.setToolTip("Edit task")
            edit_btn.clicked.connect(lambda: self.edit_requested.emit(self.task.id))
            actions.addWidget(edit_btn)

            del_btn = QPushButton("🗑")
            del_btn.setObjectName("IconBtn")
            del_btn.setFixedSize(28, 28)
            del_btn.setToolTip("Delete task (history preserved)")
            del_btn.clicked.connect(lambda: self.delete_requested.emit(self.task.id))
            actions.addWidget(del_btn)

        outer.addLayout(actions)
