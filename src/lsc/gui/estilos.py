"""Colores y hoja de estilos de la aplicación."""
from __future__ import annotations

from PySide6.QtGui import QColor

ACENTO = "#2457c5"
ACENTO_SUAVE = "#e3ebfb"
ACEPTADA = "#1a7f37"
ACEPTADA_SUAVE = "#dcf3e3"
RECHAZADA = "#b42318"
RECHAZADA_SUAVE = "#fbe3e1"
TEXTO = "#1f2328"
TEXTO_SUAVE = "#656d76"
BORDE = "#d0d7de"
FONDO = "#f6f8fa"
SUPERFICIE = "#ffffff"


def color(hex_: str) -> QColor:
    return QColor(hex_)


HOJA = f"""
QMainWindow, QWidget#fondo {{ background: {FONDO}; }}
QWidget {{ color: {TEXTO}; font-size: 10pt; }}
QTabWidget::pane {{ border: 1px solid {BORDE}; border-radius: 6px; background: {SUPERFICIE}; top: -1px; }}
QTabBar::tab {{
    background: transparent; padding: 8px 16px; margin-right: 2px;
    border: 1px solid transparent; border-top-left-radius: 6px; border-top-right-radius: 6px;
    color: {TEXTO_SUAVE};
}}
QTabBar::tab:selected {{ background: {SUPERFICIE}; border-color: {BORDE}; border-bottom-color: {SUPERFICIE}; color: {TEXTO}; font-weight: 600; }}
QTabBar::tab:hover:!selected {{ color: {TEXTO}; }}
QGroupBox {{
    border: 1px solid {BORDE}; border-radius: 6px; margin-top: 14px; padding: 10px 8px 8px 8px;
    background: {SUPERFICIE}; font-weight: 600;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {TEXTO_SUAVE}; }}
QPushButton {{
    background: {SUPERFICIE}; border: 1px solid {BORDE}; border-radius: 6px; padding: 6px 14px;
}}
QPushButton:hover {{ background: {FONDO}; }}
QPushButton#primario {{ background: {ACENTO}; color: white; border-color: {ACENTO}; font-weight: 600; }}
QPushButton#primario:hover {{ background: #1d48a6; }}
QLineEdit, QPlainTextEdit, QListWidget, QTableWidget {{
    background: {SUPERFICIE}; border: 1px solid {BORDE}; border-radius: 6px; padding: 4px;
    selection-background-color: {ACENTO_SUAVE}; selection-color: {TEXTO};
}}
QLineEdit:focus {{ border-color: {ACENTO}; }}
QHeaderView::section {{
    background: {FONDO}; border: none; border-bottom: 1px solid {BORDE}; border-right: 1px solid {BORDE};
    padding: 4px 6px; font-weight: 600; color: {TEXTO_SUAVE};
}}
QTableWidget {{ gridline-color: #eaeef2; }}
QLabel#titulo {{ font-size: 13pt; font-weight: 600; }}
QLabel#suave {{ color: {TEXTO_SUAVE}; }}
QLabel#resultado {{ font-size: 13pt; font-weight: 700; padding: 6px 12px; border-radius: 6px; }}
QStatusBar {{ color: {TEXTO_SUAVE}; }}
"""
