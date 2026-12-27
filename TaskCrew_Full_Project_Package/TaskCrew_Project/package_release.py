"""
Creates clean distribution ZIP archives for TASK CREW:
1. release/TaskCrew_Organization_Offline_Ready.zip
   - Standalone TaskCrew.exe + offline installer + guide + project PDF (no Python/internet needed)
2. release/TaskCrew_Full_Project_Package.zip
   - Complete updated source code + tests + scripts + standalone exe + PDF documentation
"""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RELEASE_DIR = ROOT / "release"


def build_offline_org_zip() -> Path:
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RELEASE_DIR / "TaskCrew_Organization_Offline_Ready.zip"

    files = [
        (ROOT / "dist" / "TaskCrew.exe", "TaskCrew.exe"),
        (ROOT / "Install_TaskCrew.bat", "Install_TaskCrew.bat"),
        (ROOT / "Uninstall_TaskCrew.bat", "Uninstall_TaskCrew.bat"),
        (ROOT / "OFFLINE_INSTALL_GUIDE.txt", "OFFLINE_INSTALL_GUIDE.txt"),
        (ROOT / "TaskCrew_Complete_Project_Documentation.pdf", "TaskCrew_Complete_Project_Documentation.pdf"),
    ]

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for src, arcname in files:
            if not src.exists():
                raise FileNotFoundError(f"Required release file missing: {src}")
            zf.write(src, arcname=arcname)
    return zip_path


def build_full_project_zip() -> Path:
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RELEASE_DIR / "TaskCrew_Full_Project_Package.zip"

    exclude_dirs = {".venv", "build", "__pycache__", "release", ".git", ".pytest_cache"}
    exclude_exts = {".pyc", ".pyo"}

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT)
            if any(part in exclude_dirs for part in rel.parts):
                continue
            if path.suffix.lower() in exclude_exts:
                continue
            zf.write(path, arcname=str(Path("TaskCrew_Project") / rel))
    return zip_path


if __name__ == "__main__":
    org_zip = build_offline_org_zip()
    full_zip = build_full_project_zip()
    print(f"ORG_ZIP={org_zip} ({org_zip.stat().st_size / (1024 * 1024):.2f} MB)")
    print(f"FULL_ZIP={full_zip} ({full_zip.stat().st_size / (1024 * 1024):.2f} MB)")
