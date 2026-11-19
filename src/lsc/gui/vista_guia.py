"""Guía de señas (CU02 · RF17).

Muestra el abecedario del vocabulario (indicando cuáles son estáticas y se
reconocen), la descripción de cada letra y las palabras del diccionario con
instrucciones de cómo deletrearlas frente a la cámara.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHeaderView,
    QLabel,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from lsc.config import ruta_proyecto
from lsc.fabrica import Sistema
from lsc.gui import estilos as E

FPS_REFERENCIA = 30


class VistaGuia(QWidget):
    def __init__(self, sistema: Sistema, parent=None) -> None:
        super().__init__(parent)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(12, 12, 12, 12)
        raiz.setSpacing(10)

        divisor = QSplitter(Qt.Orientation.Horizontal)

        caja_letras = QGroupBox("Abecedario")
        ll = QVBoxLayout(caja_letras)
        self.lista = _tabla(["Letra", "Tipo"])
        self.lista.setMinimumWidth(230)
        self.lista.currentCellChanged.connect(self._letra_seleccionada)
        ll.addWidget(self.lista)
        self.lbl_conteo = QLabel()
        self.lbl_conteo.setObjectName("suave")
        self.lbl_conteo.setWordWrap(True)
        ll.addWidget(self.lbl_conteo)
        divisor.addWidget(caja_letras)

        caja_det = QGroupBox("Detalle")
        dl = QVBoxLayout(caja_det)
        self.lbl_letra = QLabel()
        self.lbl_letra.setStyleSheet("font-size: 40pt; font-weight: 700;")
        self.lbl_tipo = QLabel()
        self.lbl_imagen = QLabel()
        self.lbl_imagen.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_imagen.setMinimumHeight(160)
        self.lbl_desc = QLabel()
        self.lbl_desc.setWordWrap(True)
        self.lbl_desc.setAlignment(Qt.AlignmentFlag.AlignTop)
        dl.addWidget(self.lbl_letra)
        dl.addWidget(self.lbl_tipo)
        dl.addWidget(self.lbl_imagen)
        dl.addWidget(self.lbl_desc, 1)
        divisor.addWidget(caja_det)

        caja_pal = QGroupBox("Palabras y cómo deletrearlas")
        pl = QVBoxLayout(caja_pal)
        self.lbl_instr = QLabel()
        self.lbl_instr.setWordWrap(True)
        pl.addWidget(self.lbl_instr)
        self.lista_palabras = _tabla(["Palabra", "Letras (en orden)", "N.º"])
        pl.addWidget(self.lista_palabras, 1)
        divisor.addWidget(caja_pal)

        divisor.setStretchFactor(0, 1)
        divisor.setStretchFactor(1, 2)
        divisor.setStretchFactor(2, 2)
        raiz.addWidget(divisor)
        self.set_sistema(sistema)

    def set_sistema(self, sistema: Sistema) -> None:
        self._sistema = sistema
        vocab = sistema.vocabulario
        self.lista.setRowCount(0)
        for s in vocab.senas:
            estatica = s.tipo == "estatica"
            _fila(self.lista, [s.id, "estática" if estatica else "dinámica (excluida)"],
                  apagada=not estatica, dato=s.id)
        self.lbl_conteo.setText(
            f"{len(vocab.estaticas)} estáticas (se reconocen) · {len(vocab.dinamicas)} dinámicas (excluidas)"
        )
        if self.lista.rowCount():
            self.lista.setCurrentCell(0, 0)

        c = sistema.config["estabilizador"]
        seg_letra = c["fotogramas"] / FPS_REFERENCIA
        seg_fin = c["fotogramas_fin"] / FPS_REFERENCIA
        if sistema.afd.simbolo_fin:
            instr = (
                f"1. Sostenga cada letra unos {seg_letra:.1f} s hasta que se confirme.\n"
                f"2. Pase directamente a la siguiente letra.\n"
                f"3. Al terminar, baje la mano unos {seg_fin:.1f} s: eso envía el fin de palabra ({sistema.afd.simbolo_fin}).\n"
                "Bajar la mano un momento entre letras no cambia nada (∅)."
            )
        else:
            instr = f"Sostenga cada letra unos {seg_letra:.1f} s hasta que se confirme."
        self.lbl_instr.setText(instr + f"\n(Tiempos aproximados a {FPS_REFERENCIA} fotogramas por segundo.)")
        self.lista_palabras.setRowCount(0)
        if sistema.generacion is not None:
            for p in sistema.generacion.palabras:
                _fila(self.lista_palabras, ["".join(p), "  ·  ".join(p), str(len(p))])
        else:
            _fila(self.lista_palabras, ["—", "Modo manual: el AFD se define en config/afd.json", ""])

    def _letra_seleccionada(self, fila: int, *_args) -> None:
        item = self.lista.item(fila, 0)
        if item is None:
            return
        s = self._sistema.vocabulario.obtener(item.data(Qt.ItemDataRole.UserRole))
        self.lbl_letra.setText(s.id)
        if s.tipo == "estatica":
            self.lbl_tipo.setText("Estática: forma parte del alfabeto Σ del AFD")
            self.lbl_tipo.setStyleSheet(f"color: {E.ACEPTADA};")
        else:
            self.lbl_tipo.setText("Dinámica: tiene movimiento, fuera del alcance de esta versión")
            self.lbl_tipo.setStyleSheet(f"color: {E.TEXTO_SUAVE};")
        self.lbl_imagen.clear()
        if s.imagen:
            pix = QPixmap(str(ruta_proyecto(s.imagen)))
            if not pix.isNull():
                self.lbl_imagen.setPixmap(pix.scaledToHeight(200, Qt.TransformationMode.SmoothTransformation))
        if self.lbl_imagen.pixmap() is None or self.lbl_imagen.pixmap().isNull():
            self.lbl_imagen.setText("(sin imagen: agréguela en config/vocabulario.json → \"imagen\")")
            self.lbl_imagen.setObjectName("suave")
        self.lbl_desc.setText(s.descripcion)


def _tabla(columnas: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(columnas))
    t.setHorizontalHeaderLabels(columnas)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.setShowGrid(False)
    h = t.horizontalHeader()
    h.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    h.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
    return t


def _fila(tabla: QTableWidget, valores: list[str], apagada: bool = False, dato: str | None = None) -> None:
    r = tabla.rowCount()
    tabla.insertRow(r)
    for c, v in enumerate(valores):
        it = QTableWidgetItem(v)
        if c == 0:
            f = it.font()
            f.setBold(True)
            it.setFont(f)
            if dato is not None:
                it.setData(Qt.ItemDataRole.UserRole, dato)
        if apagada:
            it.setForeground(QBrush(E.color(E.TEXTO_SUAVE)))
        tabla.setItem(r, c, it)
