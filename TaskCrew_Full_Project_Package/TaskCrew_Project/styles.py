"""
Qt Stylesheets and Color Palettes for TASK CREW.
Provides modern Dark (default) and Light themes with clean typography,
rounded corners, smooth hover states, and low-overhead styling.
"""

from __future__ import annotations

from typing import Dict

DARK_PALETTE: Dict[str, str] = {
    "bg_window": "#0B1120",
    "bg_sidebar": "#0F172A",
    "bg_surface": "#131C2E",
    "bg_card": "#192438",
    "bg_card_hover": "#1F2D45",
    "bg_input": "#0F172A",
    "border": "#263349",
    "border_focus": "#3B82F6",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "accent": "#3B82F6",
    "accent_hover": "#2563EB",
    "accent_soft": "rgba(59, 130, 246, 0.16)",
    "success": "#10B981",
    "success_hover": "#059669",
    "success_soft": "rgba(16, 185, 129, 0.16)",
    "warning": "#F59E0B",
    "warning_soft": "rgba(245, 158, 11, 0.16)",
    "danger": "#EF4444",
    "danger_hover": "#DC2626",
    "danger_soft": "rgba(239, 68, 68, 0.16)",
    "purple": "#8B5CF6",
    "scrollbar": "#293548",
    "scrollbar_hover": "#3E4E68",
}

LIGHT_PALETTE: Dict[str, str] = {
    "bg_window": "#F1F5F9",
    "bg_sidebar": "#FFFFFF",
    "bg_surface": "#F8FAFC",
    "bg_card": "#FFFFFF",
    "bg_card_hover": "#F8FAFC",
    "bg_input": "#FFFFFF",
    "border": "#CBD5E1",
    "border_focus": "#2563EB",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "accent": "#2563EB",
    "accent_hover": "#1D4ED8",
    "accent_soft": "rgba(37, 99, 235, 0.12)",
    "success": "#059669",
    "success_hover": "#047857",
    "success_soft": "rgba(5, 150, 105, 0.12)",
    "warning": "#D97706",
    "warning_soft": "rgba(217, 119, 6, 0.12)",
    "danger": "#DC2626",
    "danger_hover": "#B91C1C",
    "danger_soft": "rgba(220, 38, 38, 0.12)",
    "purple": "#7C3AED",
    "scrollbar": "#CBD5E1",
    "scrollbar_hover": "#94A3B8",
}


def get_palette(theme: str) -> Dict[str, str]:
    return LIGHT_PALETTE if str(theme).lower() == "light" else DARK_PALETTE


def build_stylesheet(theme: str = "dark") -> str:
    p = get_palette(theme)
    return f"""
    QWidget {{
        font-family: "Segoe UI", "Inter", Arial, sans-serif;
        font-size: 13px;
        color: {p["text_primary"]};
    }}

    QMainWindow, QDialog {{
        background-color: {p["bg_window"]};
    }}

    QFrame#WidgetRoot {{
        background-color: {p["bg_window"]};
        border: 1px solid {p["border"]};
        border-radius: 14px;
    }}

    QFrame#WidgetHeader, QFrame#AppHeader {{
        background-color: {p["bg_sidebar"]};
        border-bottom: 1px solid {p["border"]};
    }}

    QFrame#WidgetHeader {{
        border-top-left-radius: 14px;
        border-top-right-radius: 14px;
    }}

    QFrame#Sidebar {{
        background-color: {p["bg_sidebar"]};
        border-right: 1px solid {p["border"]};
    }}

    QFrame#Card, QFrame#StatCard, QFrame#TaskCard, QFrame#TimelineCard, QFrame#SettingsGroup {{
        background-color: {p["bg_card"]};
        border: 1px solid {p["border"]};
        border-radius: 12px;
    }}

    QFrame#TaskCard:hover {{
        background-color: {p["bg_card_hover"]};
        border: 1px solid {p["accent"]};
    }}

    QFrame#TaskCardCompleted {{
        background-color: {p["bg_surface"]};
        border: 1px solid {p["border"]};
        border-radius: 12px;
    }}

    QLabel#TitleLarge {{
        font-size: 20px;
        font-weight: 700;
        color: {p["text_primary"]};
    }}

    QLabel#SectionTitle {{
        font-size: 15px;
        font-weight: 600;
        color: {p["text_primary"]};
    }}

    QLabel#BrandTitle {{
        font-size: 15px;
        font-weight: 700;
        letter-spacing: 0.6px;
        color: {p["text_primary"]};
    }}

    QLabel#MutedText {{
        font-size: 12px;
        color: {p["text_secondary"]};
    }}

    QLabel#SubtleText {{
        font-size: 11px;
        color: {p["text_muted"]};
    }}

    QLabel#StatNumber {{
        font-size: 26px;
        font-weight: 700;
        color: {p["text_primary"]};
    }}

    QPushButton {{
        background-color: {p["bg_card"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 8px;
        padding: 7px 14px;
        font-weight: 500;
    }}

    QPushButton:hover {{
        background-color: {p["bg_card_hover"]};
        border-color: {p["accent"]};
    }}

    QPushButton:pressed {{
        background-color: {p["bg_surface"]};
    }}

    QPushButton:disabled {{
        color: {p["text_muted"]};
        border-color: {p["border"]};
    }}

    QPushButton#PrimaryButton {{
        background-color: {p["accent"]};
        color: #FFFFFF;
        border: 1px solid {p["accent"]};
        font-weight: 600;
    }}

    QPushButton#PrimaryButton:hover {{
        background-color: {p["accent_hover"]};
        border-color: {p["accent_hover"]};
    }}

    QPushButton#DangerButton {{
        background-color: {p["danger_soft"]};
        color: {p["danger"]};
        border: 1px solid {p["danger"]};
        font-weight: 600;
    }}

    QPushButton#DangerButton:hover {{
        background-color: {p["danger"]};
        color: #FFFFFF;
    }}

    QPushButton#CompleteBtn {{
        background-color: {p["success_soft"]};
        color: {p["success"]};
        border: 1px solid {p["success"]};
        border-radius: 8px;
        padding: 4px 8px;
        font-weight: 700;
        font-size: 13px;
    }}

    QPushButton#CompleteBtn:hover {{
        background-color: {p["success"]};
        color: #FFFFFF;
    }}

    QPushButton#ReopenBtn {{
        background-color: {p["danger_soft"]};
        color: {p["danger"]};
        border: 1px solid {p["danger"]};
        border-radius: 8px;
        padding: 4px 8px;
        font-weight: 700;
        font-size: 12px;
    }}

    QPushButton#ReopenBtn:hover {{
        background-color: {p["danger"]};
        color: #FFFFFF;
    }}

    QPushButton#IconBtn {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 7px;
        padding: 4px 7px;
        color: {p["text_secondary"]};
        font-weight: 600;
    }}

    QPushButton#IconBtn:hover {{
        background-color: {p["bg_card_hover"]};
        border-color: {p["border"]};
        color: {p["text_primary"]};
    }}

    QPushButton#NavButton {{
        text-align: left;
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 10px 14px;
        color: {p["text_secondary"]};
        font-size: 13px;
        font-weight: 500;
    }}

    QPushButton#NavButton:hover {{
        background-color: {p["bg_card"]};
        color: {p["text_primary"]};
    }}

    QPushButton#NavButton[active="true"] {{
        background-color: {p["accent_soft"]};
        color: {p["accent"]};
        border: 1px solid {p["accent"]};
        font-weight: 600;
    }}

    QPushButton#ChipButton {{
        background-color: {p["bg_surface"]};
        color: {p["text_secondary"]};
        border: 1px solid {p["border"]};
        border-radius: 14px;
        padding: 4px 12px;
        font-size: 12px;
    }}

    QPushButton#ChipButton:hover {{
        border-color: {p["accent"]};
        color: {p["text_primary"]};
    }}

    QPushButton#ChipButton:checked {{
        background-color: {p["accent"]};
        color: #FFFFFF;
        border-color: {p["accent"]};
        font-weight: 600;
    }}

    QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QDateTimeEdit, QDateEdit, QSpinBox {{
        background-color: {p["bg_input"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 8px;
        padding: 7px 10px;
        selection-background-color: {p["accent"]};
    }}

    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDateTimeEdit:focus, QSpinBox:focus {{
        border: 1px solid {p["border_focus"]};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {p["bg_card"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        selection-background-color: {p["accent"]};
        selection-color: #FFFFFF;
    }}

    QProgressBar {{
        background-color: {p["bg_input"]};
        border: 1px solid {p["border"]};
        border-radius: 7px;
        text-align: center;
        height: 14px;
        color: {p["text_primary"]};
        font-size: 11px;
        font-weight: 600;
    }}

    QProgressBar::chunk {{
        background-color: {p["success"]};
        border-radius: 6px;
    }}

    QCheckBox {{
        spacing: 8px;
        color: {p["text_primary"]};
    }}

    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 5px;
        border: 1px solid {p["border"]};
        background-color: {p["bg_input"]};
    }}

    QCheckBox::indicator:checked {{
        background-color: {p["accent"]};
        border-color: {p["accent"]};
    }}

    QSlider::groove:horizontal {{
        height: 6px;
        background: {p["border"]};
        border-radius: 3px;
    }}

    QSlider::handle:horizontal {{
        background: {p["accent"]};
        width: 16px;
        height: 16px;
        margin: -5px 0;
        border-radius: 8px;
    }}

    QScrollArea {{
        border: none;
        background-color: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}

    QScrollBar::handle:vertical {{
        background: {p["scrollbar"]};
        min-height: 28px;
        border-radius: 4px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {p["scrollbar_hover"]};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 2px;
    }}

    QScrollBar::handle:horizontal {{
        background: {p["scrollbar"]};
        min-width: 28px;
        border-radius: 4px;
    }}

    QMenu {{
        background-color: {p["bg_card"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 8px;
        padding: 5px;
    }}

    QMenu::item {{
        padding: 6px 18px;
        border-radius: 5px;
    }}

    QMenu::item:selected {{
        background-color: {p["accent"]};
        color: #FFFFFF;
    }}

    QToolTip {{
        background-color: {p["bg_card"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 6px;
        padding: 4px 8px;
    }}
    """
