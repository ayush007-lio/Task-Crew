# TASK CREW – Smart Offline Desktop To-Do Manager

**Designed & Developed by Ayush**

**TASK CREW** is a 100% offline Windows desktop productivity application built with **Python**, **PySide6**, **SQLite**, and **Pillow**. It requires zero internet access, zero cloud accounts, and zero external APIs.

---

## Key Features

- **Dual Display Modes**
  - **Floating Widget Mode**: Compact, draggable desktop widget docked to the right or left edge of your Windows screen with Always on Top, opacity control, compact mode (including one-click `✔ Done` quick-tick bar), left-side `✔` tick-mark checkbox on every task card, quick-add bar, and persistent geometry.
  - **Full Application Mode**: Complete productivity workspace featuring Dashboard, My Tasks, Ongoing Tasks, Completed Tasks, Activity History, Deleted Tasks (Recovery), Statistics, and Settings.
- **Personal Logo System**
  - Built-in default SVG logo.
  - Upload **PNG, JPG, JPEG, or SVG** logos in Settings, resize dynamically (24–64 px), and persist across restarts in `%LOCALAPPDATA%\TaskCrew\assets\logos`.
- **Complete Task Management**
  - Create, edit, complete (`✔`), reopen (`❌`), soft-delete (with confirmation), and restore tasks.
  - Default categories: `Personal`, `College`, `Projects`, `Internship`, `Exam Preparation`, `Work`, `Other` (plus create, rename, and delete custom categories).
  - Filters: `All Tasks`, `Today`, `Upcoming`, `Completed`, `Ongoing`, `Overdue`, `High Priority`, plus search and sorting.
- **Permanent Activity History System**
  - Automatically logs all 9 task lifecycle events with timestamps and before/after values (`Task Created`, `Task Edited`, `Task Marked Completed`, `Task Reopened`, `Task Deleted`, `Task Restored`, `Task Priority Changed`, `Task Deadline Changed`, `Task Category Changed`).
- **SQLite Persistence, Backup & Export**
  - Stored locally at `%LOCALAPPDATA%\TaskCrew\taskcrew.db` (WAL mode + atomic transactions).
  - Manual & automatic SQLite hot backups, validated restore, and CSV export for tasks and activity history.
- **Project Stop & Save, Security & Organization Handoff**
  - **Stop & Save Project**: Available in the Floating Widget, Full Dashboard sidebar, Settings, and System Tray — flushes SQLite WAL checkpoints and saves window state before exiting cleanly.
  - **Password-Protected Activity History Deletion**: Default password `beml12345` (stored as a salted PBKDF2-HMAC-SHA256 hash), changeable in Settings.
  - **Password-Protected Organization Reset (Delete All Data)**: Default password `beml54321` (changeable in Settings) wipes all tasks, demo data, activity history, custom categories, optional custom logos/backups, and resets task IDs to `TC-0001`.

---

## Running, Desktop Shortcut & Offline Organization Deployment

- **Run from source (no IDE required):** Double-click `run.bat`.
- **1-Click Install + Desktop Shortcut (NO Internet / NO Python required):** Double-click `Install_TaskCrew.bat` — installs `TaskCrew.exe` into `%LOCALAPPDATA%\Programs\TaskCrew\` and creates the **"Task Crew"** shortcut on your Desktop & Start Menu.
- **Manual Desktop Shortcut:** Right-click `TaskCrew.exe` -> *Show more options* -> *Send to* -> *Desktop (create shortcut)* (or Right-click Desktop -> *New* -> *Shortcut* -> select `TaskCrew.exe` -> name it `Task Crew`).

---

## How to Edit / Update Task Crew in the Future

1. **Edit the Python file(s)** inside the project folder:
   - Default categories or sample tasks: `database.py`
   - Colors, fonts, dark/light themes: `styles.py`
   - Floating widget layout or controls: `floating_widget.py` and `task_card.py`
   - Dashboard charts or navigation: `dashboard.py`
   - Settings, backups, or security controls: `settings_view.py` and `dialogs.py`
2. **Test your changes:**
   ```bat
   .\.venv\Scripts\python.exe -m unittest tests\test_taskcrew.py -v
   ```
3. **Preview quickly from source:** Double-click `run.bat`.
4. **Rebuild the standalone `.exe` (for offline/organization PCs):** Run `build_exe.bat` -> creates updated `dist\TaskCrew.exe`.
5. **Update PDF & Release ZIPs (optional):**
   ```bat
   .\.venv\Scripts\python.exe generate_project_pdf.py
   .\.venv\Scripts\python.exe package_release.py
   ```
6. **Update your Desktop shortcut target:** Re-run `Install_TaskCrew.bat` so `%LOCALAPPDATA%\Programs\TaskCrew\TaskCrew.exe` gets the new build.
