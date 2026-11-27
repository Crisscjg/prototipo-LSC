"""Clase base de las pantallas y distribución en dos columnas del diseño."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from lsc.fabrica import Sistema

if TYPE_CHECKING:
    from lsc.gui.app import VentanaPrincipal

ANCHO_PANEL_LATERAL = 360


class Vista(QWidget):
    titulo = ""
    subtitulo = ""
    usa_camara = False

    def __init__(self, ventana: "VentanaPrincipal") -> None:
        super().__init__()
        self.ventana = ventana

    @property
    def sistema(self) -> Sistema:
        return self.ventana.sistema

    # Ganchos que la ventana llama
    def set_sistema(self, sistema: Sistema) -> None: ...
    def al_mostrar(self, **_kwargs) -> None: ...
    def al_ocultar(self) -> None: ...
    def recibir_fotograma(self, imagen: QImage, resultado) -> None: ...
    def problema_camara(self, tipo: str, mensaje: str) -> None: ...

    # ------------------------------------------------------------------ #
    def _dos_columnas(self, ancho_derecha: int = ANCHO_PANEL_LATERAL) -> tuple[QVBoxLayout, QVBoxLayout]:
        """Columna principal (se estira) + panel lateral de ancho fijo, dentro de un área con scroll."""
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        contenido = QWidget()
        contenido.setObjectName("contenido")
        fila = QHBoxLayout(contenido)
        fila.setContentsMargins(24, 24, 24, 24)
        fila.setSpacing(24)
        izq_w, der_w = QWidget(), QWidget()
        der_w.setFixedWidth(ancho_derecha)
        izq = QVBoxLayout(izq_w)
        der = QVBoxLayout(der_w)
        for l in (izq, der):
            l.setContentsMargins(0, 0, 0, 0)
            l.setSpacing(16)
        fila.addWidget(izq_w, 1, Qt.AlignmentFlag.AlignTop)
        fila.addWidget(der_w, 0, Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(contenido)
        raiz.addWidget(scroll)
        self._scroll = scroll
        return izq, der

    def _una_columna(self) -> QVBoxLayout:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        contenido = QWidget()
        contenido.setObjectName("contenido")
        lay = QVBoxLayout(contenido)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(16)
        scroll.setWidget(contenido)
        raiz.addWidget(scroll)
        return lay
