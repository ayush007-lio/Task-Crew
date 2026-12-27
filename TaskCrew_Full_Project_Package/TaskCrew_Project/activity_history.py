"""
Activity History Manager and Timeline UI for TASK CREW.
Maintains permanent SQLite-backed activity logs even after tasks are deleted,
with filtering by time range and activity type, search, CSV export,
password-protected wipe, and task recovery.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from database import DatabaseManager
from styles import get_palette
from utils import (
    export_rows_to_csv,
    format_display_datetime,
    get_default_export_dir,
    parse_datetime,
    today_date,
)

ACTIVITY_FILTER_MAP: Dict[str, Optional[List[str]]] = {
    "All Events": None,
    "Created": ["Task Created"],
    "Completed": ["Task Marked Completed"],
    "Reopened": ["Task Reopened"],
    "Deleted": ["Task Deleted"],
    "Edited": [
        "Task Edited",
        "Task Priority Changed",
        "Task Deadline Changed",
        "Task Category Changed",
    ],
    "Restored": ["Task Restored"],
    "Priority Changed": ["Task Priority Changed"],
    "Deadline Changed": ["Task Deadline Changed"],
    "Category Changed": ["Task Category Changed"],
}

TIME_FILTERS = [
    "All History",
    "Today",
    "Yesterday",
    "Last 7 Days",
    "Last 30 Days",
]


@dataclass
class ActivityRecord:
    id: int
    task_id: int
    task_title: str
    activity_type: str
    previous_value: str
    new_value: str
    timestamp: str
    description: str

    @property
    def display_id(self) -> str:
        return f"ACT-{self.id:05d}"

    @property
    def task_display_id(self) -> str:
        return f"TC-{self.task_id:04d}"

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "ActivityRecord":
        return cls(
            id=int(row["id"]),
            task_id=int(row["task_id"]),
            task_title=row["task_title"],
            activity_type=row["activity_type"],
            previous_value=row["previous_value"] or "",
            new_value=row["new_value"] or "",
            timestamp=row["timestamp"],
            description=row["description"] or "",
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "activity_id": self.id,
            "display_id": self.display_id,
            "task_id": self.task_id,
            "task_display_id": self.task_display_id,
            "task_title": self.task_title,
            "activity_type": self.activity_type,
            "previous_value": self.previous_value,
            "new_value": self.new_value,
            "timestamp": self.timestamp,
            "description": self.description,
        }


class ActivityHistoryManager:
    """Data access, filtering, and export service for permanent activity history."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_history(
        self,
        time_filter: str = "All History",
        event_filter: str = "All Events",
        search_text: str = "",
        task_id: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> List[ActivityRecord]:
        with self.db.read_only() as conn:
            if task_id is not None:
                rows = conn.execute(
                    "SELECT * FROM activity_history WHERE task_id = ? ORDER BY timestamp DESC, id DESC",
                    (task_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM activity_history ORDER BY timestamp DESC, id DESC"
                ).fetchall()

        records = [ActivityRecord.from_row(r) for r in rows]

        today = today_date()
        if time_filter == "Today":
            records = [
                r for r in records if (dt := parse_datetime(r.timestamp)) and dt.date() == today
            ]
        elif time_filter == "Yesterday":
            yday = today - timedelta(days=1)
            records = [
                r for r in records if (dt := parse_datetime(r.timestamp)) and dt.date() == yday
            ]
        elif time_filter == "Last 7 Days":
            cutoff = today - timedelta(days=6)
            records = [
                r for r in records if (dt := parse_datetime(r.timestamp)) and dt.date() >= cutoff
            ]
        elif time_filter == "Last 30 Days":
            cutoff = today - timedelta(days=29)
            records = [
                r for r in records if (dt := parse_datetime(r.timestamp)) and dt.date() >= cutoff
            ]

        allowed_types = ACTIVITY_FILTER_MAP.get(event_filter)
        if allowed_types:
            records = [r for r in records if r.activity_type in allowed_types]

        q = search_text.strip().lower()
        if q:
            records = [
                r
                for r in records
                if q in r.task_title.lower()
                or q in r.activity_type.lower()
                or q in r.previous_value.lower()
                or q in r.new_value.lower()
                or q in r.description.lower()
                or q in r.task_display_id.lower()
            ]

        if limit is not None and limit > 0:
            records = records[:limit]
        return records

    def get_deleted_task_ids(self) -> set[int]:
        with self.db.read_only() as conn:
            rows = conn.execute("SELECT id FROM tasks WHERE is_deleted = 1").fetchall()
            return {int(r["id"]) for r in rows}

    def export_history_csv(self, file_path: Path) -> int:
        records = self.list_history()
        headers = [
            "activity_id",
            "display_id",
            "task_id",
            "task_display_id",
            "task_title",
            "activity_type",
            "previous_value",
            "new_value",
            "timestamp",
            "description",
        ]
        return export_rows_to_csv(file_path, headers, [r.to_dict() for r in records])


def _badge_color_for_activity(activity_type: str, theme: str) -> tuple[str, str]:
    p = get_palette(theme)
    mapping = {
        "Task Created": (p["accent"], p["accent_soft"]),
        "Task Marked Completed": (p["success"], p["success_soft"]),
        "Task Reopened": (p["danger"], p["danger_soft"]),
        "Task Deleted": (p["danger"], p["danger_soft"]),
        "Task Restored": (p["success"], p["success_soft"]),
        "Task Edited": (p["purple"], "rgba(139, 92, 246, 0.16)"),
        "Task Priority Changed": (p["warning"], p["warning_soft"]),
        "Task Deadline Changed": (p["warning"], p["warning_soft"]),
        "Task Category Changed": (p["accent"], p["accent_soft"]),
    }
    return mapping.get(activity_type, (p["text_secondary"], p["bg_surface"]))


class ActivityHistoryView(QWidget):
    """Timeline UI for browsing, filtering, exporting, and recovering from activity history."""

    restore_task_requested = Signal(int)
    delete_history_requested = Signal()

    def __init__(
        self,
        history_manager: ActivityHistoryManager,
        get_theme: Callable[[], str],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.history_manager = history_manager
        self.get_theme = get_theme
        self._current_time_filter = "All History"
        self._current_event_filter = "All Events"
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Activity History Timeline")
        title.setObjectName("TitleLarge")
        subtitle = QLabel("Permanent offline audit trail — preserved even when tasks are deleted.")
        subtitle.setObjectName("MutedText")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col, 1)

        self.export_btn = QPushButton("Export History CSV")
        self.export_btn.clicked.connect(self._export_csv)
        header.addWidget(self.export_btn)

        self.delete_history_btn = QPushButton("Delete History...")
        self.delete_history_btn.setObjectName("DangerButton")
        self.delete_history_btn.setToolTip("Delete activity history (password required)")
        self.delete_history_btn.clicked.connect(self.delete_history_requested.emit)
        header.addWidget(self.delete_history_btn)
        root.addLayout(header)

        filter_frame = QFrame()
        filter_frame.setObjectName("Card")
        filter_layout = QVBoxLayout(filter_frame)
        filter_layout.setContentsMargins(12, 10, 12, 10)
        filter_layout.setSpacing(8)

        top_filters = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by task title, ID, activity type, or change details...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.refresh)
        top_filters.addWidget(self.search_input, 2)

        self.time_combo = QComboBox()
        self.time_combo.addItems(TIME_FILTERS)
        self.time_combo.currentTextChanged.connect(self._on_time_changed)
        top_filters.addWidget(self.time_combo, 1)

        self.event_combo = QComboBox()
        self.event_combo.addItems(list(ACTIVITY_FILTER_MAP.keys()))
        self.event_combo.currentTextChanged.connect(self._on_event_changed)
        top_filters.addWidget(self.event_combo, 1)
        filter_layout.addLayout(top_filters)

        chips_row = QHBoxLayout()
        chips_row.setSpacing(6)
        self._quick_chips: List[QPushButton] = []
        quick_presets = [
            ("All History", "time", "All History"),
            ("Today", "time", "Today"),
            ("Yesterday", "time", "Yesterday"),
            ("Last 7 Days", "time", "Last 7 Days"),
            ("Last 30 Days", "time", "Last 30 Days"),
            ("Created", "event", "Created"),
            ("Completed", "event", "Completed"),
            ("Reopened", "event", "Reopened"),
            ("Deleted", "event", "Deleted"),
            ("Edited", "event", "Edited"),
        ]
        for label, kind, value in quick_presets:
            btn = QPushButton(label)
            btn.setObjectName("ChipButton")
            btn.setCheckable(True)
            if label == "All History":
                btn.setChecked(True)
            btn.clicked.connect(
                lambda checked, k=kind, v=value, b=btn: self._apply_quick_chip(k, v, b)
            )
            chips_row.addWidget(btn)
            self._quick_chips.append(btn)
        chips_row.addStretch()

        self.count_label = QLabel("0 events")
        self.count_label.setObjectName("MutedText")
        chips_row.addWidget(self.count_label)
        filter_layout.addLayout(chips_row)
        root.addWidget(filter_frame)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.timeline_layout = QVBoxLayout(self.scroll_content)
        self.timeline_layout.setContentsMargins(2, 2, 6, 8)
        self.timeline_layout.setSpacing(8)
        self.timeline_layout.addStretch()
        self.scroll.setWidget(self.scroll_content)
        root.addWidget(self.scroll, 1)

    def _apply_quick_chip(self, kind: str, value: str, clicked_btn: QPushButton) -> None:
        for b in self._quick_chips:
            b.setChecked(b is clicked_btn)
        if kind == "time":
            self._current_time_filter = value
            self._current_event_filter = "All Events"
            self.time_combo.blockSignals(True)
            self.time_combo.setCurrentText(value)
            self.time_combo.blockSignals(False)
            self.event_combo.blockSignals(True)
            self.event_combo.setCurrentText("All Events")
            self.event_combo.blockSignals(False)
        else:
            self._current_time_filter = "All History"
            self._current_event_filter = value
            self.time_combo.blockSignals(True)
            self.time_combo.setCurrentText("All History")
            self.time_combo.blockSignals(False)
            self.event_combo.blockSignals(True)
            self.event_combo.setCurrentText(value)
            self.event_combo.blockSignals(False)
        self.refresh()

    def _on_time_changed(self, text: str) -> None:
        self._current_time_filter = text
        for b in self._quick_chips:
            b.setChecked(b.text() == text and self._current_event_filter == "All Events")
        self.refresh()

    def _on_event_changed(self, text: str) -> None:
        self._current_event_filter = text
        for b in self._quick_chips:
            b.setChecked(b.text() == text and self._current_time_filter == "All History")
        self.refresh()

    def _clear_timeline(self) -> None:
        while self.timeline_layout.count() > 1:
            item = self.timeline_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def refresh(self) -> None:
        self._clear_timeline()
        records = self.history_manager.list_history(
            time_filter=self._current_time_filter,
            event_filter=self._current_event_filter,
            search_text=self.search_input.text(),
        )
        deleted_ids = self.history_manager.get_deleted_task_ids()
        self.count_label.setText(f"{len(records)} event{'s' if len(records) != 1 else ''}")

        theme = self.get_theme()
        p = get_palette(theme)

        if not records:
            empty = QFrame()
            empty.setObjectName("Card")
            el = QVBoxLayout(empty)
            el.setContentsMargins(24, 32, 24, 32)
            lbl = QLabel("No activity records match the selected filters.")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setObjectName("MutedText")
            el.addWidget(lbl)
            self.timeline_layout.insertWidget(0, empty)
            return

        display_records = records[:250]
        for idx, rec in enumerate(display_records):
            card = self._build_timeline_card(rec, rec.task_id in deleted_ids, theme, p)
            self.timeline_layout.insertWidget(idx, card)

        if len(records) > 250:
            note = QLabel(
                f"Showing latest 250 of {len(records)} matching records. Use filters or Export CSV for complete history."
            )
            note.setObjectName("MutedText")
            note.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.timeline_layout.insertWidget(len(display_records), note)

    def _build_timeline_card(
        self,
        rec: ActivityRecord,
        is_currently_deleted: bool,
        theme: str,
        p: Dict[str, str],
    ) -> QFrame:
        card = QFrame()
        card.setObjectName("TimelineCard")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(12)

        fg, bg = _badge_color_for_activity(rec.activity_type, theme)

        bar = QFrame()
        bar.setFixedWidth(4)
        bar.setStyleSheet(f"background-color: {fg}; border-radius: 2px;")
        row.addWidget(bar)

        content = QVBoxLayout()
        content.setSpacing(4)

        top = QHBoxLayout()
        badge = QLabel(rec.activity_type)
        badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border-radius: 6px; "
            f"padding: 2px 8px; font-size: 11px; font-weight: 700;"
        )
        top.addWidget(badge)

        id_lbl = QLabel(f"{rec.display_id} • Task {rec.task_display_id}")
        id_lbl.setObjectName("SubtleText")
        top.addWidget(id_lbl)
        top.addStretch()

        time_lbl = QLabel(format_display_datetime(rec.timestamp))
        time_lbl.setObjectName("MutedText")
        top.addWidget(time_lbl)
        content.addLayout(top)

        title_lbl = QLabel(rec.task_title)
        title_lbl.setStyleSheet("font-weight: 600; font-size: 13px;")
        title_lbl.setWordWrap(True)
        content.addWidget(title_lbl)

        if rec.previous_value or rec.new_value:
            change_parts = []
            if rec.previous_value and rec.new_value:
                change_parts.append(f"From: {rec.previous_value}  →  To: {rec.new_value}")
            elif rec.new_value:
                change_parts.append(f"Value: {rec.new_value}")
            elif rec.previous_value:
                change_parts.append(f"Previous: {rec.previous_value}")
            diff_lbl = QLabel("  ".join(change_parts))
            diff_lbl.setStyleSheet(f"color: {p['text_secondary']}; font-size: 12px;")
            diff_lbl.setWordWrap(True)
            content.addWidget(diff_lbl)

        if rec.description:
            desc_lbl = QLabel(rec.description)
            desc_lbl.setObjectName("SubtleText")
            desc_lbl.setWordWrap(True)
            content.addWidget(desc_lbl)

        row.addLayout(content, 1)

        if is_currently_deleted and rec.activity_type == "Task Deleted":
            restore_btn = QPushButton("Restore Task")
            restore_btn.setObjectName("PrimaryButton")
            restore_btn.setFixedHeight(32)
            restore_btn.clicked.connect(
                lambda _checked=False, tid=rec.task_id: self.restore_task_requested.emit(tid)
            )
            row.addWidget(restore_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        return card

    def _export_csv(self) -> None:
        default_file = (
            get_default_export_dir()
            / f"taskcrew_activity_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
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
            count = self.history_manager.export_history_csv(Path(file_path))
            QMessageBox.information(
                self,
                "Export Complete",
                f"Exported {count} activity history records to:\n{file_path}",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not export CSV:\n{exc}")
