"""
Full Application Mode & Productivity Dashboard for TASK CREW.
Includes Sidebar navigation (Dashboard, My Tasks, Completed Tasks, Ongoing Tasks,
Activity History, Deleted Tasks, Statistics, Settings), lightweight QPainter charts,
task filtering/sorting, Stop & Save control, and seamless switching back to Floating Widget Mode.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QCloseEvent, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from activity_history import ActivityHistoryManager, ActivityHistoryView
from database import DatabaseManager
from logo_manager import LogoManager
from settings_view import SettingsView
from styles import get_palette
from task_card import TaskCard
from task_manager import TaskManager
from utils import APP_CREDIT, format_display_datetime, format_relative_due


class WeeklyChartWidget(QWidget):
    """Lightweight QPainter bar chart showing last 7 days of task completions."""

    def __init__(self, get_theme: Callable[[], str], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.get_theme = get_theme
        self._data: List[Tuple[str, int]] = []
        self.setMinimumHeight(185)

    def set_data(self, data: List[Tuple[str, int]]) -> None:
        self._data = data
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p = get_palette(self.get_theme())

        w = self.width()
        h = self.height()
        if not self._data or w < 40 or h < 40:
            painter.end()
            return

        left_pad = 16
        right_pad = 16
        top_pad = 24
        bottom_pad = 28
        chart_w = max(1, w - left_pad - right_pad)
        chart_h = max(1, h - top_pad - bottom_pad)

        max_val = max([v for _, v in self._data] + [1])

        painter.setPen(QPen(QColor(p["border"]), 1))
        base_y = top_pad + chart_h
        painter.drawLine(left_pad, base_y, w - right_pad, base_y)

        n = len(self._data)
        slot_w = chart_w / max(1, n)
        bar_w = min(40.0, slot_w * 0.52)

        label_font = QFont("Segoe UI", 9)
        count_font = QFont("Segoe UI", 9, QFont.Weight.Bold)

        for i, (day_label, val) in enumerate(self._data):
            cx = left_pad + slot_w * i + (slot_w - bar_w) / 2.0
            bar_h = (val / max_val) * (chart_h - 8) if val > 0 else 4.0
            by = base_y - bar_h

            bar_color = QColor(p["accent"] if val > 0 else p["border"])
            painter.setBrush(bar_color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(QRectF(cx, by, bar_w, bar_h), 5, 5)

            painter.setFont(count_font)
            painter.setPen(QColor(p["text_primary"] if val > 0 else p["text_muted"]))
            painter.drawText(
                QRectF(cx - 6, by - 20, bar_w + 12, 18),
                Qt.AlignmentFlag.AlignCenter,
                str(val),
            )

            painter.setFont(label_font)
            painter.setPen(QColor(p["text_secondary"]))
            painter.drawText(
                QRectF(cx - 8, base_y + 6, bar_w + 16, 20),
                Qt.AlignmentFlag.AlignCenter,
                day_label,
            )

        painter.end()


class FullApplicationWindow(QMainWindow):
    """Maximized / Full Productivity Dashboard Window."""

    switch_to_widget_requested = Signal()
    close_requested = Signal()
    add_task_requested = Signal()
    edit_task_requested = Signal(int)
    complete_task_requested = Signal(int)
    reopen_task_requested = Signal(int)
    delete_task_requested = Signal(int)
    restore_task_requested = Signal(int)
    manage_categories_requested = Signal()
    show_shortcuts_requested = Signal()
    theme_changed = Signal(str)
    logo_changed = Signal()
    widget_settings_changed = Signal()
    always_on_top_changed = Signal(bool)
    data_restored = Signal()
    tasks_changed = Signal()
    stop_project_requested = Signal()
    delete_history_requested = Signal()
    organization_reset_requested = Signal()

    NAV_ITEMS = [
        ("dashboard", "Dashboard"),
        ("my_tasks", "My Tasks"),
        ("ongoing", "Ongoing Tasks"),
        ("completed", "Completed Tasks"),
        ("history", "Activity History"),
        ("deleted", "Deleted Tasks"),
        ("statistics", "Statistics"),
        ("settings", "Settings"),
    ]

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

        self._active_page = "dashboard"
        self._completed_collapsed = self.db.get_setting("completed_collapsed", "0") == "1"
        self._nav_buttons: Dict[str, QPushButton] = {}

        self.setWindowTitle("TASK CREW – Smart Offline Desktop To-Do Manager")
        self.setMinimumSize(960, 620)
        self._build_ui()
        self.refresh_all()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(232)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(14, 16, 14, 14)
        sb_layout.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        self.sidebar_logo = QLabel()
        self.sidebar_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_row.addWidget(self.sidebar_logo)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        b_title = QLabel("TASK CREW")
        b_title.setObjectName("BrandTitle")
        b_sub = QLabel("Offline Productivity")
        b_sub.setObjectName("SubtleText")
        brand_text.addWidget(b_title)
        brand_text.addWidget(b_sub)
        brand_row.addLayout(brand_text, 1)
        sb_layout.addLayout(brand_row)

        sb_layout.addSpacing(12)

        for key, label in self.NAV_ITEMS:
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setProperty("active", "true" if key == self._active_page else "false")
            btn.clicked.connect(lambda _c=False, k=key: self.navigate_to(k))
            sb_layout.addWidget(btn)
            self._nav_buttons[key] = btn

        sb_layout.addStretch()

        offline_badge = QLabel("● 100% Offline • Local SQLite")
        offline_badge.setObjectName("SubtleText")
        sb_layout.addWidget(offline_badge)

        credit_badge = QLabel(APP_CREDIT)
        credit_badge.setStyleSheet("font-size: 11px; font-weight: 700; color: #3B82F6; padding: 2px 0;")
        credit_badge.setWordWrap(True)
        sb_layout.addWidget(credit_badge)

        widget_mode_btn = QPushButton("Floating Widget Mode")
        widget_mode_btn.clicked.connect(self.switch_to_widget_requested.emit)
        sb_layout.addWidget(widget_mode_btn)

        stop_project_btn = QPushButton("Stop && Save Project")
        stop_project_btn.setObjectName("DangerButton")
        stop_project_btn.setToolTip("Save all tasks, history, and settings locally and stop Task Crew")
        stop_project_btn.clicked.connect(self.stop_project_requested.emit)
        sb_layout.addWidget(stop_project_btn)

        root.addWidget(sidebar)

        right_pane = QVBoxLayout()
        right_pane.setContentsMargins(0, 0, 0, 0)
        right_pane.setSpacing(0)

        app_header = QFrame()
        app_header.setObjectName("AppHeader")
        app_header.setFixedHeight(60)
        ahl = QHBoxLayout(app_header)
        ahl.setContentsMargins(20, 10, 20, 10)
        ahl.setSpacing(10)

        self.page_heading = QLabel("Dashboard")
        self.page_heading.setObjectName("SectionTitle")
        ahl.addWidget(self.page_heading)
        ahl.addStretch()

        shortcuts_btn = QPushButton("Shortcuts (F1)")
        shortcuts_btn.clicked.connect(self.show_shortcuts_requested.emit)
        ahl.addWidget(shortcuts_btn)

        cats_btn = QPushButton("Manage Categories")
        cats_btn.clicked.connect(self.manage_categories_requested.emit)
        ahl.addWidget(cats_btn)

        to_widget_btn = QPushButton("Minimize to Widget")
        to_widget_btn.clicked.connect(self.switch_to_widget_requested.emit)
        ahl.addWidget(to_widget_btn)

        add_btn = QPushButton("+ Add Task")
        add_btn.setObjectName("PrimaryButton")
        add_btn.clicked.connect(self.add_task_requested.emit)
        ahl.addWidget(add_btn)

        right_pane.addWidget(app_header)

        self.stack = QStackedWidget()
        stack_wrapper = QWidget()
        sw_layout = QVBoxLayout(stack_wrapper)
        sw_layout.setContentsMargins(20, 18, 20, 10)
        sw_layout.addWidget(self.stack)
        right_pane.addWidget(stack_wrapper, 1)

        footer_bar = QFrame()
        footer_bar.setObjectName("AppHeader")
        footer_bar.setFixedHeight(32)
        fl = QHBoxLayout(footer_bar)
        fl.setContentsMargins(20, 4, 20, 4)
        left_foot = QLabel("TASK CREW • 100% Offline Smart Desktop To-Do Manager")
        left_foot.setObjectName("SubtleText")
        right_foot = QLabel(APP_CREDIT)
        right_foot.setStyleSheet("font-size: 12px; font-weight: 700; color: #3B82F6;")
        fl.addWidget(left_foot)
        fl.addStretch()
        fl.addWidget(right_foot)
        right_pane.addWidget(footer_bar)

        root.addLayout(right_pane, 1)

        self.dashboard_page = self._build_dashboard_page()
        self.tasks_page = self._build_tasks_page()
        self.history_page = ActivityHistoryView(self.history_manager, self.get_theme)
        self.history_page.restore_task_requested.connect(self.restore_task_requested.emit)
        self.history_page.delete_history_requested.connect(self.delete_history_requested.emit)
        self.statistics_page = self._build_statistics_page()
        self.settings_page = SettingsView(
            self.db,
            self.task_manager,
            self.history_manager,
            self.logo_manager,
            self.get_theme,
        )
        self.settings_page.theme_changed.connect(self.theme_changed.emit)
        self.settings_page.logo_changed.connect(self.logo_changed.emit)
        self.settings_page.widget_settings_changed.connect(self.widget_settings_changed.emit)
        self.settings_page.always_on_top_changed.connect(self.always_on_top_changed.emit)
        self.settings_page.data_restored.connect(self.data_restored.emit)
        self.settings_page.tasks_changed.connect(self.tasks_changed.emit)
        self.settings_page.stop_project_requested.connect(self.stop_project_requested.emit)
        self.settings_page.delete_history_requested.connect(self.delete_history_requested.emit)
        self.settings_page.organization_reset_requested.connect(self.organization_reset_requested.emit)

        self.stack.addWidget(self.dashboard_page)
        self.stack.addWidget(self.tasks_page)
        self.stack.addWidget(self.history_page)
        self.stack.addWidget(self.statistics_page)
        self.stack.addWidget(self.settings_page)

    def _build_dashboard_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 6, 8)
        layout.setSpacing(14)

        summary_card = QFrame()
        summary_card.setObjectName("Card")
        sc_layout = QVBoxLayout(summary_card)
        sc_layout.setContentsMargins(16, 14, 16, 14)
        sc_layout.setSpacing(8)
        top_row = QHBoxLayout()
        self.daily_summary_title = QLabel("Daily Productivity Summary")
        self.daily_summary_title.setObjectName("SectionTitle")
        self.daily_summary_sub = QLabel("")
        self.daily_summary_sub.setObjectName("MutedText")
        top_row.addWidget(self.daily_summary_title)
        top_row.addStretch()
        top_row.addWidget(self.daily_summary_sub)
        sc_layout.addLayout(top_row)

        self.dash_progress = QProgressBar()
        self.dash_progress.setRange(0, 100)
        self.dash_progress.setFormat("Overall Task Completion: %p%")
        sc_layout.addWidget(self.dash_progress)
        layout.addWidget(summary_card)

        grid = QGridLayout()
        grid.setSpacing(12)
        self._stat_labels: Dict[str, QLabel] = {}
        stat_defs = [
            ("total", "Total Tasks", "All active tasks"),
            ("completed", "Completed Tasks", "Finished tasks"),
            ("ongoing", "Ongoing Tasks", "Currently active"),
            ("overdue", "Overdue Tasks", "Past deadline"),
            ("today", "Today's Tasks", "Due today"),
            ("completion_pct", "Completion Rate", "Overall progress"),
        ]
        for idx, (key, title, hint) in enumerate(stat_defs):
            card = QFrame()
            card.setObjectName("StatCard")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(3)
            t_lbl = QLabel(title)
            t_lbl.setObjectName("MutedText")
            val_lbl = QLabel("0")
            val_lbl.setObjectName("StatNumber")
            h_lbl = QLabel(hint)
            h_lbl.setObjectName("SubtleText")
            cl.addWidget(t_lbl)
            cl.addWidget(val_lbl)
            cl.addWidget(h_lbl)
            self._stat_labels[key] = val_lbl
            grid.addWidget(card, idx // 3, idx % 3)
        layout.addLayout(grid)

        mid = QHBoxLayout()
        mid.setSpacing(12)

        chart_card = QFrame()
        chart_card.setObjectName("Card")
        cc_layout = QVBoxLayout(chart_card)
        cc_layout.setContentsMargins(16, 14, 16, 14)
        cc_title = QLabel("Weekly Task Completion Overview (Last 7 Days)")
        cc_title.setObjectName("SectionTitle")
        cc_layout.addWidget(cc_title)
        self.dash_weekly_chart = WeeklyChartWidget(self.get_theme)
        cc_layout.addWidget(self.dash_weekly_chart)
        mid.addWidget(chart_card, 3)

        deadlines_card = QFrame()
        deadlines_card.setObjectName("Card")
        dl_layout = QVBoxLayout(deadlines_card)
        dl_layout.setContentsMargins(16, 14, 16, 14)
        dl_layout.setSpacing(8)
        dl_title = QLabel("Upcoming Deadlines")
        dl_title.setObjectName("SectionTitle")
        dl_layout.addWidget(dl_title)
        self.deadlines_list_layout = QVBoxLayout()
        self.deadlines_list_layout.setSpacing(6)
        dl_layout.addLayout(self.deadlines_list_layout)
        dl_layout.addStretch()
        mid.addWidget(deadlines_card, 2)

        layout.addLayout(mid)

        recent_card = QFrame()
        recent_card.setObjectName("Card")
        rc_layout = QVBoxLayout(recent_card)
        rc_layout.setContentsMargins(16, 14, 16, 14)
        rc_layout.setSpacing(8)
        rc_top = QHBoxLayout()
        rc_title = QLabel("Recent Activity")
        rc_title.setObjectName("SectionTitle")
        view_all_hist_btn = QPushButton("View Full History")
        view_all_hist_btn.clicked.connect(lambda: self.navigate_to("history"))
        rc_top.addWidget(rc_title)
        rc_top.addStretch()
        rc_top.addWidget(view_all_hist_btn)
        rc_layout.addLayout(rc_top)
        self.recent_activity_layout = QVBoxLayout()
        self.recent_activity_layout.setSpacing(6)
        rc_layout.addLayout(self.recent_activity_layout)
        layout.addWidget(recent_card)

        layout.addStretch()
        scroll.setWidget(container)
        return scroll

    def _build_tasks_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        toolbar = QFrame()
        toolbar.setObjectName("Card")
        tb_layout = QVBoxLayout(toolbar)
        tb_layout.setContentsMargins(12, 10, 12, 10)
        tb_layout.setSpacing(8)

        row1 = QHBoxLayout()
        self.task_search = QLineEdit()
        self.task_search.setPlaceholderText("Search tasks by title, description, category, or ID...")
        self.task_search.setClearButtonEnabled(True)
        self.task_search.textChanged.connect(self._refresh_tasks_list)
        row1.addWidget(self.task_search, 2)

        self.task_cat_combo = QComboBox()
        self.task_cat_combo.currentTextChanged.connect(self._refresh_tasks_list)
        row1.addWidget(self.task_cat_combo, 1)

        self.task_sort_combo = QComboBox()
        self.task_sort_combo.addItems(["Deadline", "Priority", "Newest First", "Title"])
        self.task_sort_combo.currentTextChanged.connect(self._refresh_tasks_list)
        row1.addWidget(self.task_sort_combo, 1)
        tb_layout.addLayout(row1)

        self.filter_chips_row = QHBoxLayout()
        self.filter_chips_row.setSpacing(6)
        self._task_filter_chips: Dict[str, QPushButton] = {}
        self._selected_task_filter = "All Tasks"
        for f_name in [
            "All Tasks",
            "Today",
            "Upcoming",
            "Ongoing",
            "Completed",
            "Overdue",
            "High Priority",
        ]:
            chip = QPushButton(f_name)
            chip.setObjectName("ChipButton")
            chip.setCheckable(True)
            chip.setChecked(f_name == "All Tasks")
            chip.clicked.connect(lambda _c=False, name=f_name: self._on_task_filter_chip(name))
            self.filter_chips_row.addWidget(chip)
            self._task_filter_chips[f_name] = chip
        self.filter_chips_row.addStretch()

        self.tasks_count_label = QLabel("0 tasks")
        self.tasks_count_label.setObjectName("MutedText")
        self.filter_chips_row.addWidget(self.tasks_count_label)
        tb_layout.addLayout(self.filter_chips_row)
        layout.addWidget(toolbar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        self.tasks_list_layout = QVBoxLayout(content)
        self.tasks_list_layout.setContentsMargins(0, 2, 6, 8)
        self.tasks_list_layout.setSpacing(8)
        self.tasks_list_layout.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        return page

    def _build_statistics_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 6, 8)
        layout.setSpacing(14)

        chart_card = QFrame()
        chart_card.setObjectName("Card")
        cl = QVBoxLayout(chart_card)
        cl.setContentsMargins(16, 14, 16, 14)
        ct = QLabel("Weekly Completion Trend")
        ct.setObjectName("SectionTitle")
        cl.addWidget(ct)
        self.stats_weekly_chart = WeeklyChartWidget(self.get_theme)
        cl.addWidget(self.stats_weekly_chart)
        layout.addWidget(chart_card)

        bottom = QHBoxLayout()
        bottom.setSpacing(12)

        cat_card = QFrame()
        cat_card.setObjectName("Card")
        ccl = QVBoxLayout(cat_card)
        ccl.setContentsMargins(16, 14, 16, 14)
        ccl.setSpacing(8)
        cct = QLabel("Category Breakdown")
        cct.setObjectName("SectionTitle")
        ccl.addWidget(cct)
        self.stats_categories_layout = QVBoxLayout()
        self.stats_categories_layout.setSpacing(8)
        ccl.addLayout(self.stats_categories_layout)
        ccl.addStretch()
        bottom.addWidget(cat_card, 3)

        prio_card = QFrame()
        prio_card.setObjectName("Card")
        pcl = QVBoxLayout(prio_card)
        pcl.setContentsMargins(16, 14, 16, 14)
        pcl.setSpacing(8)
        pct = QLabel("Ongoing Tasks by Priority")
        pct.setObjectName("SectionTitle")
        pcl.addWidget(pct)
        self.stats_priority_layout = QVBoxLayout()
        self.stats_priority_layout.setSpacing(8)
        pcl.addLayout(self.stats_priority_layout)
        pcl.addStretch()
        bottom.addWidget(prio_card, 2)

        layout.addLayout(bottom)
        layout.addStretch()
        scroll.setWidget(container)
        return scroll

    def navigate_to(self, page_key: str) -> None:
        self._active_page = page_key
        for k, btn in self._nav_buttons.items():
            btn.setProperty("active", "true" if k == page_key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        titles = dict(self.NAV_ITEMS)
        self.page_heading.setText(titles.get(page_key, "Task Crew"))

        if page_key == "dashboard":
            self.stack.setCurrentIndex(0)
        elif page_key in ("my_tasks", "ongoing", "completed", "deleted"):
            self.stack.setCurrentIndex(1)
            show_chips = page_key == "my_tasks"
            for chip in self._task_filter_chips.values():
                chip.setVisible(show_chips)
            self._refresh_tasks_list()
        elif page_key == "history":
            self.stack.setCurrentIndex(2)
            self.history_page.refresh()
        elif page_key == "statistics":
            self.stack.setCurrentIndex(3)
        elif page_key == "settings":
            self.stack.setCurrentIndex(4)
            self.settings_page.load_from_settings()

    def focus_search(self) -> None:
        if self._active_page not in ("my_tasks", "ongoing", "completed", "history"):
            self.navigate_to("my_tasks")
        if self._active_page == "history":
            self.history_page.search_input.setFocus()
        else:
            self.task_search.setFocus()

    def refresh_logo(self) -> None:
        sz = min(44, max(28, self.logo_manager.get_logo_size()))
        self.sidebar_logo.setPixmap(self.logo_manager.get_pixmap(sz, rounded=True))
        self.sidebar_logo.setFixedSize(sz + 4, sz + 4)

    def refresh_all(self) -> None:
        self.refresh_logo()
        self._refresh_category_filter_dropdown()
        self._refresh_dashboard()
        self._refresh_tasks_list()
        self._refresh_statistics()
        self.history_page.refresh()
        self.settings_page.load_from_settings()

    def _refresh_category_filter_dropdown(self) -> None:
        prev = self.task_cat_combo.currentText()
        self.task_cat_combo.blockSignals(True)
        self.task_cat_combo.clear()
        self.task_cat_combo.addItem("All Categories")
        for cat in self.task_manager.get_category_names():
            self.task_cat_combo.addItem(cat)
        if prev and self.task_cat_combo.findText(prev) >= 0:
            self.task_cat_combo.setCurrentText(prev)
        self.task_cat_combo.blockSignals(False)

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count() > 0:
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _refresh_dashboard(self) -> None:
        stats = self.task_manager.get_dashboard_stats()
        self._stat_labels["total"].setText(str(stats["total"]))
        self._stat_labels["completed"].setText(str(stats["completed"]))
        self._stat_labels["ongoing"].setText(str(stats["ongoing"]))
        self._stat_labels["overdue"].setText(str(stats["overdue"]))
        self._stat_labels["today"].setText(str(stats["today"]))
        self._stat_labels["completion_pct"].setText(f"{stats['completion_pct']:.0f}%")

        self.dash_progress.setValue(int(round(stats["completion_pct"])))
        self.daily_summary_sub.setText(
            f"Completed today: {stats['completed_today']}  •  "
            f"High priority ongoing: {stats['high_priority_ongoing']}  •  "
            f"Recoverable deleted: {stats['deleted_count']}"
        )
        self.dash_weekly_chart.set_data(stats["weekly_completions"])

        self._clear_layout(self.deadlines_list_layout)
        upcoming = stats["upcoming_deadlines"]
        p = get_palette(self.get_theme())
        if not upcoming:
            lbl = QLabel("No upcoming deadlines scheduled.")
            lbl.setObjectName("MutedText")
            self.deadlines_list_layout.addWidget(lbl)
        else:
            for t in upcoming:
                row_frame = QFrame()
                row_frame.setStyleSheet(
                    f"background-color: {p['bg_surface']}; border: 1px solid {p['border']}; border-radius: 8px;"
                )
                rl = QHBoxLayout(row_frame)
                rl.setContentsMargins(10, 6, 10, 6)
                t_lbl = QLabel(t.title)
                t_lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
                due_txt, urgency = format_relative_due(t.due_date, t.status)
                d_color = p["danger"] if urgency == "overdue" else (p["warning"] if urgency == "today" else p["text_secondary"])
                d_lbl = QLabel(due_txt)
                d_lbl.setStyleSheet(f"color: {d_color}; font-size: 11px; font-weight: 600;")
                rl.addWidget(t_lbl, 1)
                rl.addWidget(d_lbl)
                self.deadlines_list_layout.addWidget(row_frame)

        self._clear_layout(self.recent_activity_layout)
        recent = self.history_manager.list_history(limit=6)
        if not recent:
            lbl = QLabel("No activity logged yet.")
            lbl.setObjectName("MutedText")
            self.recent_activity_layout.addWidget(lbl)
        else:
            for rec in recent:
                row_frame = QFrame()
                row_frame.setStyleSheet(
                    f"background-color: {p['bg_surface']}; border: 1px solid {p['border']}; border-radius: 8px;"
                )
                rl = QHBoxLayout(row_frame)
                rl.setContentsMargins(10, 6, 10, 6)
                a_lbl = QLabel(f"[{rec.activity_type}]  {rec.task_title}")
                a_lbl.setStyleSheet("font-size: 12px; font-weight: 500;")
                ts_lbl = QLabel(format_display_datetime(rec.timestamp))
                ts_lbl.setObjectName("SubtleText")
                rl.addWidget(a_lbl, 1)
                rl.addWidget(ts_lbl)
                self.recent_activity_layout.addWidget(row_frame)

    def _on_task_filter_chip(self, filter_name: str) -> None:
        self._selected_task_filter = filter_name
        for name, btn in self._task_filter_chips.items():
            btn.setChecked(name == filter_name)
        self._refresh_tasks_list()

    def _refresh_tasks_list(self) -> None:
        while self.tasks_list_layout.count() > 1:
            item = self.tasks_list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        only_deleted = self._active_page == "deleted"
        if self._active_page == "ongoing":
            filter_mode = "Ongoing"
        elif self._active_page == "completed":
            filter_mode = "Completed"
        else:
            filter_mode = self._selected_task_filter

        tasks = self.task_manager.list_tasks(
            filter_mode=filter_mode,
            category=self.task_cat_combo.currentText() or "All Categories",
            search_text=self.task_search.text(),
            sort_by=self.task_sort_combo.currentText() or "Deadline",
            only_deleted=only_deleted,
        )
        self.tasks_count_label.setText(f"{len(tasks)} task{'s' if len(tasks) != 1 else ''}")

        theme = self.get_theme()
        if not tasks:
            empty = QFrame()
            empty.setObjectName("Card")
            el = QVBoxLayout(empty)
            el.setContentsMargins(24, 36, 24, 36)
            msg = "Trash is empty — no deleted tasks." if only_deleted else "No tasks match the current filters."
            lbl = QLabel(msg)
            lbl.setObjectName("MutedText")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            el.addWidget(lbl)
            self.tasks_list_layout.insertWidget(0, empty)
            return

        if only_deleted:
            for idx, t in enumerate(tasks):
                card = TaskCard(t, theme=theme, compact=False, deleted_mode=True)
                card.restore_requested.connect(self.restore_task_requested.emit)
                self.tasks_list_layout.insertWidget(idx, card)
            return

        if filter_mode == "All Tasks":
            ongoing = [t for t in tasks if t.status == "Ongoing"]
            completed = [t for t in tasks if t.status == "Completed"]
            idx = 0
            for t in ongoing:
                card = self._make_task_card(t, theme)
                self.tasks_list_layout.insertWidget(idx, card)
                idx += 1
            if completed:
                arrow = "▸" if self._completed_collapsed else "▾"
                toggle_btn = QPushButton(f"{arrow} Completed Tasks ({len(completed)})")
                toggle_btn.setObjectName("IconBtn")
                toggle_btn.setStyleSheet("text-align: left; padding: 8px 4px; font-weight: 600;")
                toggle_btn.clicked.connect(self._toggle_completed_section)
                self.tasks_list_layout.insertWidget(idx, toggle_btn)
                idx += 1
                if not self._completed_collapsed:
                    for t in completed:
                        card = self._make_task_card(t, theme)
                        self.tasks_list_layout.insertWidget(idx, card)
                        idx += 1
        else:
            for idx, t in enumerate(tasks):
                card = self._make_task_card(t, theme)
                self.tasks_list_layout.insertWidget(idx, card)

    def _make_task_card(self, task, theme: str) -> TaskCard:
        card = TaskCard(task, theme=theme, compact=False, deleted_mode=False)
        card.complete_requested.connect(self.complete_task_requested.emit)
        card.reopen_requested.connect(self.reopen_task_requested.emit)
        card.edit_requested.connect(self.edit_task_requested.emit)
        card.delete_requested.connect(self.delete_task_requested.emit)
        return card

    def _toggle_completed_section(self) -> None:
        self._completed_collapsed = not self._completed_collapsed
        self.db.set_setting("completed_collapsed", "1" if self._completed_collapsed else "0")
        self._refresh_tasks_list()

    def _refresh_statistics(self) -> None:
        stats = self.task_manager.get_dashboard_stats()
        self.stats_weekly_chart.set_data(stats["weekly_completions"])

        self._clear_layout(self.stats_categories_layout)
        cat_data = stats["category_breakdown"]
        if not cat_data:
            lbl = QLabel("No category data yet.")
            lbl.setObjectName("MutedText")
            self.stats_categories_layout.addWidget(lbl)
        else:
            for cat_name, counts in sorted(cat_data.items()):
                box = QVBoxLayout()
                box.setSpacing(3)
                lbl = QLabel(
                    f"{cat_name}: {counts['completed']} completed / {counts['total']} total ({counts['ongoing']} ongoing)"
                )
                lbl.setStyleSheet("font-size: 12px; font-weight: 600;")
                bar = QProgressBar()
                bar.setRange(0, max(1, counts["total"]))
                bar.setValue(counts["completed"])
                bar.setFormat("%v / %m")
                box.addWidget(lbl)
                box.addWidget(bar)
                w = QWidget()
                w.setLayout(box)
                self.stats_categories_layout.addWidget(w)

        self._clear_layout(self.stats_priority_layout)
        p = get_palette(self.get_theme())
        prio_data = stats["priority_distribution"]
        total_ongoing = max(1, sum(prio_data.values()))
        for prio, color in [("High", p["danger"]), ("Medium", p["warning"]), ("Low", p["success"])]:
            cnt = prio_data.get(prio, 0)
            row = QFrame()
            row.setStyleSheet(
                f"background-color: {p['bg_surface']}; border: 1px solid {p['border']}; border-radius: 8px;"
            )
            rl = QHBoxLayout(row)
            rl.setContentsMargins(12, 8, 12, 8)
            name_lbl = QLabel(f"{prio} Priority")
            name_lbl.setStyleSheet(f"color: {color}; font-weight: 700;")
            val_lbl = QLabel(f"{cnt} ongoing ({round((cnt / total_ongoing) * 100) if stats['ongoing'] else 0}%)")
            val_lbl.setObjectName("MutedText")
            rl.addWidget(name_lbl)
            rl.addStretch()
            rl.addWidget(val_lbl)
            self.stats_priority_layout.addWidget(row)

    def closeEvent(self, event: QCloseEvent) -> None:
        event.ignore()
        self.close_requested.emit()
