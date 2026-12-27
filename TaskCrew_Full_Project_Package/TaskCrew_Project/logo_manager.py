"""
Personal Logo Management System for TASK CREW.
Supports PNG, JPG, JPEG, and SVG images, local persistent storage,
default built-in SVG logo, crisp scaling/resizing, and QPixmap/QIcon rendering.
"""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image
from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from database import DatabaseManager
from utils import get_logo_dir

SUPPORTED_LOGO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".svg"}

DEFAULT_LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="tcGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#3B82F6"/>
      <stop offset="100%" stop-color="#10B981"/>
    </linearGradient>
  </defs>
  <rect x="6" y="6" width="116" height="116" rx="28" fill="url(#tcGrad)"/>
  <rect x="14" y="14" width="100" height="100" rx="22" fill="#0F172A" fill-opacity="0.22"/>
  <path d="M38 66 L55 83 L92 44" fill="none" stroke="#FFFFFF" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="94" cy="88" r="7" fill="#FFFFFF" fill-opacity="0.9"/>
</svg>
"""


class LogoManager:
    """Handles personal logo upload, persistence, replacement, resizing, and rendering."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.logo_dir = get_logo_dir()
        self.default_svg_path = self.logo_dir / "default_taskcrew_logo.svg"
        self._ensure_default_logo()

    def _ensure_default_logo(self) -> None:
        if not self.default_svg_path.exists():
            self.default_svg_path.write_text(DEFAULT_LOGO_SVG, encoding="utf-8")

    def get_logo_size(self) -> int:
        raw = self.db.get_setting("logo_size", "36")
        try:
            size = int(raw)
        except ValueError:
            size = 36
        return max(20, min(96, size))

    def set_logo_size(self, size: int) -> int:
        clamped = max(20, min(96, int(size)))
        self.db.set_setting("logo_size", str(clamped))
        return clamped

    def get_custom_logo_path(self) -> Optional[Path]:
        raw = self.db.get_setting("logo_path", "").strip()
        if not raw:
            return None
        path = Path(raw)
        if path.exists() and path.is_file():
            return path
        candidate = self.logo_dir / path.name
        if candidate.exists() and candidate.is_file():
            return candidate
        return None

    def has_custom_logo(self) -> bool:
        return self.get_custom_logo_path() is not None

    def get_active_logo_path(self) -> Path:
        custom = self.get_custom_logo_path()
        if custom:
            return custom
        self._ensure_default_logo()
        return self.default_svg_path

    def upload_logo(self, source_file: str | Path) -> Tuple[bool, str, Optional[Path]]:
        """
        Validate and copy an uploaded PNG/JPG/JPEG/SVG logo into local assets/logos.
        Replaces any previous custom logo and persists the path in SQLite settings.
        """
        src = Path(source_file)
        if not src.exists() or not src.is_file():
            return False, "Selected file does not exist.", None

        ext = src.suffix.lower()
        if ext not in SUPPORTED_LOGO_EXTENSIONS:
            return (
                False,
                f"Unsupported format '{ext}'. Supported formats: PNG, JPG, JPEG, SVG.",
                None,
            )

        try:
            if ext == ".svg":
                svg_bytes = src.read_bytes()
                renderer = QSvgRenderer(QByteArray(svg_bytes))
                if not renderer.isValid():
                    return False, "Invalid or corrupted SVG file.", None
            else:
                with Image.open(src) as img:
                    img.verify()

            old_custom = self.get_custom_logo_path()

            unique_name = f"user_logo_{uuid.uuid4().hex[:8]}{ext}"
            dest = self.logo_dir / unique_name

            if ext == ".svg":
                shutil.copy2(src, dest)
            else:
                with Image.open(src) as img:
                    if img.mode not in ("RGBA", "RGB"):
                        img = img.convert("RGBA")
                    max_dim = 512
                    if img.width > max_dim or img.height > max_dim:
                        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                    if ext in (".jpg", ".jpeg"):
                        if img.mode == "RGBA":
                            bg = Image.new("RGB", img.size, (255, 255, 255))
                            bg.paste(img, mask=img.split()[3])
                            img = bg
                        img.save(dest, format="JPEG", quality=95)
                    else:
                        img.save(dest, format="PNG")

            self.db.set_setting("logo_path", str(dest))

            if old_custom and old_custom != dest and old_custom.parent == self.logo_dir:
                try:
                    old_custom.unlink()
                except OSError:
                    pass

            return True, "Personal logo uploaded and saved.", dest
        except Exception as exc:
            return False, f"Failed to load logo image: {exc}", None

    def reset_to_default(self) -> None:
        """Remove custom logo and revert to the default Task Crew SVG logo."""
        old_custom = self.get_custom_logo_path()
        self.db.set_setting("logo_path", "")
        if old_custom and old_custom.parent == self.logo_dir and old_custom != self.default_svg_path:
            try:
                old_custom.unlink()
            except OSError:
                pass

    def get_pixmap(self, size: Optional[int] = None, rounded: bool = True) -> QPixmap:
        """Render the active logo crisply at the requested pixel size."""
        target = size if size is not None else self.get_logo_size()
        target = max(16, int(target))
        logo_path = self.get_active_logo_path()

        pixmap = QPixmap(target, target)
        pixmap.fill(Qt.GlobalColor.transparent)

        if logo_path.suffix.lower() == ".svg":
            renderer = QSvgRenderer(str(logo_path))
            if renderer.isValid():
                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                renderer.render(painter)
                painter.end()
                return pixmap

        src_pix = QPixmap(str(logo_path))
        if src_pix.isNull():
            renderer = QSvgRenderer(QByteArray(DEFAULT_LOGO_SVG.encode("utf-8")))
            painter = QPainter(pixmap)
            renderer.render(painter)
            painter.end()
            return pixmap

        scaled = src_pix.scaled(
            QSize(target, target),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding if rounded else Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        if scaled.width() != target or scaled.height() != target:
            x = max(0, (scaled.width() - target) // 2)
            y = max(0, (scaled.height() - target) // 2)
            scaled = scaled.copy(x, y, min(target, scaled.width()), min(target, scaled.height()))

        if not rounded:
            return scaled

        from PySide6.QtGui import QPainterPath

        out = QPixmap(target, target)
        out.fill(Qt.GlobalColor.transparent)
        painter = QPainter(out)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        path = QPainterPath()
        radius = max(4.0, target * 0.22)
        path.addRoundedRect(0, 0, target, target, radius, radius)
        painter.setClipPath(path)
        draw_x = (target - scaled.width()) // 2
        draw_y = (target - scaled.height()) // 2
        painter.drawPixmap(draw_x, draw_y, scaled)
        painter.end()
        return out

    def get_app_icon(self) -> QIcon:
        """Return multi-resolution QIcon for window and system tray."""
        icon = QIcon()
        for sz in (16, 24, 32, 48, 64):
            icon.addPixmap(self.get_pixmap(sz, rounded=True))
        return icon
