"""04 · Resultados (CU05, CU06 · RF15, RF16).

Métricas del clasificador (del último entrenamiento), matriz de confusión,
validación del AFD y condiciones de prueba. Incluye el entrenamiento del modelo.
"""
from __future__ import annotations

import csv
from datetime import datetime

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from lsc.clasificacion.entrenamiento import ALGORITMOS, DatosInsuficientes, cargar_reporte, entrenar_desde_csv
from lsc.datos.muestras import AlmacenMuestras
from lsc.evaluacion.metricas import confusiones_frecuentes
from lsc.evaluacion.validacion_afd import validar
from lsc.fabrica import Sistema
from lsc.gui import tema as T
from lsc.gui.componentes import FilaDato, GrupoOpciones, Tarjeta, boton, etiqueta
from lsc.gui.vista_base import ANCHO_PANEL_LATERAL, Vista


def pct(x: float) -> str:
    return f"{x * 100:.1f} %".replace(".", ",")


class HiloEntrenamiento(QThread):
    terminado = Signal(object)  # dict (reporte) o Exception

    def __init__(self, sistema: Sistema, algoritmo: str) -> None:
        super().__init__()
        self.sistema, self.algoritmo = sistema, algoritmo

    def run(self) -> None:
        try:
            r = entrenar_desde_csv(
                self.sistema.ruta("datos", "muestras"),
                self.sistema.ruta("clasificacion", "modelo"),
                self.sistema.ruta("clasificacion", "reporte"),
                self.algoritmo,
            )
            self.terminado.emit(r)
        except Exception as e:  # se muestra al usuario
            self.terminado.emit(e)


class TarjetaMetrica(QFrame):
    def __init__(self, titulo: str) -> None:
        super().__init__()
        self.setObjectName("tarjeta")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(4)
        lay.addWidget(etiqueta(titulo, "suave"))
        self.valor = etiqueta("—")
        self.valor.setStyleSheet("font-size: 24pt; font-weight: 700;")
        self.nota = etiqueta("", "nota", ajustar=True)
        lay.addWidget(self.valor)
        lay.addWidget(self.nota)

    def fijar(self, valor: str, nota: str) -> None:
        self.valor.setText(valor)
        self.nota.setText(nota)


def _dialogo_tabla(padre: QWidget, titulo: str, columnas: list[str], filas: list[list[str]]) -> None:
    d = QDialog(padre)
    d.setWindowTitle(titulo)
    d.resize(760, 520)
    lay = QVBoxLayout(d)
    t = QTableWidget(len(filas), len(columnas))
    t.setHorizontalHeaderLabels(columnas)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    for r, fila in enumerate(filas):
        for c, v in enumerate(fila):
            t.setItem(r, c, QTableWidgetItem(v))
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    lay.addWidget(t)
    d.exec()


class VistaResultados(Vista):
    titulo = "Resultados"
    subtitulo = "Métricas del clasificador y validación del autómata en las pruebas controladas."

    def __init__(self, ventana) -> None:
        super().__init__(ventana)
        self._reporte: dict | None = None
        self._resumen_afd = None
        self._hilo: HiloEntrenamiento | None = None
        lay = self._una_columna()

        self.banner = QFrame()
        self.banner.setObjectName("banner")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(16, 12, 16, 12)
        self.lbl_banner_titulo = etiqueta("", "")
        self.lbl_banner_titulo.setStyleSheet(f"color: {T.AVISO}; font-weight: 700;")
        self.lbl_banner = etiqueta("", "", ajustar=True)
        bl.addWidget(self.lbl_banner_titulo)
        bl.addWidget(self.lbl_banner, 1)
        lay.addWidget(self.banner)

        fila_m = QHBoxLayout()
        fila_m.setSpacing(16)
        self.m_exactitud = TarjetaMetrica("Exactitud")
        self.m_precision = TarjetaMetrica("Precisión (macro)")
        self.m_recall = TarjetaMetrica("Exhaustividad / recall (macro)")
        self.m_f1 = TarjetaMetrica("F1 (macro)")
        for m in (self.m_exactitud, self.m_precision, self.m_recall, self.m_f1):
            fila_m.addWidget(m, 1)
        lay.addLayout(fila_m)

        fila = QHBoxLayout()
        fila.setSpacing(24)
        self.t_matriz = Tarjeta("Matriz de confusión", "Filas: seña real · Columnas: predicción", "neutro")
        self.tabla = QTableWidget()
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tabla.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabla.setShowGrid(False)
        self.tabla.setStyleSheet("QTableWidget { border: none; gridline-color: white; }"
                                 " QTableWidget::item { padding: 0px; }"
                                 " QHeaderView::section { padding: 2px; background: white; border: none; }")
        self.tabla.setShowGrid(True)  # líneas blancas: separan las celdas como en el diseño
        self.t_matriz.cuerpo.addWidget(self.tabla)
        self.lbl_vacia = etiqueta("La matriz aparecerá después de entrenar el modelo con las muestras capturadas.", "suave", ajustar=True)
        self.t_matriz.cuerpo.addWidget(self.lbl_vacia)
        self.lbl_confusiones = etiqueta("", "nota", ajustar=True)
        self.t_matriz.cuerpo.addWidget(self.lbl_confusiones)
        fila.addWidget(self.t_matriz, 1, Qt.AlignmentFlag.AlignTop)

        lateral = QWidget()
        lateral.setFixedWidth(ANCHO_PANEL_LATERAL)
        ll = QVBoxLayout(lateral)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(16)

        self.t_afd = Tarjeta("Validación del AFD")
        self.d_validas = FilaDato("Cadenas válidas aceptadas")
        self.d_invalidas = FilaDato("Cadenas inválidas rechazadas")
        self.d_latencia = FilaDato("Latencia media")
        for d in (self.d_validas, self.d_invalidas, self.d_latencia):
            self.t_afd.cuerpo.addWidget(d)
        self.lbl_afd_nota = etiqueta("", "nota", ajustar=True)
        self.t_afd.cuerpo.addWidget(self.lbl_afd_nota)
        fb = QHBoxLayout()
        b = boton("Ver casos")
        b.clicked.connect(self._ver_casos)
        fb.addWidget(b)
        fb.addStretch(1)
        self.t_afd.cuerpo.addLayout(fb)
        ll.addWidget(self.t_afd)

        self.t_cond = Tarjeta("Condiciones de prueba")
        self.d_part = FilaDato("Participantes")
        self.d_por_clase = FilaDato("Muestras por clase")
        self.d_luz = FilaDato("Iluminación")
        self.d_fondo = FilaDato("Fondo")
        self.d_validacion = FilaDato("Validación")
        for d in (self.d_part, self.d_por_clase, self.d_luz, self.d_fondo, self.d_validacion):
            self.t_cond.cuerpo.addWidget(d)
        fc = QHBoxLayout()
        self.btn_csv = boton("Exportar CSV")
        self.btn_csv.clicked.connect(self._exportar)
        self.btn_cond = boton("Ver por condición")
        self.btn_cond.clicked.connect(self._ver_por_condicion)
        fc.addWidget(self.btn_csv)
        fc.addWidget(self.btn_cond)
        fc.addStretch(1)
        self.t_cond.cuerpo.addLayout(fc)
        ll.addWidget(self.t_cond)

        self.t_modelo = Tarjeta("Modelo", "Sin entrenar", "neutro")
        self.d_modelo = FilaDato("Último entrenamiento")
        self.d_muestras = FilaDato("Muestras disponibles")
        self.t_modelo.cuerpo.addWidget(self.d_modelo)
        self.t_modelo.cuerpo.addWidget(self.d_muestras)
        self.op_algoritmo = GrupoOpciones([(k, v) for k, v in ALGORITMOS.items()])
        self.t_modelo.cuerpo.addWidget(self.op_algoritmo)
        fe = QHBoxLayout()
        self.btn_entrenar = boton("Entrenar modelo", primario=True)
        self.btn_entrenar.clicked.connect(self.entrenar)
        fe.addWidget(self.btn_entrenar)
        fe.addStretch(1)
        self.t_modelo.cuerpo.addLayout(fe)
        ll.addWidget(self.t_modelo)
        ll.addStretch(1)
        fila.addWidget(lateral, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(fila)
        lay.addStretch(1)

        self.set_sistema(self.sistema)

    # ------------------------------------------------------------------ #
    def set_sistema(self, sistema: Sistema) -> None:
        self.op_algoritmo.seleccionar(sistema.config["clasificacion"].get("algoritmo", "svm"))
        self._reporte = cargar_reporte(sistema.ruta("clasificacion", "reporte"))
        self._resumen_afd = validar(sistema.afd, sistema.casos_validacion())
        self._pintar()

    def resizeEvent(self, evento) -> None:  # noqa: N802
        super().resizeEvent(evento)
        if self._reporte is not None:
            self._pintar_matriz(self._reporte["clases"], self._reporte["metricas"]["matriz"])

    def al_mostrar(self, **_kwargs) -> None:
        self._pintar_afd()
        self.d_muestras.set(str(AlmacenMuestras(self.sistema.ruta("datos", "muestras")).total))

    # ------------------------------------------------------------------ #
    def _pintar(self) -> None:
        r = self._reporte
        self._pintar_afd()
        self.d_muestras.set(str(AlmacenMuestras(self.sistema.ruta("datos", "muestras")).total))
        tarjetas = (self.m_exactitud, self.m_precision, self.m_recall, self.m_f1)
        if r is None:
            self.lbl_banner_titulo.setText("Sin resultados todavía:")
            self.lbl_banner.setText("capture muestras en «Captura de datos» y entrene el modelo. "
                                    "Las cifras se reemplazarán con los resultados de las pruebas formales (prototipo P3).")
            for t in tarjetas:
                t.fijar("—", "Pendiente de entrenamiento")
            self.tabla.hide()
            self.lbl_vacia.show()
            self.lbl_confusiones.setText("")
            for d in (self.d_part, self.d_por_clase, self.d_luz, self.d_fondo, self.d_validacion):
                d.set("—")
            self.t_modelo.chip.set("Sin entrenar", "neutro")
            self.d_modelo.set("—")
            self.btn_csv.setEnabled(False)
            self.btn_cond.setEnabled(False)
            return

        m = r["metricas"]
        n = len(r["clases"])
        aleatoria = r["metodo_validacion"].startswith("aleatoria")
        self.lbl_banner_titulo.setText("Atención:" if aleatoria else "Datos de prueba:")
        self.lbl_banner.setText(
            "con menos de 3 participantes la validación es aleatoria y no mide el desempeño con personas nuevas."
            if aleatoria else
            f"modelo evaluado con participantes que no se usaron para entrenar ({', '.join(r['participantes_prueba'])})."
        )
        self.m_exactitud.fijar(pct(m["exactitud"]), f"{m['aciertos']} de {m['total']} muestras de prueba correctas")
        self.m_precision.fijar(pct(m["precision_macro"]), f"Promedio de las {n} clases")
        self.m_recall.fijar(pct(m["recall_macro"]), f"Promedio de las {n} clases")
        self.m_f1.fijar(pct(m["f1_macro"]), "Media armónica precisión–recall")
        self._pintar_matriz(r["clases"], m["matriz"])
        frecuentes = confusiones_frecuentes(r["clases"], m["matriz"])
        if frecuentes:
            pares = ", ".join(f"{a}→{b}" for a, b, _ in frecuentes)
            self.lbl_confusiones.setText(
                f"Las confusiones más frecuentes ({pares}) indican configuraciones de mano parecidas; "
                "conviene evitarlas al elegir las palabras definitivas.")
        else:
            self.lbl_confusiones.setText("No hubo confusiones en las muestras de prueba.")
        por_clase = list(r["muestras_por_clase"].values())
        self.d_part.set(f"{len(r['participantes'])} ({len(r['participantes_prueba'])} en prueba)")
        self.d_por_clase.set(f"{min(por_clase)}–{max(por_clase)}" if min(por_clase) != max(por_clase) else str(por_clase[0]))
        self.d_luz.set(" · ".join(r["condiciones"]["iluminacion"]))
        self.d_fondo.set(" · ".join(r["condiciones"]["fondo"]))
        self.d_validacion.set("por participante" if not aleatoria else "aleatoria")
        fecha = datetime.fromisoformat(r["fecha"]).strftime("%d/%m/%Y %H:%M")
        self.d_modelo.set(f"{fecha}")
        self.t_modelo.chip.set(f"Entrenado · {r['algoritmo'].upper()}", "exito")
        self.btn_csv.setEnabled(True)
        self.btn_cond.setEnabled(True)

    def _pintar_afd(self) -> None:
        res = self._resumen_afd
        if res is None:
            return
        validas = [x for x in res.resultados if x.caso.esperado]
        invalidas = [x for x in res.resultados if not x.caso.esperado]
        self.d_validas.set(f"{sum(x.evaluacion.aceptada for x in validas)} / {len(validas)}")
        self.d_invalidas.set(f"{sum(not x.evaluacion.aceptada for x in invalidas)} / {len(invalidas)}")
        lat = self.ventana.rendimiento.latencia_media_sesion
        self.d_latencia.set(f"{lat:.0f} ms / fotograma" if lat is not None else "—")
        fallos = len(res.fallidos)
        self.lbl_afd_nota.setText(
            (f"{res.total} cadenas generadas desde el diccionario; el resultado esperado se calcula con la lista "
             "de palabras, no con el AFD. ") +
            ("Todas coinciden con lo esperado." if not fallos else f"{fallos} casos no coinciden: revise el AFD.") +
            " La latencia se mide con la cámara en «Reconocimiento en vivo»."
        )

    def _pintar_matriz(self, clases: list[str], matriz: list[list[int]]) -> None:
        self.lbl_vacia.hide()
        self.tabla.show()
        n = len(clases)
        self.tabla.clear()
        self.tabla.setRowCount(n)
        self.tabla.setColumnCount(n)
        self.tabla.setHorizontalHeaderLabels(clases)
        self.tabla.setVerticalHeaderLabels(clases)
        ancho_util = max(300, self.t_matriz.width() - 40 - 34)
        lado = max(22, min(96, ancho_util // n))
        fuente = QFont()
        fuente.setPointSizeF(10 if lado >= 40 else 8)
        for i in range(n):
            total_fila = max(1, sum(matriz[i]))
            for j in range(n):
                v = matriz[i][j]
                it = QTableWidgetItem(str(v))
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it.setFont(fuente)
                if i == j:
                    it.setBackground(QBrush(T.color(T.PRIMARIO)))
                    it.setForeground(QBrush(QColor("white")))
                    f = QFont(fuente)
                    f.setBold(True)
                    it.setFont(f)
                elif v > 0:
                    intensidad = min(1.0, 0.25 + 2.5 * v / total_fila)
                    c = QColor(T.ERROR)
                    c.setAlphaF(0.10 + 0.25 * intensidad)
                    it.setBackground(QBrush(c))
                    it.setForeground(QBrush(T.color(T.ERROR)))
                else:
                    it.setBackground(QBrush(T.color(T.SUPERFICIE_2)))
                    it.setForeground(QBrush(T.color(T.TEXTO_TENUE)))
                it.setToolTip(f"Real {clases[i]} → predicha {clases[j]}: {v}")
                self.tabla.setItem(i, j, it)
        for h in (self.tabla.horizontalHeader(), self.tabla.verticalHeader()):
            h.setMinimumSectionSize(10)
            h.setDefaultSectionSize(lado)
            h.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
            for k in range(n):
                h.resizeSection(k, lado)
        self.tabla.verticalHeader().setFixedWidth(30)
        self.tabla.setFixedWidth(30 + lado * n + 4)
        self.tabla.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tabla.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tabla.setFixedHeight(lado * n + self.tabla.horizontalHeader().height() + 6)

    # ------------------------------------------------------------------ #
    def entrenar(self) -> None:
        if self._hilo is not None and self._hilo.isRunning():
            return
        self.btn_entrenar.setEnabled(False)
        self.btn_entrenar.setText("Entrenando…")
        self._hilo = HiloEntrenamiento(self.sistema, self.op_algoritmo.valor())
        self._hilo.terminado.connect(self._fin_entrenamiento)
        self._hilo.start()

    def _fin_entrenamiento(self, resultado) -> None:
        self.btn_entrenar.setEnabled(True)
        self.btn_entrenar.setText("Entrenar modelo")
        if isinstance(resultado, Exception):
            titulo = "Faltan datos" if isinstance(resultado, DatosInsuficientes) else "No se pudo entrenar"
            QMessageBox.warning(self, titulo, str(resultado))
            return
        self._reporte = resultado
        self._pintar()
        self.ventana.recargar_clasificador()

    def _ver_casos(self) -> None:
        if self._resumen_afd is None:
            return
        filas = [
            [" ".join(x.evaluacion.cadena) or "ε", x.caso.descripcion, "acepta" if x.caso.esperado else "rechaza",
             "aceptada" if x.evaluacion.aceptada else "rechazada", x.evaluacion.estado_final, "✓" if x.correcto else "✗"]
            for x in self._resumen_afd.resultados
        ]
        _dialogo_tabla(self, "Casos de validación del AFD",
                       ["Cadena", "Descripción", "Esperado", "Obtenido", "Estado final", "Correcto"], filas)

    def _ver_por_condicion(self) -> None:
        if not self._reporte:
            return
        nombres = {"iluminacion": "Iluminación", "fondo": "Fondo", "participante": "Participante"}
        filas = [
            [nombres[campo], valor, pct(d["exactitud"]), str(d["muestras"])]
            for campo, valores in self._reporte["por_condicion"].items()
            for valor, d in valores.items()
        ]
        _dialogo_tabla(self, "Exactitud por condición", ["Variable", "Valor", "Exactitud", "Muestras de prueba"], filas)

    def _exportar(self) -> None:
        if not self._reporte:
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar métricas", str(self.sistema.ruta("clasificacion", "reporte").with_suffix(".csv")), "CSV (*.csv)")
        if not ruta:
            return
        with open(ruta, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["clase", "precision", "recall", "f1", "soporte"])
            for c, d in self._reporte["metricas"]["por_clase"].items():
                w.writerow([c, f"{d['precision']:.4f}", f"{d['recall']:.4f}", f"{d['f1']:.4f}", d["soporte"]])
        QMessageBox.information(self, "Exportado", f"Métricas guardadas en:\n{ruta}")



