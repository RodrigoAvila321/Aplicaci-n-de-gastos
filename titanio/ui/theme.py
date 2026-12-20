"""Paleta y hoja de estilos "Titanio": grafito, acero cepillado y cromo."""
from __future__ import annotations

import sys

BG = "#0D0F12"
PANEL_TOP = "#1A1E23"
PANEL_BOTTOM = "#14171B"
BORDER = "#2C3137"
BORDER_STRONG = "#39414A"
TRACK = "#23282E"
GRID = "#262B31"
TEXT = "#E8ECF0"
TEXT_2 = "#9AA3AD"
TEXT_3 = "#7D8691"
STEEL = "#8FB8DE"
WARN = "#F2A93B"
DANGER = "#FF6B5E"
OK = "#86DDBD"
SILVER = "#D7DDE3"

HEADING_FAMILY = "Avenir Next" if sys.platform == "darwin" else "DejaVu Sans"

STATE_BORDER = {"": BORDER, "warn": "#7A5420", "danger": "#8A3530", "ok": "#2E5A4B"}

QSS = f"""
QWidget {{ color: {TEXT}; font-size: 13px; }}
QMainWindow, QDialog, #Root {{ background: {BG}; }}
QStackedWidget, QScrollArea, #Page {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QLabel {{ background: transparent; }}
QLabel#Caption {{ color: {TEXT_2}; font-size: 12px; }}
QLabel#Muted {{ color: {TEXT_3}; font-size: 12px; }}
QLabel#Body {{ color: #C9D1D9; font-size: 14px; }}
QLabel#Value {{ font-family: "{HEADING_FAMILY}"; font-size: 28px; font-weight: 600; }}
QLabel#H2 {{ font-family: "{HEADING_FAMILY}"; font-size: 17px; font-weight: 600; }}
QLabel#Badge {{ color: #C9D1D9; background: #262B31; border-radius: 9px; padding: 2px 9px; font-size: 11px; font-weight: 600; }}
QLabel#Badge[state="warn"] {{ color: #1A1205; background: {WARN}; }}
QLabel#Badge[state="danger"] {{ color: #1A0705; background: {DANGER}; }}
QLabel#Badge[state="ok"] {{ color: #0B1F18; background: {OK}; }}
QLabel#Banner {{ color: {TEXT}; }}

QPushButton {{
    min-height: 40px; padding: 0 18px; border-radius: 10px; font-size: 14px; font-weight: 500;
    color: {TEXT}; border: 1px solid {BORDER_STRONG};
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2E343C, stop:1 #1E2328);
}}
QPushButton:hover {{ border-color: #55606B; }}
QPushButton:pressed {{ background: #1A1E23; }}
QPushButton:disabled {{ color: {TEXT_3}; background: #1A1D21; border-color: #2A2F35; }}
QPushButton#Primary {{
    color: #0D0F12; font-weight: 600; border: 1px solid #9FB4C8;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F1F4F7, stop:0.5 #CBD3DB, stop:1 #A9B4BF);
}}
QPushButton#Primary:hover {{ border-color: #FFFFFF; }}
QPushButton#Primary:disabled {{ color: {TEXT_3}; background: #262B31; border-color: {BORDER_STRONG}; }}
QPushButton#Danger {{ color: #FFD9D5; border-color: #8A3530; background: #2A1715; }}
QPushButton#Nav {{
    text-align: left; padding: 0 12px; min-height: 40px; border: none; background: transparent;
    color: {TEXT_2}; font-size: 14px;
}}
QPushButton#Nav:hover {{ color: {TEXT}; background: rgba(255,255,255,0.03); }}
QPushButton#Nav:checked {{
    color: #F2F5F8; font-weight: 500;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2C323A, stop:1 #20252B);
    border-top: 1px solid rgba(255,255,255,0.08);
}}
QPushButton#Link {{ border: none; background: transparent; color: {STEEL}; padding: 0; min-height: 24px; }}
QPushButton#Link:hover {{ color: #B9D4EC; }}

QProgressBar {{ background: {TRACK}; border: none; border-radius: 4px; min-height: 8px; max-height: 8px; text-align: center; }}
QProgressBar::chunk {{ border-radius: 4px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #5E7F9C, stop:0.7 {STEEL}, stop:1 #D3E5F4); }}
QProgressBar[state="warn"]::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #B9772A, stop:0.7 {WARN}, stop:1 #FFD28A); }}
QProgressBar[state="danger"]::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #B23A30, stop:0.7 {DANGER}, stop:1 #FFB3AA); }}
QProgressBar[state="goal"]::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7C858E, stop:0.6 {SILVER}, stop:1 #FFFFFF); }}
QProgressBar#Big {{ min-height: 10px; max-height: 10px; border-radius: 5px; }}
QProgressBar#Big::chunk {{ border-radius: 5px; }}

QLineEdit, QDateEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    min-height: 40px; padding: 0 12px; border-radius: 10px; font-size: 14px;
    border: 1px solid {BORDER_STRONG}; background: #0E1013; color: #F2F5F8;
    selection-background-color: #34506B;
}}
QLineEdit:focus, QDateEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {STEEL}; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{ background: #15181C; border: 1px solid {BORDER_STRONG}; selection-background-color: #1E2A36; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QCheckBox {{ spacing: 10px; color: #C9D1D9; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {BORDER_STRONG}; background: #0E1013; }}
QCheckBox::indicator:checked {{ background: {STEEL}; border-color: {STEEL}; }}

QTableWidget {{ background: transparent; border: none; gridline-color: transparent; font-size: 13px;
    selection-background-color: #1E2A36; selection-color: {TEXT}; outline: 0; }}
QTableWidget::item {{ border-bottom: 1px solid #22262B; padding: 0 8px; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {TEXT_3}; border: none; border-bottom: 1px solid {BORDER};
    padding: 6px 8px; font-size: 11px; font-weight: 600; }}
QTableCornerButton::section {{ background: transparent; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2E343B; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #2E343B; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; width: 0; height: 0; }}
QToolTip {{ background: #1E2328; color: {TEXT}; border: 1px solid {BORDER_STRONG}; padding: 6px; }}
QMessageBox QLabel {{ color: {TEXT}; }}
"""


def repolish(widget, state: str | None = None) -> None:
    """Cambia la propiedad 'state' y vuelve a aplicar el estilo."""
    if state is not None:
        widget.setProperty("state", state)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def state_for(ratio: float, threshold: float = 0.8) -> str:
    if ratio >= 1.0:
        return "danger"
    if ratio >= threshold:
        return "warn"
    return ""
