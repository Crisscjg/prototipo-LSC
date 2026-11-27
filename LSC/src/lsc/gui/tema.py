"""Sistema visual tomado del diseño en Figma (colores, tipografía, hoja de estilos)."""
from __future__ import annotations

from PySide6.QtGui import QColor

# Colores
PRIMARIO = "#0f766e"          # verde azulado: botones, estado actual, barras
PRIMARIO_HOVER = "#0d6660"
PRIMARIO_SUAVE = "#e3f2ef"    # fondo de navegación activa, fichas en vocabulario
PRIMARIO_BORDE = "#7cc4b8"
EXITO = "#15803d"
EXITO_SUAVE = "#dcf3e3"
ERROR = "#b42318"
ERROR_SUAVE = "#fbe4e2"
AVISO = "#b45309"
AVISO_SUAVE = "#fdf3dc"
TEXTO = "#111827"
TEXTO_SUAVE = "#6b7280"
TEXTO_TENUE = "#9ca3af"
BORDE = "#e5e7eb"
FONDO = "#f3f4f6"
SUPERFICIE = "#ffffff"
SUPERFICIE_2 = "#f8f9fa"      # recuadros dentro de tarjetas
VIDEO_FONDO = "#0b0f14"
VIDEO_PUNTOS = "#34d399"

FUENTE = '"Inter", "Segoe UI", "Helvetica Neue", Arial, sans-serif'
MONO = '"JetBrains Mono", "Cascadia Mono", Consolas, "DejaVu Sans Mono", monospace'

# Variantes de chip: (fondo, texto)
CHIPS = {
    "neutro": (FONDO, "#4b5563"),
    "primario": (PRIMARIO_SUAVE, PRIMARIO),
    "exito": (EXITO_SUAVE, EXITO),
    "error": (ERROR_SUAVE, ERROR),
    "aviso": (AVISO_SUAVE, AVISO),
}


def color(hex_: str) -> QColor:
    return QColor(hex_)


def _chips_qss() -> str:
    reglas = []
    for nombre, (fondo, texto) in CHIPS.items():
        reglas.append(
            f'QLabel[chip="{nombre}"] {{ background: {fondo}; color: {texto}; border-radius: 10px;'
            f" padding: 3px 10px; min-height: 16px; font-size: 9pt; font-weight: 600; }}"
        )
    return "\n".join(reglas)


HOJA = f"""
* {{ font-family: {FUENTE}; }}
QWidget {{ color: {TEXTO}; font-size: 10pt; }}
QMainWindow, QWidget#raiz {{ background: {FONDO}; }}
QScrollArea, QScrollArea > QWidget > QWidget#contenido {{ background: {FONDO}; border: none; }}
QToolTip {{ background: {TEXTO}; color: white; border: none; padding: 4px 8px; }}

/* Barra lateral */
QFrame#barraLateral {{ background: {SUPERFICIE}; border-right: 1px solid {BORDE}; }}
QLabel#logo {{ background: {PRIMARIO}; color: white; border-radius: 8px; font-weight: 700; font-size: 10pt; }}
QLabel#marca {{ font-size: 12pt; font-weight: 700; }}
QLabel#marcaSub {{ color: {TEXTO_SUAVE}; font-size: 9pt; }}
QLabel#seccion {{ color: {TEXTO_SUAVE}; font-size: 8pt; font-weight: 700; letter-spacing: 0.5px; }}
QPushButton[nav="true"] {{
    text-align: left; padding: 0 12px 0 30px; border: none; border-radius: 8px; background: transparent;
    color: #4b5563; font-size: 10.5pt; min-height: 40px;
}}
QPushButton[nav="true"]:hover {{ background: {SUPERFICIE_2}; }}
QPushButton[nav="true"]:checked {{ background: {PRIMARIO_SUAVE}; color: {PRIMARIO}; font-weight: 600; }}
QFrame#aviso {{ background: {AVISO_SUAVE}; border-radius: 10px; }}
QLabel#avisoTitulo {{ color: {AVISO}; font-size: 9pt; font-weight: 600; }}
QLabel#avisoValor {{ font-size: 11pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#avisoTexto {{ color: {TEXTO_SUAVE}; font-size: 8.5pt; }}

/* Encabezado */
QFrame#encabezado {{ background: {SUPERFICIE}; border-bottom: 1px solid {BORDE}; }}
QLabel#titulo {{ font-size: 15pt; font-weight: 700; }}
QLabel#subtitulo {{ color: {TEXTO_SUAVE}; font-size: 9.5pt; }}

/* Tarjetas */
QFrame#tarjeta {{ background: {SUPERFICIE}; border: 1px solid {BORDE}; border-radius: 12px; }}
QFrame#tarjeta[resaltada="true"] {{ border: 2px solid {PRIMARIO}; }}
QLabel#tarjetaTitulo {{ font-size: 11pt; font-weight: 600; }}
QLabel#suave {{ color: {TEXTO_SUAVE}; }}
QLabel#nota {{ color: {TEXTO_SUAVE}; font-size: 8.5pt; }}
QLabel#etiquetaDato {{ color: {TEXTO_SUAVE}; }}
QLabel#valorDato {{ font-weight: 600; }}
QLabel#recuadro {{ background: {SUPERFICIE_2}; border-radius: 8px; padding: 12px 14px; font-family: {MONO}; font-size: 9.5pt; }}
QFrame#banner {{ background: {AVISO_SUAVE}; border-radius: 10px; }}
{_chips_qss()}

/* Botones */
QPushButton {{
    background: {SUPERFICIE}; border: 1px solid {BORDE}; border-radius: 8px; padding: 9px 16px;
    font-weight: 600; font-size: 10.5pt; color: {TEXTO};
}}
QPushButton:hover {{ background: {SUPERFICIE_2}; }}
QPushButton:disabled {{ color: {TEXTO_TENUE}; }}
QPushButton[primario="true"] {{ background: {PRIMARIO}; border-color: {PRIMARIO}; color: white; }}
QPushButton[primario="true"]:hover {{ background: {PRIMARIO_HOVER}; }}
QPushButton[primario="true"]:disabled {{ background: #9fc9c3; border-color: #9fc9c3; }}

/* Opciones tipo chip (seleccionables) */
QPushButton[opcion="true"] {{
    background: {FONDO}; border: none; border-radius: 10px; padding: 4px 11px; min-height: 16px;
    font-size: 9pt; font-weight: 600; color: #4b5563;
}}
QPushButton[opcion="true"]:checked {{ background: {PRIMARIO_SUAVE}; color: {PRIMARIO}; }}
QPushButton[opcion="true"]:hover:!checked {{ background: {BORDE}; }}

/* Fichas del abecedario */
QPushButton[ficha="true"] {{
    background: {SUPERFICIE}; border: 1px solid {BORDE}; border-radius: 8px; padding: 0;
}}
QPushButton[ficha="true"][vocabulario="true"] {{ background: {PRIMARIO_SUAVE}; border: 1.5px solid {PRIMARIO}; }}
QPushButton[ficha="true"]:checked {{ background: {PRIMARIO}; border: 1.5px solid {PRIMARIO}; }}
QPushButton[ficha="true"]:hover:!checked {{ border-color: {PRIMARIO_BORDE}; }}

/* Campos */
QLineEdit, QComboBox {{
    background: {SUPERFICIE}; border: 1px solid {BORDE}; border-radius: 8px; padding: 8px 12px; font-size: 10.5pt;
}}
QLineEdit:focus, QComboBox:focus {{ border: 1.5px solid {PRIMARIO}; }}
QLineEdit#cadena {{ font-family: {MONO}; letter-spacing: 2px; border: 1.5px solid {PRIMARIO}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1.5px solid {TEXTO_TENUE}; background: white; }}
QCheckBox::indicator:checked {{ background: {PRIMARIO}; border-color: {PRIMARIO}; image: none; }}

/* Barras de progreso */
QProgressBar {{ background: {BORDE}; border: none; border-radius: 4px; max-height: 8px; min-height: 8px; }}
QProgressBar::chunk {{ background: {PRIMARIO}; border-radius: 4px; }}
QProgressBar[variante="exito"]::chunk {{ background: {EXITO}; }}
QProgressBar[variante="aviso"]::chunk {{ background: {AVISO}; }}

/* Tablas */
QTableWidget {{ background: {SUPERFICIE}; border: 1px solid {BORDE}; border-radius: 8px; gridline-color: {BORDE}; }}
QTableWidget::item {{ padding: 0 4px; }}
QHeaderView::section {{
    background: {SUPERFICIE_2}; border: none; border-bottom: 1px solid {BORDE}; padding: 6px;
    font-weight: 600; color: {TEXTO};
}}
QTableCornerButton::section {{ background: {SUPERFICIE_2}; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #d1d5db; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #d1d5db; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
"""

# Alias usados por el diagrama del AFD
ACENTO = PRIMARIO
ACENTO_SUAVE = PRIMARIO_SUAVE
ACEPTADA = EXITO
ACEPTADA_SUAVE = EXITO_SUAVE
RECHAZADA = ERROR
RECHAZADA_SUAVE = ERROR_SUAVE


def icono_check() -> str:
    """Crea (una vez) el ✓ blanco de las casillas marcadas y devuelve su ruta para la hoja de estilos."""
    import tempfile
    from pathlib import Path

    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QPainter, QPen, QPixmap

    ruta = Path(tempfile.gettempdir()) / "lsc_check_v1.png"
    if not ruta.exists():
        pix = QPixmap(32, 32)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(color("#ffffff"), 4.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline([QPointF(8, 16.5), QPointF(13.5, 22), QPointF(24, 10)])
        p.end()
        pix.save(str(ruta))
    return ruta.as_posix()


def hoja_completa() -> str:
    return HOJA + f"\nQCheckBox::indicator:checked {{ image: url({icono_check()}); }}\n"
