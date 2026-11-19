"""Validación del AFD por lotes (CU06 · RF16).

Ejecuta los casos generados desde el diccionario (o los de casos_afd.json en
modo manual), muestra la matriz esperado × obtenido y permite exportar la
evidencia en CSV para el informe.
"""
from __future__ import annotations

import csv

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from lsc.config import ruta_proyecto
from lsc.evaluacion.validacion_afd import ResumenValidacion, validar
from lsc.fabrica import Sistema
from lsc.gui import estilos as E

COLUMNAS = ["#", "Cadena", "Descripción", "Esperado", "Obtenido", "Estado final", "Correcto"]


class VistaValidacion(QWidget):
    def __init__(self, sistema: Sistema, parent=None) -> None:
        super().__init__(parent)
        self._sistema = sistema
        self._resumen: ResumenValidacion | None = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(12, 12, 12, 12)
        raiz.setSpacing(10)

        cab = QHBoxLayout()
        titulo = QLabel("Validación del AFD")
        titulo.setObjectName("titulo")
        self.lbl_origen = QLabel()
        self.lbl_origen.setObjectName("suave")
        col = QVBoxLayout()
        col.addWidget(titulo)
        col.addWidget(self.lbl_origen)
        cab.addLayout(col, 1)
        btn = QPushButton("Ejecutar validación")
        btn.setObjectName("primario")
        btn.clicked.connect(self.ejecutar)
        self.btn_exportar = QPushButton("Exportar CSV…")
        self.btn_exportar.clicked.connect(self.exportar)
        self.btn_exportar.setEnabled(False)
        cab.addWidget(btn)
        cab.addWidget(self.btn_exportar)
        raiz.addLayout(cab)

        # Resumen: total + matriz 2x2
        fila = QHBoxLayout()
        caja_total = QGroupBox("Resultado")
        tl = QVBoxLayout(caja_total)
        self.lbl_total = QLabel("—")
        self.lbl_total.setObjectName("resultado")
        self.lbl_total.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tl.addWidget(self.lbl_total)
        fila.addWidget(caja_total, 1)

        caja_m = QGroupBox("Esperado × obtenido")
        g = QGridLayout(caja_m)
        g.addWidget(QLabel(""), 0, 0)
        g.addWidget(self._cab("Obtenido: aceptada"), 0, 1)
        g.addWidget(self._cab("Obtenido: rechazada"), 0, 2)
        g.addWidget(self._cab("Esperado: válida"), 1, 0)
        g.addWidget(self._cab("Esperado: inválida"), 2, 0)
        self.celdas = {k: QLabel("—") for k in ("VA", "FR", "FA", "VR")}
        for k, (r, c) in {"VA": (1, 1), "FR": (1, 2), "FA": (2, 1), "VR": (2, 2)}.items():
            self.celdas[k].setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.celdas[k].setObjectName("resultado")
            g.addWidget(self.celdas[k], r, c)
        fila.addWidget(caja_m, 2)
        raiz.addLayout(fila)

        self.chk_errores = QCheckBox("Mostrar solo los casos con error")
        self.chk_errores.toggled.connect(self._llenar)
        raiz.addWidget(self.chk_errores)

        self.tabla = QTableWidget(0, len(COLUMNAS))
        self.tabla.setHorizontalHeaderLabels(COLUMNAS)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        h = self.tabla.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        raiz.addWidget(self.tabla, 1)

        self.set_sistema(sistema)

    @staticmethod
    def _cab(texto: str) -> QLabel:
        l = QLabel(texto)
        l.setObjectName("suave")
        l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return l

    def set_sistema(self, sistema: Sistema) -> None:
        self._sistema = sistema
        if sistema.generacion is not None:
            self.lbl_origen.setText(
                f"Casos generados automáticamente desde {len(sistema.palabras)} palabras. "
                "El resultado esperado se calcula comparando con el diccionario, no con el AFD."
            )
        else:
            self.lbl_origen.setText("Casos de config/casos_afd.json")
        self._resumen = None
        self._llenar()

    def ejecutar(self) -> None:
        self._resumen = validar(self._sistema.afd, self._sistema.casos_validacion())
        self.btn_exportar.setEnabled(True)
        self._llenar()

    def _llenar(self) -> None:
        r = self._resumen
        self.tabla.setRowCount(0)
        if r is None:
            self.lbl_total.setText("—")
            self.lbl_total.setStyleSheet("")
            for c in self.celdas.values():
                c.setText("—")
                c.setStyleSheet("")
            return
        ok = not r.fallidos
        self.lbl_total.setText(f"{r.correctos} / {r.total} correctos")
        self.lbl_total.setStyleSheet(
            f"color: {E.ACEPTADA if ok else E.RECHAZADA}; background: {E.ACEPTADA_SUAVE if ok else E.RECHAZADA_SUAVE};"
        )
        m = r.matriz()
        for k, celda in self.celdas.items():
            celda.setText(str(m[k]))
            error = k in ("FR", "FA") and m[k] > 0
            bien = k in ("VA", "VR")
            celda.setStyleSheet(
                f"color: {E.RECHAZADA}; background: {E.RECHAZADA_SUAVE};" if error
                else (f"color: {E.ACEPTADA}; background: {E.ACEPTADA_SUAVE};" if bien else "")
            )
        for i, res in enumerate(r.resultados, 1):
            if self.chk_errores.isChecked() and res.correcto:
                continue
            fila = self.tabla.rowCount()
            self.tabla.insertRow(fila)
            valores = [
                str(i),
                " ".join(res.evaluacion.cadena) or "ε",
                res.caso.descripcion,
                "acepta" if res.caso.esperado else "rechaza",
                "aceptada" if res.evaluacion.aceptada else "rechazada",
                res.evaluacion.estado_final,
                "✓" if res.correcto else "✗",
            ]
            for c, v in enumerate(valores):
                it = QTableWidgetItem(v)
                if c != 2:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c == 6:
                    it.setForeground(QBrush(E.color(E.ACEPTADA if res.correcto else E.RECHAZADA)))
                self.tabla.setItem(fila, c, it)

    def exportar(self) -> None:
        if self._resumen is None:
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar validación", str(ruta_proyecto("data/validacion_afd.csv")), "CSV (*.csv)"
        )
        if not ruta:
            return
        with open(ruta, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["n", "cadena", "descripcion", "esperado", "obtenido", "estado_final", "correcto", "motivo"])
            for i, res in enumerate(self._resumen.resultados, 1):
                w.writerow([
                    i, " ".join(res.evaluacion.cadena), res.caso.descripcion,
                    "acepta" if res.caso.esperado else "rechaza",
                    "aceptada" if res.evaluacion.aceptada else "rechazada",
                    res.evaluacion.estado_final, res.correcto, res.evaluacion.motivo,
                ])
        QMessageBox.information(self, "Exportado", f"Validación guardada en:\n{ruta}")
