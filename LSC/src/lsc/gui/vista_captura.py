"""03 · Captura de datos (CU04 · RF13, RF14).

Registra muestras (coordenadas normalizadas, nunca imágenes) por participante,
seña y condiciones de captura. Una ráfaga toma varias muestras espaciadas
unos fotogramas para que no sean casi idénticas.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QKeyEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
)

from lsc.datos.muestras import AlmacenMuestras, MetadatosCaptura
from lsc.fabrica import Sistema
from lsc.gui import tema as T
from lsc.gui.componentes import Barra, FilaDato, GrupoOpciones, Tarjeta, boton, etiqueta
from lsc.gui.panel_video import PanelVideo
from lsc.gui.vista_base import Vista


class VistaCaptura(Vista):
    titulo = "Captura de datos"
    subtitulo = "Registro de muestras de landmarks por participante, seña y condiciones de captura."
    usa_camara = True

    def __init__(self, ventana) -> None:
        super().__init__(ventana)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.almacen = AlmacenMuestras(self.sistema.ruta("datos", "muestras"))
        self._pendientes = 0
        self._espera = 0
        self._lote: list = []
        self._mano = ""
        self._ultima_deteccion = None
        self._hay_detector = False
        izq, der = self._dos_columnas()

        # --- Video y botones ------------------------------------------ #
        self.video = PanelVideo()
        self.video.setFixedHeight(420)
        izq.addWidget(self.video)
        fila = QHBoxLayout()
        fila.setSpacing(12)
        self.btn_una = boton("Capturar muestra", primario=True)
        self.btn_una.clicked.connect(lambda: self.capturar(1))
        n = self.sistema.config["captura"]["muestras_por_rafaga"]
        self.btn_rafaga = boton(f"Ráfaga de {n} muestras")
        self.btn_rafaga.clicked.connect(lambda: self.capturar(self.sistema.config["captura"]["muestras_por_rafaga"]))
        self.btn_descartar = boton("Descartar última")
        self.btn_descartar.clicked.connect(self.descartar)
        for b in (self.btn_una, self.btn_rafaga, self.btn_descartar):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            fila.addWidget(b)
        fila.addStretch(1)
        self.lbl_estado = etiqueta("Atajo: barra espaciadora", "suave")
        fila.addWidget(self.lbl_estado)
        izq.addLayout(fila)

        self.t_conteo = Tarjeta("Muestras por seña", "", "neutro")
        self._grid = QGridLayout()
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(10)
        self._grid.setColumnStretch(1, 1)
        self.t_conteo.cuerpo.addLayout(self._grid)
        self._filas: dict[str, tuple[QLabel, Barra, QLabel]] = {}
        izq.addWidget(self.t_conteo)
        izq.addStretch(1)

        # --- Sesión --------------------------------------------------- #
        self.t_sesion = Tarjeta("Sesión de captura")
        self.t_sesion.cuerpo.setSpacing(8)
        self.t_sesion.cuerpo.addWidget(etiqueta("Participante", "nota"))
        self.cb_participante = QComboBox()
        self.cb_participante.setEditable(True)
        self.cb_participante.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.t_sesion.cuerpo.addWidget(self.cb_participante)
        self.t_sesion.cuerpo.addSpacing(6)
        self.t_sesion.cuerpo.addWidget(etiqueta("Seña objetivo", "nota"))
        self.op_sena = GrupoOpciones([])
        self.op_sena.cambio.connect(lambda _v: self._actualizar())
        self.t_sesion.cuerpo.addWidget(self.op_sena)
        self.t_sesion.cuerpo.addSpacing(6)
        self.t_sesion.cuerpo.addWidget(etiqueta("Iluminación", "nota"))
        self.op_luz = GrupoOpciones([("natural", "Natural"), ("artificial", "Artificial"), ("baja", "Baja")])
        self.t_sesion.cuerpo.addWidget(self.op_luz)
        self.t_sesion.cuerpo.addSpacing(6)
        self.t_sesion.cuerpo.addWidget(etiqueta("Fondo", "nota"))
        self.op_fondo = GrupoOpciones([("uniforme", "Uniforme"), ("variado", "Variado")])
        self.t_sesion.cuerpo.addWidget(self.op_fondo)
        self.t_sesion.cuerpo.addSpacing(6)
        self.t_sesion.cuerpo.addWidget(etiqueta("Mano dominante", "nota"))
        self.op_mano = GrupoOpciones([("derecha", "Derecha"), ("izquierda", "Izquierda")])
        self.t_sesion.cuerpo.addWidget(self.op_mano)
        self.t_sesion.cuerpo.addSpacing(8)
        self.chk_consentimiento = QCheckBox("Consentimiento informado firmado por el participante (Ley 1581 de 2012)")
        self.chk_consentimiento.setStyleSheet("QCheckBox { font-size: 10pt; }")
        self.chk_consentimiento.toggled.connect(lambda _c: self._actualizar())
        self._envolver(self.chk_consentimiento)
        self.t_sesion.cuerpo.addWidget(etiqueta(
            "Solo se guardan las coordenadas normalizadas de la mano, nunca imágenes ni video del participante.",
            "nota", ajustar=True))
        der.addWidget(self.t_sesion)

        self.t_resumen = Tarjeta("Resumen del dataset")
        self.dato_part = FilaDato("Participantes")
        self.dato_total = FilaDato("Muestras totales")
        self.dato_archivo = FilaDato("Archivo")
        for d in (self.dato_part, self.dato_total, self.dato_archivo):
            self.t_resumen.cuerpo.addWidget(d)
        fila_e = QHBoxLayout()
        self.btn_exportar = boton("Exportar CSV")
        self.btn_exportar.clicked.connect(self.exportar)
        fila_e.addWidget(self.btn_exportar)
        fila_e.addStretch(1)
        self.t_resumen.cuerpo.addLayout(fila_e)
        der.addWidget(self.t_resumen)
        der.addStretch(1)

        self.set_sistema(self.sistema)
        if not self.ventana.usar_camara:
            self.video.fijar_mensaje("Cámara desactivada")

    def _envolver(self, chk: QCheckBox) -> None:
        """QCheckBox no ajusta el texto: se usa una etiqueta al lado."""
        texto = chk.text()
        chk.setText("")
        fila = QHBoxLayout()
        fila.setSpacing(8)
        fila.addWidget(chk, 0, Qt.AlignmentFlag.AlignTop)
        lbl = etiqueta(texto, ajustar=True)
        lbl.mousePressEvent = lambda _e: chk.toggle()
        fila.addWidget(lbl, 1)
        self.t_sesion.cuerpo.addLayout(fila)

    # ------------------------------------------------------------------ #
    def set_sistema(self, sistema: Sistema) -> None:
        self.almacen = AlmacenMuestras(sistema.ruta("datos", "muestras"))
        vocab = sistema.vocabulario
        clases = vocab.estaticas + [vocab.simbolo_vacio]
        actual = self.op_sena.valor()
        self.op_sena.fijar_opciones([(c, c) for c in clases])
        if actual in clases:
            self.op_sena.seleccionar(actual)
        participantes = self.almacen.participantes()
        base = [f"P{i:02d}" for i in range(1, 11)]
        texto = self.cb_participante.currentText()
        self.cb_participante.clear()
        self.cb_participante.addItems(sorted(set(base) | set(participantes)))
        if texto:
            self.cb_participante.setCurrentText(texto)
        self.t_conteo.chip.set(f"Meta: {vocab.meta_muestras_por_sena} por clase")
        # Filas de conteo
        while self._grid.count():
            w = self._grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        self._filas.clear()
        for i, c in enumerate(clases):
            chip = QLabel(c)
            chip.setFixedSize(26, 24)
            chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            barra = Barra()
            valor = etiqueta("", "")
            valor.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            valor.setMinimumWidth(80)
            self._grid.addWidget(chip, i, 0)
            self._grid.addWidget(barra, i, 1)
            self._grid.addWidget(valor, i, 2)
            self._filas[c] = (chip, barra, valor)
        self._actualizar()

    def al_mostrar(self, sena: str | None = None, **_kwargs) -> None:
        if sena:
            self.op_sena.seleccionar(sena)
        self.setFocus()

    # ------------------------------------------------------------------ #
    def _meta(self) -> MetadatosCaptura:
        return MetadatosCaptura(
            participante=self.cb_participante.currentText().strip(),
            iluminacion=self.op_luz.valor(),
            fondo=self.op_fondo.valor(),
            mano_dominante=self.op_mano.valor(),
            consentimiento=self.chk_consentimiento.isChecked(),
        )

    def capturar(self, n: int) -> None:
        if not self.chk_consentimiento.isChecked():
            self.lbl_estado.setText("Marque el consentimiento del participante para capturar")
            return
        if not self._hay_detector:
            self.lbl_estado.setText("Se necesita la cámara y el modelo de MediaPipe")
            return
        self._pendientes, self._lote, self._espera = n, [], 0
        self._actualizar()

    def agregar_vector(self, vector, mano: str = "") -> None:
        """Agrega un vector al lote en curso (lo llama el flujo de la cámara; útil en pruebas)."""
        self._lote.append(vector)
        self._mano = mano
        self._pendientes -= 1
        if self._pendientes <= 0:
            self.almacen.agregar(self._lote, self.op_sena.valor(), self._meta(), mano)
            self.lbl_estado.setText(f"Guardadas {len(self._lote)} muestras de {self.op_sena.valor()}")
            self._lote, self._pendientes = [], 0
        self._actualizar()

    def descartar(self) -> None:
        n = self.almacen.descartar_ultima()
        self.lbl_estado.setText(f"Se descartaron {n} muestras" if n else "No hay una captura reciente para descartar")
        self._actualizar()

    def exportar(self) -> None:
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar dataset", str(self.almacen.ruta), "CSV (*.csv)")
        if ruta:
            self.almacen.exportar(ruta)
            QMessageBox.information(self, "Exportado", f"Dataset guardado en:\n{ruta}")

    def keyPressEvent(self, evento: QKeyEvent) -> None:  # noqa: N802
        if evento.key() == Qt.Key.Key_Space:
            self.capturar(1)
            return
        super().keyPressEvent(evento)

    # ------------------------------------------------------------------ #
    def recibir_fotograma(self, imagen: QImage, resultado) -> None:
        self._hay_detector = resultado is not None
        det = resultado.deteccion if resultado is not None else None
        self.video.fijar(imagen, det)
        if self._pendientes > 0 and det is not None and resultado.vector is not None:
            if self._espera <= 0:
                self._espera = self.sistema.config["captura"]["fotogramas_entre_muestras"]
                self.agregar_vector(resultado.vector, det.mano_es)
            else:
                self._espera -= 1
        self._letreros(det is not None)

    def problema_camara(self, tipo: str, mensaje: str) -> None:
        if tipo == "camara":
            self.video.fijar_mensaje("No se pudo usar la cámara", mensaje)
        else:
            self._hay_detector = False
            self.lbl_estado.setText("Falta el modelo de MediaPipe: python -m lsc descargar-modelo")

    def _letreros(self, hay_mano: bool) -> None:
        sena = self.op_sena.valor()
        meta = self.sistema.vocabulario.meta_muestras_por_sena
        n = self.almacen.conteo_por_sena().get(sena, 0) + len(self._lote)
        grabando = self._pendientes > 0
        izq = [("GRABANDO MUESTRAS", "#ef4444")] if grabando else [("LISTO PARA CAPTURAR", "#ffffff")]
        if not hay_mano:
            izq.append(("Sin mano en cuadro", None))
        self.video.fijar_letreros(izq, f"Muestra {n} / {meta}", f"Seña objetivo: {sena} · mantén la posición")

    def _actualizar(self) -> None:
        vocab = self.sistema.vocabulario
        meta = vocab.meta_muestras_por_sena
        conteo = self.almacen.conteo_por_sena()
        objetivo = self.op_sena.valor()
        for c, (chip, barra, valor) in self._filas.items():
            n = conteo.get(c, 0)
            completo = n >= meta
            barra.setProperty("variante", "exito" if completo else "primario")
            barra.style().unpolish(barra)
            barra.style().polish(barra)
            barra.fijar(n / meta if meta else 0)
            valor.setText(f"{n} / {meta}")
            valor.setStyleSheet(f"color: {T.EXITO if completo else T.TEXTO};")
            es_obj = c == objetivo
            chip.setStyleSheet(
                f"background: {T.PRIMARIO_SUAVE if es_obj else T.FONDO}; color: {T.PRIMARIO if es_obj else T.TEXTO};"
                " border-radius: 6px; font-weight: 700; font-size: 9pt;"
            )
        self.dato_part.set(str(len(self.almacen.participantes())))
        self.dato_total.set(str(self.almacen.total))
        self.dato_archivo.set(self.almacen.ruta.name)
        consentimiento = self.chk_consentimiento.isChecked()
        for b in (self.btn_una, self.btn_rafaga):
            b.setEnabled(consentimiento and self._pendientes == 0)
        if not consentimiento:
            self.lbl_estado.setText("Marque el consentimiento para capturar")
        elif self._pendientes > 0:
            self.lbl_estado.setText(f"Grabando… faltan {self._pendientes}")
        elif self.lbl_estado.text().startswith("Marque"):
            self.lbl_estado.setText("Atajo: barra espaciadora")
        self._letreros(self._ultima_deteccion is not None)



