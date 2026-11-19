"""Marcador para las vistas que dependen de la cámara o del clasificador (próximas iteraciones)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class VistaPendiente(QWidget):
    def __init__(self, titulo: str, iteracion: str, contenido: list[str], parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 40, 40, 40)
        lay.addStretch(1)
        t = QLabel(titulo)
        t.setObjectName("titulo")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)
        s = QLabel(f"Se construye en la {iteracion}")
        s.setObjectName("suave")
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(s)
        c = QLabel("\n".join(f"•  {x}" for x in contenido))
        c.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c.setContentsMargins(0, 16, 0, 0)
        lay.addWidget(c)
        lay.addStretch(2)
