"""
System Tray Management for TASK CREW.
Provides hide-to-tray, double-click to restore, quick actions context menu,
and offline desktop notifications for deadlines and overdue tasks.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

from logo_manager import LogoManager
from utils import APP_CREDIT


class SystemTrayManager(QObject):
    """Manages Windows system tray icon, menu, double-click restore, and notifications."""

    restore_requested = Signal()
    show_widget_requested = Signal()
    show_full_app_requested = Signal()
    add_task_requested = Signal()
    toggle_always_on_top_requested = Signal()
    exit_requested = Signal()

    def __init__(self, logo_manager: LogoManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.logo_manager = logo_manager
        self.tray = QSystemTrayIcon(parent)
        self.tray.setToolTip(f"TASK CREW – {APP_CREDIT}")
        self.refresh_icon()
        self._build_menu()
        self.tray.activated.connect(self._on_activated)

    def _build_menu(self) -> None:
        menu = QMenu()

        credit_act = QAction(APP_CREDIT, menu)
        credit_act.setEnabled(False)
        menu.addAction(credit_act)
        menu.addSeparator()

        show_widget_act = QAction("Show Floating Widget", menu)
        show_widget_act.triggered.connect(self.show_widget_requested.emit)
        menu.addAction(show_widget_act)

        show_full_act = QAction("Open Full Dashboard", menu)
        show_full_act.triggered.connect(self.show_full_app_requested.emit)
        menu.addAction(show_full_act)

        menu.addSeparator()

        add_act = QAction("Add New Task...", menu)
        add_act.triggered.connect(self.add_task_requested.emit)
        menu.addAction(add_act)

        self.aot_action = QAction("Always on Top", menu)
        self.aot_action.setCheckable(True)
        self.aot_action.triggered.connect(self.toggle_always_on_top_requested.emit)
        menu.addAction(self.aot_action)

        menu.addSeparator()

        exit_act = QAction("Stop && Save Project (Exit)", menu)
        exit_act.triggered.connect(self.exit_requested.emit)
        menu.addAction(exit_act)

        self.tray.setContextMenu(menu)
        self._menu = menu

    def show(self) -> None:
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def hide(self) -> None:
        self.tray.hide()

    def refresh_icon(self) -> None:
        self.tray.setIcon(self.logo_manager.get_app_icon())

    def set_always_on_top_checked(self, checked: bool) -> None:
        self.aot_action.setChecked(checked)

    def show_notification(self, title: str, message: str, warning: bool = False) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable() or not self.tray.isVisible():
            return
        icon = (
            QSystemTrayIcon.MessageIcon.Warning
            if warning
            else QSystemTrayIcon.MessageIcon.Information
        )
        self.tray.showMessage(title, message, icon, 6000)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self.restore_requested.emit()
