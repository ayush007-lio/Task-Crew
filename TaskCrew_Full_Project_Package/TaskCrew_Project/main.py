"""
TASK CREW – Smart Offline Desktop To-Do Manager
Main Application Entry Point.
100% offline Windows desktop application powered by PySide6 and SQLite.
"""

from __future__ import annotations

import sys
import traceback

from PySide6.QtCore import Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

from app_controller import AppController
from utils import APP_NAME, get_app_data_dir

SINGLE_INSTANCE_KEY = "TaskCrew_Offline_SingleInstance_Lock_v1"


def _notify_existing_instance() -> bool:
    """If Task Crew is already running, ask it to restore its window and return True."""
    try:
        socket = QLocalSocket()
        socket.connectToServer(SINGLE_INSTANCE_KEY)
        if socket.waitForConnected(250):
            socket.write(b"SHOW")
            socket.flush()
            socket.waitForBytesWritten(250)
            socket.disconnectFromServer()
            return True
    except Exception:
        pass
    return False


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Task Crew")
    app.setQuitOnLastWindowClosed(False)

    if _notify_existing_instance():
        return 0

    try:
        controller = AppController(app)

        QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
        server = QLocalServer(app)
        if server.listen(SINGLE_INSTANCE_KEY):
            def _on_new_connection() -> None:
                conn = server.nextPendingConnection()
                if conn:
                    conn.readyRead.connect(controller.restore_from_tray)
                    conn.disconnected.connect(conn.deleteLater)
                    controller.restore_from_tray()

            server.newConnection.connect(_on_new_connection)

        controller.start()
        return app.exec()
    except Exception as exc:
        err_text = traceback.format_exc()
        try:
            log_file = get_app_data_dir() / "startup_error.log"
            log_file.write_text(err_text, encoding="utf-8")
        except Exception:
            pass
        QMessageBox.critical(
            None,
            "Task Crew Startup Error",
            f"Task Crew encountered an error during startup:\n\n{exc}",
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
