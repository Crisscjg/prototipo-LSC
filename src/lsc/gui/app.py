"""Ventana principal de la aplicación de escritorio (PySide6).

Una pestaña por caso de uso. La configuración se puede recargar sin cerrar la
aplicación (Ctrl+R): útil al ajustar palabras.json o vocabulario.json.
"""
from __future__ import annotations

import sys

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox, QTabWidget, QWidget

from lsc import __version__
from lsc.automata.afd import AFDError
from lsc.automata.generador import PalabrasError
from lsc.config import ConfigError
from lsc.fabrica import Sistema, construir_sistema
from lsc.gui.estilos import HOJA
from lsc.gui.vista_afd import VistaAFD
from lsc.gui.vista_guia import VistaGuia
from lsc.gui.vista_pendiente import VistaPendiente
from lsc.gui.vista_validacion import VistaValidacion


class VentanaPrincipal(QMainWindow):
    def __init__(self, sistema: Sistema) -> None:
        super().__init__()
        self.setWindowTitle("Reconocimiento de señas LSC · Visión artificial + AFD")
        self.resize(1320, 840)
        self.sistema = sistema

        self.pestañas = QTabWidget()
        self.pestañas.setDocumentMode(False)
        self.vista_reconocimiento = VistaPendiente(
            "Reconocimiento en vivo",
            "iteración 3",
            ["Video de la cámara con los 21 puntos de la mano", "Letra detectada, confianza y barra de estabilidad",
             "Palabra que se va formando y estado actual del AFD", "Resultado: en progreso / aceptada / rechazada",
             "Historial de símbolos"],
        )
        self.vista_guia = VistaGuia(sistema)
        self.vista_afd = VistaAFD(sistema)
        self.vista_captura = VistaPendiente(
            "Captura de muestras",
            "iteración 1",
            ["Código de participante y consentimiento", "Letra objetivo, iluminación, fondo y mano dominante",
             "Avance de muestras por letra frente a la meta", "Exportar CSV (solo coordenadas, nunca imágenes)"],
        )
        self.vista_entrenamiento = VistaPendiente(
            "Entrenamiento y evaluación del clasificador",
            "iteración 2",
            ["SVM o Random Forest sobre los landmarks", "Exactitud, precisión, recall y F1 por letra",
             "Matriz de confusión", "Prueba con participantes que no entrenaron el modelo"],
        )
        self.vista_validacion = VistaValidacion(sistema)

        self.pestañas.addTab(self.vista_reconocimiento, "Reconocer")
        self.pestañas.addTab(self.vista_guia, "Guía de señas")
        self.pestañas.addTab(self.vista_afd, "Autómata")
        self.pestañas.addTab(self.vista_captura, "Capturar muestras")
        self.pestañas.addTab(self.vista_entrenamiento, "Entrenar")
        self.pestañas.addTab(self.vista_validacion, "Validar AFD")
        self.pestañas.setCurrentWidget(self.vista_afd)

        contenedor = QWidget()
        contenedor.setObjectName("fondo")
        from PySide6.QtWidgets import QVBoxLayout

        lay = QVBoxLayout(contenedor)
        lay.setContentsMargins(10, 10, 10, 6)
        lay.addWidget(self.pestañas)
        self.setCentralWidget(contenedor)

        self._crear_menu()
        self._actualizar_estado()
        self._mostrar_avisos()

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
        for vista in (self.vista_guia, self.vista_afd, self.vista_validacion):
            vista.set_sistema(sistema)
        self._actualizar_estado()
        self._mostrar_avisos()
        self.statusBar().showMessage("Configuración recargada", 4000)

    def _actualizar_estado(self) -> None:
        s = self.sistema
        if s.generacion is not None:
            texto = (f"Modo palabras · {len(s.palabras)} palabras · {len(s.vocabulario.estaticas)} letras estáticas · "
                     f"AFD: {len(s.afd.estados)} estados")
        else:
            texto = f"Modo manual (config/afd.json) · AFD: {len(s.afd.estados)} estados"
        self.statusBar().showMessage(texto)

    def _mostrar_avisos(self) -> None:
        if self.sistema.avisos:
            QMessageBox.information(self, "Avisos de configuración", "\n".join(self.sistema.avisos))

    def _acerca_de(self) -> None:
        QMessageBox.about(
            self,
            "Acerca de",
            f"<b>Prototipo de reconocimiento de señas básicas de la LSC</b><br>versión {__version__}<br><br>"
            "Visión artificial (OpenCV, MediaPipe, scikit-learn) y autómatas finitos deterministas.<br>"
            "Universidad de Pamplona · Teoría de la Computación<br><br>"
            "Cristian Julián Camargo García<br>Erik Jhandel Useche Ramírez<br>Daniel Steven Novoa Useche",
        )


def crear_aplicacion(argv: list[str] | None = None) -> QApplication:
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("Prototipo LSC")
    app.setStyle("Fusion")
    app.setStyleSheet(HOJA)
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
