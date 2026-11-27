"""Ventana principal: barra lateral, encabezado y las cinco pantallas del diseño.

La cámara es compartida: un solo hilo la lee y la ventana entrega cada
fotograma a la pantalla visible (Reconocimiento en vivo o Captura de datos).
"""
from __future__ import annotations

import sys
import time

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QAction, QImage, QKeySequence, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from lsc import __version__
from lsc.automata.afd import AFDError
from lsc.automata.generador import PalabrasError
from lsc.clasificacion.clasificador import ModeloIncompatible
from lsc.config import ConfigError
from lsc.evaluacion.metricas import MedidorRendimiento
from lsc.fabrica import Sistema, construir_sistema
from lsc.gui import tema as T
from lsc.gui.componentes import Chip, etiqueta
from lsc.gui.hilo_camara import HiloCamara
from lsc.gui.vista_afd import VistaAFD
from lsc.gui.vista_base import Vista
from lsc.gui.vista_captura import VistaCaptura
from lsc.gui.vista_guia import VistaGuia
from lsc.gui.vista_reconocimiento import VistaReconocimiento
from lsc.gui.vista_resultados import VistaResultados

class BotonNav(QPushButton):
    """Elemento de navegación con el punto de color del diseño (gris o verde azulado si está activo)."""

    def paintEvent(self, evento) -> None:  # noqa: N802
        super().paintEvent(evento)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(T.color(T.PRIMARIO if self.isChecked() else "#d1d5db"))
        p.drawEllipse(QPointF(16, self.height() / 2), 3.5, 3.5)


SECCIONES = [
    ("reconocimiento", "Reconocimiento en vivo"),
    ("afd", "Autómata (AFD)"),
    ("captura", "Captura de datos"),
    ("resultados", "Resultados"),
    ("guia", "Guía de señas"),
]


class VentanaPrincipal(QMainWindow):
    def __init__(self, sistema: Sistema, usar_camara: bool = True) -> None:
        super().__init__()
        self.setWindowTitle("Señas LSC · Reconocimiento con visión artificial y AFD")
        self.resize(1440, 900)
        self.setMinimumSize(1180, 720)
        self.sistema = sistema
        self.usar_camara = usar_camara
        self.rendimiento = MedidorRendimiento()
        self.clasificador = None
        self.estado_camara = "apagada"  # apagada | conectada | error
        self._hilo: HiloCamara | None = None
        self._cargar_clasificador(avisar=False)

        raiz = QWidget()
        raiz.setObjectName("raiz")
        fila = QHBoxLayout(raiz)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(0)
        fila.addWidget(self._crear_barra_lateral())

        principal = QVBoxLayout()
        principal.setContentsMargins(0, 0, 0, 0)
        principal.setSpacing(0)
        principal.addWidget(self._crear_encabezado())
        self.pila = QStackedWidget()
        principal.addWidget(self.pila, 1)
        fila.addLayout(principal, 1)
        self.setCentralWidget(raiz)

        self.vistas: dict[str, Vista] = {
            "reconocimiento": VistaReconocimiento(self),
            "afd": VistaAFD(self),
            "captura": VistaCaptura(self),
            "resultados": VistaResultados(self),
            "guia": VistaGuia(self),
        }
        for v in self.vistas.values():
            self.pila.addWidget(v)
        self._crear_menu()
        self._actualizar_aviso()
        self._actual = ""
        self.ir_a("reconocimiento")

    # ------------------------------------------------------------------ #
    # Estructura
    # ------------------------------------------------------------------ #
    def _crear_barra_lateral(self) -> QFrame:
        barra = QFrame()
        barra.setObjectName("barraLateral")
        barra.setFixedWidth(240)
        lay = QVBoxLayout(barra)
        lay.setContentsMargins(16, 24, 16, 24)
        lay.setSpacing(4)

        logo_fila = QHBoxLayout()
        logo_fila.setContentsMargins(8, 0, 0, 0)
        logo_fila.setSpacing(10)
        logo = etiqueta("LSC", "logo")
        logo.setFixedSize(36, 36)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nombre = QVBoxLayout()
        nombre.setSpacing(0)
        nombre.addWidget(etiqueta("Señas LSC", "marca"))
        nombre.addWidget(etiqueta(f"Prototipo · v{__version__.rsplit('.', 1)[0]}", "marcaSub"))
        logo_fila.addWidget(logo)
        logo_fila.addLayout(nombre)
        logo_fila.addStretch(1)
        lay.addLayout(logo_fila)
        lay.addSpacing(28)
        lay.addWidget(etiqueta("NAVEGACIÓN", "seccion"))
        lay.addSpacing(8)

        self._grupo_nav = QButtonGroup(self)
        self._botones_nav: dict[str, QPushButton] = {}
        for clave, texto in SECCIONES:
            b = BotonNav(texto)
            b.setProperty("nav", True)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, c=clave: self.ir_a(c))
            self._grupo_nav.addButton(b)
            self._botones_nav[clave] = b
            lay.addWidget(b)
        lay.addStretch(1)

        aviso = QFrame()
        aviso.setObjectName("aviso")
        al = QVBoxLayout(aviso)
        al.setContentsMargins(14, 14, 14, 14)
        al.setSpacing(6)
        al.addWidget(etiqueta("Vocabulario provisional", "avisoTitulo"))
        self.lbl_aviso_valor = etiqueta("", "avisoValor", ajustar=True)
        al.addWidget(self.lbl_aviso_valor)
        al.addWidget(etiqueta("Sujeto a cambios mientras se cierra la investigación.", "avisoTexto", ajustar=True))
        lay.addWidget(aviso)
        return barra

    def _crear_encabezado(self) -> QFrame:
        enc = QFrame()
        enc.setObjectName("encabezado")
        enc.setFixedHeight(79)
        lay = QHBoxLayout(enc)
        lay.setContentsMargins(32, 0, 32, 0)
        lay.setSpacing(10)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addStretch(1)
        self.lbl_titulo = etiqueta("", "titulo")
        self.lbl_subtitulo = etiqueta("", "subtitulo")
        textos.addWidget(self.lbl_titulo)
        textos.addWidget(self.lbl_subtitulo)
        textos.addStretch(1)
        lay.addLayout(textos, 1)
        self.chip_camara = Chip("Cámara apagada", "neutro")
        self.chip_vocab = Chip("", "aviso")
        lay.addWidget(self.chip_camara)
        lay.addWidget(self.chip_vocab)
        return enc

    def _crear_menu(self) -> None:
        archivo = self.menuBar().addMenu("&Archivo")
        recargar = QAction("&Recargar configuración", self)
        recargar.setShortcut(QKeySequence("Ctrl+R"))
        recargar.triggered.connect(self.recargar)
        archivo.addAction(recargar)
        archivo.addSeparator()
        salir = QAction("&Salir", self)
        salir.setShortcut(QKeySequence.StandardKey.Quit)
        salir.triggered.connect(self.close)
        archivo.addAction(salir)
        ayuda = self.menuBar().addMenu("A&yuda")
        acerca = QAction("&Acerca de", self)
        acerca.triggered.connect(self._acerca_de)
        ayuda.addAction(acerca)
        self.menuBar().setStyleSheet(f"QMenuBar {{ background: {T.SUPERFICIE}; border-bottom: 1px solid {T.BORDE}; }}")

    # ------------------------------------------------------------------ #
    # Navegación
    # ------------------------------------------------------------------ #
    def ir_a(self, clave: str, **kwargs) -> None:
        if self._actual and self._actual != clave:
            self.vistas[self._actual].al_ocultar()
        self._actual = clave
        vista = self.vistas[clave]
        self._botones_nav[clave].setChecked(True)
        self.pila.setCurrentWidget(vista)
        self.lbl_titulo.setText(vista.titulo)
        self.lbl_subtitulo.setText(vista.subtitulo)
        if vista.usa_camara:
            self.iniciar_camara()
        vista.al_mostrar(**kwargs)

    @property
    def vista_actual(self) -> Vista:
        return self.vistas[self._actual]

    # ------------------------------------------------------------------ #
    # Cámara
    # ------------------------------------------------------------------ #
    def iniciar_camara(self) -> None:
        if not self.usar_camara or (self._hilo is not None and self._hilo.isRunning()):
            return
        self._hilo = HiloCamara(self.sistema, self)
        self._hilo.fijar_clasificador(self.clasificador)
        self._hilo.fotograma.connect(self._al_fotograma)
        self._hilo.problema.connect(self._al_problema)
        self._hilo.start()

    def pausar_camara(self, pausa: bool) -> None:
        if self._hilo is not None:
            self._hilo.pausar(pausa)

    @property
    def camara_en_pausa(self) -> bool:
        return self._hilo is not None and self._hilo.en_pausa

    def _al_fotograma(self, imagen: QImage, resultado) -> None:
        if self.estado_camara != "conectada":
            self.estado_camara = "conectada"
            self.chip_camara.set("● Cámara conectada", "exito")
        if resultado is not None:
            self.rendimiento.registrar(time.monotonic(), resultado.total_ms)
        self.vista_actual.recibir_fotograma(imagen, resultado)

    def _al_problema(self, tipo: str, mensaje: str) -> None:
        if tipo == "camara":
            self.estado_camara = "error"
            self.chip_camara.set("Sin cámara", "error")
        for v in self.vistas.values():
            v.problema_camara(tipo, mensaje)

    # ------------------------------------------------------------------ #
    # Clasificador y configuración
    # ------------------------------------------------------------------ #
    def _cargar_clasificador(self, avisar: bool = True) -> None:
        try:
            self.clasificador = self.sistema.cargar_clasificador()
        except ModeloIncompatible as e:
            self.clasificador = None
            if avisar:
                QMessageBox.warning(self, "Modelo incompatible", str(e))
        if self._hilo is not None:
            self._hilo.fijar_clasificador(self.clasificador)

    def recargar_clasificador(self) -> None:
        self._cargar_clasificador()
        for v in self.vistas.values():
            v.set_sistema(self.sistema)

    def recargar(self) -> None:
        try:
            sistema = construir_sistema()
        except PalabrasError as e:
            QMessageBox.warning(self, "Error en palabras.json", "\n".join(e.errores) + "\n\nSe mantiene la configuración anterior.")
            return
        except (ConfigError, AFDError) as e:
            QMessageBox.warning(self, "Error de configuración", f"{e}\n\nSe mantiene la configuración anterior.")
            return
        self.sistema = sistema
        self._cargar_clasificador()
        for v in self.vistas.values():
            v.set_sistema(sistema)
        self._actualizar_aviso()
        self.statusBar().showMessage("Configuración recargada", 4000)

    def _actualizar_aviso(self) -> None:
        palabras = self.sistema.palabras
        if palabras:
            self.lbl_aviso_valor.setText(" · ".join(palabras))
            self.chip_vocab.set(f"Vocabulario: {len(palabras)} palabras (provisional)")
        else:
            self.lbl_aviso_valor.setText("Modo manual (afd.json)")
            self.chip_vocab.set("Vocabulario: AFD manual")

    def _acerca_de(self) -> None:
        QMessageBox.about(
            self,
            "Acerca de",
            f"<b>Prototipo de reconocimiento de señas básicas de la LSC</b><br>versión {__version__}<br><br>"
            "Visión artificial (OpenCV, MediaPipe, scikit-learn) y autómatas finitos deterministas.<br>"
            "Universidad de Pamplona · Teoría de la Computación<br><br>"
            "Cristian Julián Camargo García<br>Erik Jhandel Useche Ramírez<br>Daniel Steven Novoa Useche",
        )

    def closeEvent(self, evento) -> None:  # noqa: N802
        if self._hilo is not None:
            self._hilo.detener()
        super().closeEvent(evento)


def crear_aplicacion(argv: list[str] | None = None) -> QApplication:
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("Señas LSC")
    app.setStyle("Fusion")
    app.setStyleSheet(T.hoja_completa())
    return app


def ejecutar(argv: list[str] | None = None) -> int:
    app = crear_aplicacion(argv)
    try:
        sistema = construir_sistema()
    except PalabrasError as e:
        QMessageBox.critical(None, "Error en palabras.json", "\n".join(e.errores))
        return 2
    except (ConfigError, AFDError) as e:
        QMessageBox.critical(None, "Error de configuración", str(e))
        return 2
    ventana = VentanaPrincipal(sistema)
    ventana.show()
    return app.exec()
