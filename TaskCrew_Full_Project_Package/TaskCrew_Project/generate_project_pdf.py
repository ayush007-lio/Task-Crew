"""
Generates a comprehensive, presentation-ready PDF documentation report
for TASK CREW – Smart Offline Desktop To-Do Manager using PySide6 QTextDocument + QPrinter.
100% offline, zero external dependencies.
"""

from __future__ import annotations

import base64
import io
from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QApplication


def _make_logo_data_uri() -> str:
    size = 160
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([8, 8, size - 8, size - 8], radius=34, fill=(37, 99, 235, 255))
    draw.rounded_rectangle([18, 18, size - 18, size - 18], radius=26, fill=(15, 23, 42, 70))
    draw.line([(45, 84), (69, 108), (117, 55)], fill=(255, 255, 255, 255), width=15, joint="curve")
    draw.ellipse([108, 102, 128, 122], fill=(16, 185, 129, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def build_html(logo_uri: str) -> str:
    return rf"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  body {{
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 10.5pt;
    color: #1E293B;
    line-height: 1.5;
  }}
  h1 {{
    font-size: 14.5pt;
    color: #1D4ED8;
    border-bottom: 2px solid #DBEAFE;
    padding-bottom: 4px;
    margin-top: 18px;
    margin-bottom: 8px;
    page-break-after: avoid;
  }}
  h2 {{
    font-size: 11.5pt;
    color: #0F172A;
    margin-top: 12px;
    margin-bottom: 5px;
    page-break-after: avoid;
  }}
  p {{
    margin: 4px 0 8px 0;
  }}
  ul, ol {{
    margin: 4px 0 10px 18px;
  }}
  li {{
    margin-bottom: 3px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 14px 0;
    font-size: 9.5pt;
  }}
  th {{
    background-color: #1E3A8A;
    color: #FFFFFF;
    text-align: left;
    padding: 7px 8px;
    border: 1px solid #1E3A8A;
  }}
  td {{
    padding: 6px 8px;
    border: 1px solid #CBD5E1;
    vertical-align: top;
  }}
  tr:nth-child(even) td {{
    background-color: #F8FAFC;
  }}
  code {{
    font-family: Consolas, "Courier New", monospace;
    background-color: #F1F5F9;
    padding: 1px 3px;
    border-radius: 3px;
    font-size: 8.5pt;
    color: #0F172A;
  }}
  .page-break {{
    page-break-before: always;
  }}
</style>
</head>
<body>

<table width="100%" cellspacing="0" cellpadding="18" bgcolor="#0F172A" style="border:none; margin-bottom:14px;">
  <tr>
    <td width="86" bgcolor="#0F172A" style="border:none; vertical-align:middle;">
      <img src="{logo_uri}" width="72" height="72"/>
    </td>
    <td bgcolor="#0F172A" style="border:none; vertical-align:middle;">
      <div style="font-size:20pt; font-weight:bold; color:#FFFFFF; margin-bottom:4px;">TASK CREW &ndash; Smart Offline Desktop To-Do Manager</div>
      <div style="font-size:11.5pt; color:#93C5FD; margin-bottom:6px;">Complete Project Documentation, Architecture &amp; Deployment Report</div>
      <div style="font-size:10.5pt; font-weight:bold; color:#34D399; margin-bottom:6px;">Designed &amp; Developed by Ayush</div>
      <div style="font-size:9pt; color:#CBD5E1;">
        Version 1.1.0 &nbsp;|&nbsp; Platform: Windows 10 / 11 Desktop &nbsp;|&nbsp;
        Stack: Python 3.13, PySide6 (Qt6), SQLite3, Pillow, PyInstaller &nbsp;|&nbsp;
        Mode: 100% Offline Standalone
      </div>
    </td>
  </tr>
</table>

<table width="100%" cellspacing="0" cellpadding="8" bgcolor="#EFF6FF" style="border:none; border-left:4px solid #2563EB; margin:8px 0;">
  <tr>
    <td bgcolor="#EFF6FF" style="border:none; font-size:9.8pt;">
      <b>Executive Summary:</b> TASK CREW is a production-grade, completely offline Windows desktop productivity
      application designed for individuals and air-gapped or restricted organizational environments. It combines
      an Always-on-Top floating desktop widget with a full-featured analytics and task management workspace,
      backed by an ACID-compliant local SQLite database, a permanent audit trail, password-protected administrative
      controls, and single-executable standalone deployment requiring <b>no Internet</b> and <b>no Python installation</b>.
    </td>
  </tr>
</table>

<h1>1. Project Overview &amp; Objectives</h1>
<p>
  Many enterprise, engineering, and defense organizations operate workstations without internet connectivity
  or restrict installing external runtimes like Python or cloud tools. Traditional web-based or cloud-synced
  to-do managers fail in these environments. TASK CREW solves this problem by delivering a fast, low-memory,
  completely self-contained desktop utility.
</p>
<ul>
  <li><b>100% Offline Execution:</b> Zero internet access, zero online accounts, zero external APIs, and zero cloud dependencies.</li>
  <li><b>Dual Display Modes:</b> Instant switching between a compact Floating Desktop Widget and a Full Productivity Dashboard.</li>
  <li><b>One-Click Tick Completion:</b> Left-side clickable <code>&#10004;</code> tick-mark checkbox on every task card plus a Compact Mode <code>&#10004; Done</code> quick-tick bar.</li>
  <li><b>Permanent Audit Trail:</b> SQLite-backed Activity History preserving all 9 lifecycle events even after tasks are deleted.</li>
  <li><b>Personal / Organization Branding:</b> Built-in logo management supporting PNG, JPG, JPEG, and SVG uploads with resizing.</li>
  <li><b>Enterprise Readiness:</b> Standalone <code>TaskCrew.exe</code> bundling Python 3.13, Qt6, SQLite3, and VC++ runtimes, plus one-click offline installation, Desktop shortcut creation, and a password-protected Fresh Organization Reset.</li>
</ul>

<h1>2. Technology Stack &amp; Rationale</h1>
<table>
  <tr>
    <th style="width:22%;">Component</th>
    <th style="width:24%;">Technology Used</th>
    <th>Role &amp; Engineering Rationale</th>
  </tr>
  <tr>
    <td><b>Programming Language</b></td>
    <td>Python 3.13</td>
    <td>Clean modular architecture, strong standard library (<code>sqlite3</code>, <code>hashlib</code>, <code>csv</code>, <code>winreg</code>).</td>
  </tr>
  <tr>
    <td><b>Desktop GUI Framework</b></td>
    <td>PySide6 (Qt 6.12)</td>
    <td>Native Windows rendering, Qt Stylesheets (QSS), frameless floating window, System Tray, SVG support, QPainter charts.</td>
  </tr>
  <tr>
    <td><b>Database Engine</b></td>
    <td>SQLite 3 (WAL Mode)</td>
    <td>Zero-configuration embedded relational database with atomic transactions, hot backups, and WAL checkpointing.</td>
  </tr>
  <tr>
    <td><b>Image Processing</b></td>
    <td>Pillow 13.0</td>
    <td>Validates, normalizes, and downscales raster user logos (PNG/JPG/JPEG) and generates multi-size Windows <code>.ico</code> icons.</td>
  </tr>
  <tr>
    <td><b>Security &amp; Hashing</b></td>
    <td>PBKDF2-HMAC-SHA256</td>
    <td>120,000-iteration salted password hashing (<code>hashlib.pbkdf2_hmac</code> + <code>hmac.compare_digest</code>) stored offline.</td>
  </tr>
  <tr>
    <td><b>Standalone Packaging</b></td>
    <td>PyInstaller 6.22</td>
    <td>Packages Python, PySide6, SQLite3, Pillow, and runtime DLLs into a single offline <code>TaskCrew.exe</code> (excludes heavy WebEngine/3D modules).</td>
  </tr>
</table>

<h1>3. System Architecture &amp; Module Breakdown</h1>
<p>
  TASK CREW follows a clean, layered modular architecture separating persistence, domain services,
  presentation views, and application lifecycle coordination:
</p>
<table>
  <tr>
    <th style="width:24%;">Module / File</th>
    <th>Responsibility</th>
  </tr>
  <tr>
    <td><code>main.py</code></td>
    <td>Application entry point, High-DPI setup, startup crash logging, and single-instance <code>QLocalServer</code>/<code>QLocalSocket</code> guard so re-launching restores the active window instead of duplicating processes.</td>
  </tr>
  <tr>
    <td><code>app_controller.py</code></td>
    <td>Central coordinator managing Floating Widget &harr; Full Mode &harr; System Tray transitions, global shortcuts, periodic offline reminders, auto-backups, Stop &amp; Save, History Delete, and Organization Reset flows.</td>
  </tr>
  <tr>
    <td><code>database.py</code></td>
    <td>SQLite connection manager (WAL mode, foreign keys, <code>BEGIN IMMEDIATE</code> transactions), schema initialization, default categories (including <code>Exam Preparation</code>), settings seeding, hot backup/restore, password verification/rotation, WAL checkpointing, and Organization Reset.</td>
  </tr>
  <tr>
    <td><code>task_manager.py</code></td>
    <td>Task CRUD (<code>add_task</code>, <code>update_task</code>, <code>complete_task</code>, <code>reopen_task</code>, soft <code>delete_task</code>, <code>restore_task</code>), Category CRUD, multi-criteria filtering, sorting, analytics computation, and CSV export.</td>
  </tr>
  <tr>
    <td><code>activity_history.py</code></td>
    <td><code>ActivityHistoryManager</code> and <code>ActivityHistoryView</code> timeline UI with date/event filters, search, CSV export, password-protected history wipe button, and direct recovery of deleted tasks.</td>
  </tr>
  <tr>
    <td><code>floating_widget.py</code></td>
    <td>Frameless draggable floating widget docked Left/Right/Custom, Always on Top toggle, opacity slider, compact mode with one-click <b>&#10004; Done</b> quick-tick bar, quick-add bar, collapsible completed section, and Stop &amp; Save control.</td>
  </tr>
  <tr>
    <td><code>dashboard.py</code></td>
    <td>Full Application Mode with 8 sidebar sections, 6 live stat cards, custom <code>QPainter</code> 7-day completion bar chart, upcoming deadlines, recent activity feed, and Statistics breakdown.</td>
  </tr>
  <tr>
    <td><code>task_card.py</code></td>
    <td>Reusable card widget displaying priority strip, left-side clickable tick-mark checkbox (&#10004;), category &amp; urgency badges, right-side green tick (&#10004;) Complete, red cross (&#10060;) Reopen, Edit, Delete, and Restore buttons.</td>
  </tr>
  <tr>
    <td><code>settings_view.py</code></td>
    <td>Settings UI for Personal Logo, Dark/Light theme, widget placement/opacity, Always on Top, Start with Windows, Close preference, notifications, backup/restore, CSV export, Stop &amp; Save, and password-protected resets.</td>
  </tr>
  <tr>
    <td><code>logo_manager.py</code></td>
    <td>Validates and stores uploaded PNG/JPG/JPEG/SVG logos in local assets, provides default SVG logo, renders rounded pixmaps, and generates multi-resolution <code>QIcon</code>s.</td>
  </tr>
  <tr>
    <td><code>system_tray.py</code></td>
    <td>Windows System Tray icon (double-click to restore), context menu, and offline desktop toast notifications.</td>
  </tr>
  <tr>
    <td><code>dialogs.py</code></td>
    <td>Modal dialogs for Task Add/Edit, Category Manager, Close Confirmation, Shortcuts, Password Prompt, Change Password, Organization Reset, and Stop &amp; Save confirmation.</td>
  </tr>
  <tr>
    <td><code>styles.py</code> &amp; <code>utils.py</code></td>
    <td>Dark (default) &amp; Light QSS themes, persistent <code>%LOCALAPPDATA%\TaskCrew</code> paths, Windows Run registry integration, CSV writer, and PBKDF2 hashing helpers.</td>
  </tr>
</table>

<div class="page-break"></div>

<h1>4. Database Design &amp; Storage Schema</h1>
<p>
  All application data is stored locally in <code>%LOCALAPPDATA%\TaskCrew\taskcrew.db</code> (with WAL
  journaling enabled for crash resilience and non-blocking reads). User logos reside in
  <code>%LOCALAPPDATA%\TaskCrew\assets\logos\</code>, backups in <code>backups\</code>, and CSV exports in <code>exports\</code>.
</p>
<table>
  <tr>
    <th style="width:18%;">Table</th>
    <th style="width:36%;">Columns &amp; Types</th>
    <th>Purpose &amp; Integrity Guarantees</th>
  </tr>
  <tr>
    <td><code>tasks</code></td>
    <td><code>id</code> (PK, AUTOINCREMENT), <code>title</code>, <code>description</code>, <code>category</code>, <code>priority</code>, <code>due_date</code>, <code>created_at</code>, <code>updated_at</code>, <code>completed_at</code>, <code>status</code>, <code>is_deleted</code>, <code>deleted_at</code>, <code>is_sample</code></td>
    <td>Stores active, completed, and soft-deleted tasks. Unique IDs formatted as <code>TC-0001</code>. Soft-delete preserves task rows for Trash recovery.</td>
  </tr>
  <tr>
    <td><code>activity_history</code></td>
    <td><code>id</code> (PK, AUTOINCREMENT), <code>task_id</code>, <code>task_title</code>, <code>activity_type</code>, <code>previous_value</code>, <code>new_value</code>, <code>timestamp</code>, <code>description</code></td>
    <td>Permanent audit log written inside the exact same transaction as task mutations. Intentionally decoupled from cascades so deleting a task never erases its history.</td>
  </tr>
  <tr>
    <td><code>categories</code></td>
    <td><code>id</code> (PK, AUTOINCREMENT), <code>name</code> (UNIQUE), <code>is_default</code>, <code>color</code>, <code>created_at</code></td>
    <td>Pre-seeded with 7 protected defaults (Personal, College, Projects, Internship, <b>Exam Preparation</b>, Work, Other). Supports custom create, rename, and delete.</td>
  </tr>
  <tr>
    <td><code>application_settings</code></td>
    <td><code>key</code> (PK), <code>value</code>, <code>updated_at</code></td>
    <td>Stores theme, widget coordinates/dimensions, Always on Top, opacity, close behavior, notification flags, backup schedule, logo path/size, and PBKDF2 password hashes.</td>
  </tr>
</table>

<h1>5. Permanent Activity History System</h1>
<p>
  Every task state transition atomically inserts a timestamped record into <code>activity_history</code>.
  The timeline supports combined filtering by time range (<code>Today</code>, <code>Yesterday</code>,
  <code>Last 7 Days</code>, <code>Last 30 Days</code>, <code>All History</code>) and event category
  (<code>Created</code>, <code>Completed</code>, <code>Reopened</code>, <code>Deleted</code>, <code>Edited</code>, etc.),
  plus full-text search and one-click recovery of deleted tasks.
</p>
<p><b>All 9 Logged Lifecycle Events:</b></p>
<ol>
  <li><code>Task Created</code> &mdash; Logs initial category, priority, and deadline.</li>
  <li><code>Task Edited</code> &mdash; Logs title or description edits.</li>
  <li><code>Task Marked Completed</code> &mdash; Triggered by green tick (&#10004;); records completion timestamp.</li>
  <li><code>Task Reopened</code> &mdash; Triggered by red cross (&#10060;); moves completed task back to Ongoing.</li>
  <li><code>Task Deleted</code> &mdash; Triggered after confirmation; moves task to Trash while keeping history intact.</li>
  <li><code>Task Restored</code> &mdash; Recovers a deleted task back to its previous list.</li>
  <li><code>Task Priority Changed</code> &mdash; Records old &rarr; new priority (High / Medium / Low).</li>
  <li><code>Task Deadline Changed</code> &mdash; Records old &rarr; new due date/time.</li>
  <li><code>Task Category Changed</code> &mdash; Records old &rarr; new category.</li>
</ol>

<h1>6. Security, Data Protection &amp; Organization Handoff</h1>
<p>
  To support both daily personal/team accountability and clean handover to an organization, TASK CREW
  implements two separate password-protected administrative operations alongside a safe Stop &amp; Save lifecycle:
</p>
<table>
  <tr>
    <th style="width:26%;">Operation</th>
    <th style="width:18%;">Default Password</th>
    <th>Behavior &amp; Safeguards</th>
  </tr>
  <tr>
    <td><b>Stop &amp; Save Project</b></td>
    <td>No password required</td>
    <td>Accessible from Floating Widget, Full Dashboard sidebar, Settings, and System Tray. Saves window position/size and executes <code>PRAGMA wal_checkpoint(TRUNCATE)</code> to flush all SQLite data cleanly to disk before terminating.</td>
  </tr>
  <tr>
    <td><b>Delete Activity History</b></td>
    <td><code>beml12345</code><br/>(Changeable in Settings)</td>
    <td>Permanently clears all entries in <code>activity_history</code> and resets its ID sequence while keeping active tasks intact. Verified via PBKDF2-HMAC-SHA256 hash.</td>
  </tr>
  <tr>
    <td><b>Delete All Data (Fresh Organization Reset)</b></td>
    <td><code>beml54321</code><br/>(Changeable in Settings)</td>
    <td>Prepares a brand-new fresh project for organization delivery: deletes all tasks &amp; demo data, clears all activity history, removes custom categories, resets task IDs to <code>TC-0001</code>, sets <code>sample_seeded='1'</code> so demo tasks do not return, optionally removes custom logos &amp; backups, and compacts the DB with <code>VACUUM</code>.</td>
  </tr>
</table>

<table width="100%" cellspacing="0" cellpadding="8" bgcolor="#FEF2F2" style="border:none; border-left:4px solid #DC2626; margin:6px 0;">
  <tr>
    <td bgcolor="#FEF2F2" style="border:none; font-size:9.5pt;">
      <b>Security Note:</b> Both passwords are stored exclusively as salted PBKDF2-HMAC-SHA256 hashes
      (<code>pbkdf2_sha256$120000$...</code>). Users can update either password anytime from
      <b>Settings &rarr; Project Control, Security &amp; Organization Reset</b>.
    </td>
  </tr>
</table>

<h1>7. Offline Organization Deployment &amp; Desktop Shortcut Guide</h1>
<p>
  TASK CREW runs on organization PCs with <b>zero Internet and zero Python installed</b> because
  <code>TaskCrew.exe</code> bundles Python 3.13, PySide6 (Qt6), SQLite3, Pillow, and VC++ runtime DLLs inside a single executable.
</p>
<ul>
  <li><b>Option A &ndash; One-Click Offline Installer + Desktop Shortcut (<code>Install_TaskCrew.bat</code>):</b> Stops any older instance, copies <code>TaskCrew.exe</code> into <code>%LOCALAPPDATA%\Programs\TaskCrew\</code> (no Admin rights required), and automatically creates the <b>&ldquo;Task Crew&rdquo;</b> Desktop shortcut and Start Menu shortcut.</li>
  <li><b>Option B &ndash; Manual Desktop Shortcut (Portable Mode):</b> Copy <code>TaskCrew.exe</code> to a permanent folder, right-click <code>TaskCrew.exe</code> &rarr; <i>Show more options</i> &rarr; <i>Send to</i> &rarr; <i>Desktop (create shortcut)</i> (or right-click Desktop &rarr; <i>New</i> &rarr; <i>Shortcut</i> &rarr; browse to <code>TaskCrew.exe</code> &rarr; name it <b>Task Crew</b>).</li>
  <li><b>Clean Removal (<code>Uninstall_TaskCrew.bat</code>):</b> Removes installed binary and shortcuts, with an optional prompt to preserve or remove user data in <code>%LOCALAPPDATA%\TaskCrew</code>.</li>
</ul>

<h1>8. How to Edit &amp; Update Task Crew in the Future</h1>
<ol>
  <li><b>Modify the relevant Python module:</b> Edit <code>database.py</code> (categories/schema), <code>styles.py</code> (colors/themes), <code>floating_widget.py</code> / <code>task_card.py</code> (widget UI), <code>dashboard.py</code> (analytics/pages), or <code>settings_view.py</code> (settings).</li>
  <li><b>Run automated tests:</b> Execute <code>.\.venv\Scripts\python.exe -m unittest tests\test_taskcrew.py -v</code> to verify all functionality.</li>
  <li><b>Rebuild standalone <code>TaskCrew.exe</code>:</b> Double-click or run <code>build_exe.bat</code> to produce the updated <code>dist\TaskCrew.exe</code>.</li>
  <li><b>Regenerate PDF &amp; Release ZIPs:</b> Run <code>generate_project_pdf.py</code> and <code>package_release.py</code>.</li>
  <li><b>Push update to Desktop Shortcut:</b> Run <code>Install_TaskCrew.bat</code> so the Desktop shortcut runs the updated executable.</li>
</ol>

<h1>9. Automated Testing &amp; Verification Results</h1>
<table>
  <tr>
    <th style="width:43%;">Test Case</th>
    <th style="width:9%;">Result</th>
    <th>Verified Scope</th>
  </tr>
  <tr>
    <td><code>test_first_launch_initialization_and_sample_tasks</code></td>
    <td><b>PASS</b></td>
    <td>SQLite schema creation, 7 default categories (with <code>Exam Preparation</code>), legacy category migration, initial sample tasks, and clean sample removal.</td>
  </tr>
  <tr>
    <td><code>test_full_crud_and_all_nine_activity_events</code></td>
    <td><b>PASS</b></td>
    <td>Create, Edit, Complete (&#10004;), Reopen (&#10060;), Soft Delete, Restore, and accurate timestamping of all 9 activity types.</td>
  </tr>
  <tr>
    <td><code>test_categories_crud</code></td>
    <td><b>PASS</b></td>
    <td>Custom category creation, renaming with task propagation, deletion reassigning to <code>Other</code>, and default category protection.</td>
  </tr>
  <tr>
    <td><code>test_filters_and_dashboard_stats</code></td>
    <td><b>PASS</b></td>
    <td>All 7 task filters, text search, overdue detection, completion percentage, and 7-day weekly overview.</td>
  </tr>
  <tr>
    <td><code>test_logo_upload_resize_and_restart_persistence</code></td>
    <td><b>PASS</b></td>
    <td>PNG, JPG, and SVG uploads, replacement cleanup, resizing, and persistence across simulated restart.</td>
  </tr>
  <tr>
    <td><code>test_backup_restore_and_csv_export</code></td>
    <td><b>PASS</b></td>
    <td>SQLite hot backup, post-backup mutation, validated restore, and UTF-8 BOM CSV export for tasks and history.</td>
  </tr>
  <tr>
    <td><code>test_controller_modes_aot_compact_and_theme</code></td>
    <td><b>PASS</b></td>
    <td>PySide6 <code>AppController</code>, Always on Top flag toggling, compact mode logo &amp; quick-tick (&#10004;) bar, widget card <code>tick_btn</code> (&#10004;) completion, Full Mode navigation, Dark/Light themes, and Stop &amp; Save checkpointing.</td>
  </tr>
  <tr>
    <td><code>test_default_passwords_are_hashed_and_changeable</code></td>
    <td><b>PASS</b></td>
    <td>Default passwords (<code>beml12345</code>, <code>beml54321</code>), PBKDF2 hash storage, rejection of invalid inputs, and password rotation persistence.</td>
  </tr>
  <tr>
    <td><code>test_delete_activity_history_keeps_tasks_intact</code></td>
    <td><b>PASS</b></td>
    <td>History deletion wipes <code>activity_history</code> cleanly while leaving active tasks untouched.</td>
  </tr>
  <tr>
    <td><code>test_organization_reset_gives_fresh_project_without_demo_data</code></td>
    <td><b>PASS</b></td>
    <td>Full wipe of tasks, demo tasks, history, custom categories, logos, and backups; IDs reset to <code>TC-0001</code>; zero demo re-seeding on restart.</td>
  </tr>
  <tr>
    <td><b>Standalone <code>TaskCrew.exe</code> Smoke Verification</b></td>
    <td><b>PASS</b></td>
    <td><code>dist\TaskCrew.exe</code> launches cleanly offline and initializes <code>taskcrew.db</code> and default SVG logo automatically.</td>
  </tr>
</table>

<h1>10. Keyboard Shortcuts Quick Reference</h1>
<table>
  <tr>
    <th style="width:24%;">Shortcut</th>
    <th>Action</th>
  </tr>
  <tr><td><code>Ctrl + N</code></td><td>Open Add New Task dialog</td></tr>
  <tr><td><code>Ctrl + F</code></td><td>Focus task / history search input</td></tr>
  <tr><td><code>Ctrl + M</code></td><td>Switch between Floating Widget Mode and Full Application Mode</td></tr>
  <tr><td><code>Ctrl + T</code></td><td>Toggle Always on Top</td></tr>
  <tr><td><code>Ctrl + B</code></td><td>Create immediate local SQLite database backup</td></tr>
  <tr><td><code>F1</code></td><td>Open Keyboard Shortcuts reference dialog</td></tr>
</table>

<table width="100%" cellspacing="0" cellpadding="10" bgcolor="#0F172A" style="border:none; margin-top:16px;">
  <tr>
    <td bgcolor="#0F172A" align="center" style="border:none; color:#FFFFFF; font-size:10.5pt; font-weight:bold;">
      TASK CREW &ndash; Smart Offline Desktop To-Do Manager &nbsp;|&nbsp; <span style="color:#34D399;">Designed &amp; Developed by Ayush</span>
    </td>
  </tr>
</table>

</body>
</html>
"""


def generate_pdf(output_path: Path) -> Path:
    app = QApplication.instance() or QApplication([])
    logo_uri = _make_logo_data_uri()
    html = build_html(logo_uri)

    doc = QTextDocument()
    doc.setHtml(html)

    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(output_path))

    layout = QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4),
        QPageLayout.Orientation.Portrait,
        QMarginsF(14, 14, 14, 14),
        QPageLayout.Unit.Millimeter,
    )
    printer.setPageLayout(layout)

    doc.print_(printer)
    return output_path


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "TaskCrew_Complete_Project_Documentation.pdf"
    result = generate_pdf(out)
    print(f"PDF generated: {result} ({result.stat().st_size} bytes)")
