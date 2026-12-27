"""
Floating Desktop Widget Mode for TASK CREW.
Compact, draggable, Always-on-Top desktop To-Do widget with left/right docking,
compact mode with quick-tick ✔, opacity control, quick-add, collapsible completed section,
Stop & Save control, and seamless transition to Full Application Mode.
"""

from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QCloseEvent, QMouseEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QVBoxLayout,
    QWidget,
)

from database import DatabaseManager
from logo_manager import LogoManager
from styles import get_palette
from task_card import TaskCard
from task_manager import TaskManager
from utils import APP_CREDIT


class FloatingWidgetWindow(QWidget):
    """Floating desktop productivity widget window."""

    maximize_requested = Signal()
    hide_to_tray_requested = Signal()
    close_requested = Signal()
    stop_project_requested = Signal()
    quick_add_requested = Signal(str)
    full_add_requested = Signal()
    complete_task_requested = Signal(int)
    reopen_task_requested = Signal(int)
    edit_task_requested = Signal(int)
    delete_task_requested = Signal(int)
    always_on_top_toggled = Signal(bool)
    dock_side_changed = Signal(str)

    def __init__(
        self,
        db: DatabaseManager,
        task_manager: TaskManager,
        logo_manager: LogoManager,
        get_theme: Callable[[], str],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.task_manager = task_manager
        self.logo_manager = logo_manager
        self.get_theme = get_theme

        self._drag_offset: Optional[QPoint] = None
        self._compact_mode = self.db.get_setting("widget_compact", "0") == "1"
        self._completed_collapsed = self.db.get_setting("completed_collapsed", "0") == "1"
        self._expanded_height = int(self.db.get_setting("widget_height", "660") or 660)

        self.setObjectName("FloatingWidgetWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(320, 148)
        self._apply_window_flags(initial=True)
        self._build_ui()
        self.restore_geometry_from_settings()
        self.apply_opacity_from_settings()
        self.refresh()

    def _apply_window_flags(self, initial: bool = False) -> None:
        aot = self.db.get_setting("always_on_top", "1") == "1"
        flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        if aot:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        was_visible = self.isVisible()
        self.setWindowFlags(flags)
        if not initial and was_visible:
            self.show()

    def set_always_on_top(self, enabled: bool) -> None:
        self.db.set_setting("always_on_top", "1" if enabled else "0")
        self._apply_window_flags(initial=False)
        self._sync_aot_button()

    def apply_opacity_from_settings(self) -> None:
        try:
            pct = int(self.db.get_setting("widget_opacity", "96"))
        except ValueError:
            pct = 96
        pct = max(55, min(100, pct))
        self.setWindowOpacity(pct / 100.0)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.root_frame = QFrame()
        self.root_frame.setObjectName("WidgetRoot")
        root_layout = QVBoxLayout(self.root_frame)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        outer.addWidget(self.root_frame)

        self.header = QFrame()
        self.header.setObjectName("WidgetHeader")
        self.header.setFixedHeight(56)
        self.header.setCursor(Qt.CursorShape.OpenHandCursor)
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(12, 8, 10, 8)
        hl.setSpacing(8)

        self.logo_label = QLabel()
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hl.addWidget(self.logo_label)

        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        self.brand_label = QLabel("TASK CREW")
        self.brand_label.setObjectName("BrandTitle")
        self.summary_label = QLabel("0 ongoing")
        self.summary_label.setObjectName("SubtleText")
        title_box.addWidget(self.brand_label)
        title_box.addWidget(self.summary_label)
        hl.addLayout(title_box, 1)

        self.dock_btn = QPushButton("⇄")
        self.dock_btn.setObjectName("IconBtn")
        self.dock_btn.setFixedSize(28, 28)
        self.dock_btn.setToolTip("Switch dock side (Left / Right)")
        self.dock_btn.clicked.connect(self._toggle_dock_side)
        hl.addWidget(self.dock_btn)

        self.aot_btn = QPushButton("📌")
        self.aot_btn.setObjectName("IconBtn")
        self.aot_btn.setCheckable(True)
        self.aot_btn.setFixedSize(28, 28)
        self.aot_btn.setToolTip("Toggle Always on Top")
        self.aot_btn.clicked.connect(self._on_aot_clicked)
        hl.addWidget(self.aot_btn)

        self.compact_btn = QPushButton("▾" if not self._compact_mode else "▸")
        self.compact_btn.setObjectName("IconBtn")
        self.compact_btn.setFixedSize(28, 28)
        self.compact_btn.setToolTip("Toggle Compact Mode")
        self.compact_btn.clicked.connect(self.toggle_compact_mode)
        hl.addWidget(self.compact_btn)

        self.tray_btn = QPushButton("▁")
        self.tray_btn.setObjectName("IconBtn")
        self.tray_btn.setFixedSize(28, 28)
        self.tray_btn.setToolTip("Hide to System Tray")
        self.tray_btn.clicked.connect(self.hide_to_tray_requested.emit)
        hl.addWidget(self.tray_btn)

        self.min_btn = QPushButton("—")
        self.min_btn.setObjectName("IconBtn")
        self.min_btn.setFixedSize(28, 28)
        self.min_btn.setToolTip("Minimize Window")
        self.min_btn.clicked.connect(self.showMinimized)
        hl.addWidget(self.min_btn)

        self.max_btn = QPushButton("▢")
        self.max_btn.setObjectName("IconBtn")
        self.max_btn.setFixedSize(28, 28)
        self.max_btn.setToolTip("Open Full Application Mode")
        self.max_btn.clicked.connect(self.maximize_requested.emit)
        hl.addWidget(self.max_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("IconBtn")
        self.close_btn.setFixedSize(28, 28)
        self.close_btn.setToolTip("Close")
        self.close_btn.clicked.connect(self.close_requested.emit)
        hl.addWidget(self.close_btn)

        root_layout.addWidget(self.header)

        quick_box = QWidget()
        ql = QHBoxLayout(quick_box)
        ql.setContentsMargins(12, 10, 12, 8)
        ql.setSpacing(6)

        self.quick_input = QLineEdit()
        self.quick_input.setPlaceholderText("Quick add task and press Enter...")
        self.quick_input.returnPressed.connect(self._on_quick_add)
        ql.addWidget(self.quick_input, 1)

        self.add_detail_btn = QPushButton("+ New")
        self.add_detail_btn.setObjectName("PrimaryButton")
        self.add_detail_btn.setToolTip("Add task with full details (Ctrl+N)")
        self.add_detail_btn.clicked.connect(self.full_add_requested.emit)
        ql.addWidget(self.add_detail_btn)
        root_layout.addWidget(quick_box)

        self.compact_task_bar = QFrame()
        ctl = QHBoxLayout(self.compact_task_bar)
        ctl.setContentsMargins(12, 0, 12, 8)
        ctl.setSpacing(6)
        self._compact_top_task_id: Optional[int] = None
        self.compact_task_label = QLabel("All tasks completed ✔")
        self.compact_task_label.setObjectName("MutedText")
        ctl.addWidget(self.compact_task_label, 1)

        self.compact_tick_btn = QPushButton("✔ Done")
        self.compact_tick_btn.setObjectName("CompleteBtn")
        self.compact_tick_btn.setFixedHeight(26)
        self.compact_tick_btn.setToolTip("Mark next ongoing task completed (✔)")
        self.compact_tick_btn.clicked.connect(self._on_compact_tick)
        ctl.addWidget(self.compact_tick_btn)
        root_layout.addWidget(self.compact_task_bar)

        self.body_widget = QWidget()
        body_layout = QVBoxLayout(self.body_widget)
        body_layout.setContentsMargins(12, 0, 12, 10)
        body_layout.setSpacing(8)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setFormat("Today / Total Progress: %p%")
        body_layout.addWidget(self.progress_bar)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search tasks...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.refresh)
        filter_row.addWidget(self.search_input, 1)

        self.filter_combo = QComboBox()
        self.filter_combo.addItems(
            ["All Tasks", "Ongoing", "Today", "Upcoming", "Overdue", "High Priority", "Completed"]
        )
        self.filter_combo.currentTextChanged.connect(self.refresh)
        filter_row.addWidget(self.filter_combo)
        body_layout.addLayout(filter_row)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.tasks_layout = QVBoxLayout(self.scroll_content)
        self.tasks_layout.setContentsMargins(0, 2, 4, 4)
        self.tasks_layout.setSpacing(8)
        self.tasks_layout.addStretch()
        self.scroll.setWidget(self.scroll_content)
        body_layout.addWidget(self.scroll, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 2, 0, 0)
        footer.setSpacing(6)
        open_dash_btn = QPushButton("Open Full Dashboard")
        open_dash_btn.clicked.connect(self.maximize_requested.emit)
        footer.addWidget(open_dash_btn)

        stop_save_btn = QPushButton("Stop & Save")
        stop_save_btn.setObjectName("DangerButton")
        stop_save_btn.setToolTip("Save all tasks, history, and settings and stop Task Crew")
        stop_save_btn.clicked.connect(self.stop_project_requested.emit)
        footer.addWidget(stop_save_btn)

        footer.addStretch()
        grip = QSizeGrip(self.root_frame)
        grip.setFixedSize(16, 16)
        footer.addWidget(grip, 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)
        body_layout.addLayout(footer)

        root_layout.addWidget(self.body_widget, 1)

        credit_strip = QFrame()
        credit_strip.setFixedHeight(26)
        csl = QHBoxLayout(credit_strip)
        csl.setContentsMargins(12, 2, 12, 6)
        credit_lbl = QLabel(APP_CREDIT)
        credit_lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: #3B82F6;")
        credit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        csl.addWidget(credit_lbl)
        root_layout.addWidget(credit_strip)

        self._sync_aot_button()
        self._apply_compact_state(save=False)

    def _sync_aot_button(self) -> None:
        aot = self.db.get_setting("always_on_top", "1") == "1"
        self.aot_btn.setChecked(aot)
        p = get_palette(self.get_theme())
        if aot:
            self.aot_btn.setStyleSheet(
                f"background-color: {p['accent_soft']}; color: {p['accent']}; border-radius: 7px;"
            )
        else:
            self.aot_btn.setStyleSheet("")

    def _on_aot_clicked(self) -> None:
        enabled = self.aot_btn.isChecked()
        self.always_on_top_toggled.emit(enabled)

    def _toggle_dock_side(self) -> None:
        current = self.db.get_setting("widget_position", "right")
        next_side = "left" if current == "right" else "right"
        self.dock_to_side(next_side)
        self.dock_side_changed.emit(next_side)

    def dock_to_side(self, side: str) -> None:
        screen = QApplication.primaryScreen()
        if not screen:
            return
        avail = screen.availableGeometry()
        margin = 16
        w = self.width()
        h = self.height()
        if side == "left":
            x = avail.left() + margin
        else:
            x = avail.right() - w - margin
        y = avail.top() + max(margin, (avail.height() - h) // 2)
        self.move(x, y)
        self.db.set_settings({"widget_position": side, "widget_x": str(x), "widget_y": str(y)})

    def toggle_compact_mode(self) -> None:
        if not self._compact_mode:
            self._expanded_height = max(360, self.height())
            self.db.set_setting("widget_height", str(self._expanded_height))
        self._compact_mode = not self._compact_mode
        self._apply_compact_state(save=True)

    def _apply_compact_state(self, save: bool = True) -> None:
        self.body_widget.setVisible(not self._compact_mode)
        self.compact_task_bar.setVisible(self._compact_mode)
        self.compact_btn.setText("▸" if self._compact_mode else "▾")
        if self._compact_mode:
            self.setMinimumHeight(174)
            self.resize(self.width(), 178)
        else:
            self.setMinimumHeight(360)
            target_h = max(440, self._expanded_height)
            self.resize(self.width(), target_h)
        if save:
            self.db.set_setting("widget_compact", "1" if self._compact_mode else "0")
            self.save_geometry_to_settings()

    def _on_compact_tick(self) -> None:
        if self._compact_top_task_id is not None:
            self.complete_task_requested.emit(self._compact_top_task_id)

    def _on_quick_add(self) -> None:
        text = self.quick_input.text().strip()
        if not text:
            return
        self.quick_input.clear()
        self.quick_add_requested.emit(text)

    def refresh_logo(self) -> None:
        sz = min(38, max(24, self.logo_manager.get_logo_size()))
        self.logo_label.setPixmap(self.logo_manager.get_pixmap(sz, rounded=True))
        self.logo_label.setFixedSize(sz + 4, sz + 4)

    def refresh(self) -> None:
        self.refresh_logo()
        self._sync_aot_button()
        self.apply_opacity_from_settings()

        while self.tasks_layout.count() > 1:
            item = self.tasks_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        stats = self.task_manager.get_dashboard_stats()
        self.summary_label.setText(
            f"{stats['ongoing']} ongoing • {stats['completed']} done"
            + (f" • {stats['overdue']} overdue" if stats["overdue"] else "")
        )
        self.progress_bar.setValue(int(round(stats["completion_pct"])))

        ongoing_all = self.task_manager.list_tasks(filter_mode="Ongoing", sort_by="Deadline")
        if ongoing_all:
            top_t = ongoing_all[0]
            self._compact_top_task_id = top_t.id
            short_title = top_t.title if len(top_t.title) <= 32 else top_t.title[:31] + "…"
            self.compact_task_label.setText(f"Next: {short_title}")
            self.compact_task_label.setToolTip(top_t.title)
            self.compact_tick_btn.setVisible(True)
        else:
            self._compact_top_task_id = None
            self.compact_task_label.setText("All tasks completed ✔")
            self.compact_task_label.setToolTip("")
            self.compact_tick_btn.setVisible(False)

        filter_mode = self.filter_combo.currentText()
        search_txt = self.search_input.text()
        tasks = self.task_manager.list_tasks(
            filter_mode=filter_mode,
            search_text=search_txt,
            sort_by="Deadline",
        )

        theme = self.get_theme()
        if not tasks:
            empty = QLabel("No tasks match this filter.\nUse Quick Add above to create one!")
            empty.setObjectName("MutedText")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMargin(24)
            self.tasks_layout.insertWidget(0, empty)
            return

        ongoing = [t for t in tasks if t.status == "Ongoing"]
        completed = [t for t in tasks if t.status == "Completed"]

        idx = 0
        for t in ongoing:
            card = TaskCard(t, theme=theme, compact=True)
            card.complete_requested.connect(self.complete_task_requested.emit)
            card.reopen_requested.connect(self.reopen_task_requested.emit)
            card.edit_requested.connect(self.edit_task_requested.emit)
            card.delete_requested.connect(self.delete_task_requested.emit)
            self.tasks_layout.insertWidget(idx, card)
            idx += 1

        if completed:
            arrow = "▸" if self._completed_collapsed else "▾"
            toggle_btn = QPushButton(f"{arrow} Completed Tasks ({len(completed)})")
            toggle_btn.setObjectName("IconBtn")
            toggle_btn.setStyleSheet("text-align: left; padding: 6px 4px; font-weight: 600;")
            toggle_btn.clicked.connect(self._toggle_completed_section)
            self.tasks_layout.insertWidget(idx, toggle_btn)
            idx += 1

            if not self._completed_collapsed:
                for t in completed:
                    card = TaskCard(t, theme=theme, compact=True)
                    card.complete_requested.connect(self.complete_task_requested.emit)
                    card.reopen_requested.connect(self.reopen_task_requested.emit)
                    card.edit_requested.connect(self.edit_task_requested.emit)
                    card.delete_requested.connect(self.delete_task_requested.emit)
                    self.tasks_layout.insertWidget(idx, card)
                    idx += 1

    def _toggle_completed_section(self) -> None:
        self._completed_collapsed = not self._completed_collapsed
        self.db.set_setting("completed_collapsed", "1" if self._completed_collapsed else "0")
        self.refresh()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            header_rect = self.header.geometry()
            if header_rect.contains(event.position().toPoint()):
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                self.header.setCursor(Qt.CursorShape.ClosedHandCursor)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            new_pos = event.globalPosition().toPoint() - self._drag_offset
            self.move(new_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None:
            self._drag_offset = None
            self.header.setCursor(Qt.CursorShape.OpenHandCursor)
            self.db.set_setting("widget_position", "custom")
            self.save_geometry_to_settings()
        super().mouseReleaseEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not self._compact_mode and self.height() >= 300:
            self._expanded_height = self.height()

    def save_geometry_to_settings(self) -> None:
        pos = self.pos()
        data = {
            "widget_x": str(pos.x()),
            "widget_y": str(pos.y()),
            "widget_width": str(self.width()),
        }
        if not self._compact_mode:
            data["widget_height"] = str(self.height())
        self.db.set_settings(data)

    def restore_geometry_from_settings(self) -> None:
        settings = self.db.get_all_settings()
        try:
            w = max(320, int(settings.get("widget_width", "390") or 390))
        except ValueError:
            w = 390
        try:
            h = max(420, int(settings.get("widget_height", "660") or 660))
        except ValueError:
            h = 660

        self._expanded_height = h
        if self._compact_mode:
            self.resize(w, 178)
        else:
            self.resize(w, h)

        x_str = settings.get("widget_x", "").strip()
        y_str = settings.get("widget_y", "").strip()
        side = settings.get("widget_position", "right")

        screen = QApplication.primaryScreen()
        if not screen:
            return
        avail = screen.availableGeometry()

        if x_str and y_str:
            try:
                x = int(x_str)
                y = int(y_str)
                x = max(avail.left(), min(x, avail.right() - self.width()))
                y = max(avail.top(), min(y, avail.bottom() - 80))
                self.move(x, y)
                return
            except ValueError:
                pass

        self.dock_to_side("left" if side == "left" else "right")

    def closeEvent(self, event: QCloseEvent) -> None:
        event.ignore()
        self.close_requested.emit()
