"""Hilo de la cámara: lee fotogramas, detecta la mano y clasifica sin congelar la interfaz."""
from __future__ import annotations

import threading
import time

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from lsc.fabrica import Sistema
from lsc.pipeline import ProcesadorFotograma
from lsc.vision.camara import Camara, CamaraError
from lsc.vision.detector_manos import ModeloNoEncontrado


class HiloCamara(QThread):
    # imagen RGB lista para pintar, ResultadoProcesamiento (o None si no hay detector)
    fotograma = Signal(QImage, object)
    # tipo ("camara" | "modelo"), mensaje para el usuario
    problema = Signal(str, str)

    def __init__(self, sistema: Sistema, parent=None) -> None:
        super().__init__(parent)
        self._sistema = sistema
        self._clasificador = None
        self._cerrojo = threading.Lock()
        self._detener = False
        self._pausa = False

    def fijar_clasificador(self, clasificador) -> None:
        with self._cerrojo:
            self._clasificador = clasificador

    def pausar(self, pausa: bool) -> None:
        self._pausa = pausa

    @property
    def en_pausa(self) -> bool:
        return self._pausa

    def detener(self) -> None:
        self._detener = True
        self.wait(3000)

    def run(self) -> None:  # noqa: D401 (método de QThread)
        c = self._sistema.config["camara"]
        camara = Camara(c["indice"], c["ancho"], c["alto"], c["espejo"])
        try:
            camara.abrir()
        except CamaraError as e:
            self.problema.emit("camara", str(e))
            return

        procesador = None
        try:
            detector = self._sistema.crear_detector()
            procesador = ProcesadorFotograma(
                detector, None, self._sistema.config["normalizacion"]["espejar_mano_izquierda"]
            )
        except ModeloNoEncontrado as e:
            self.problema.emit("modelo", str(e))
        except Exception as e:  # p. ej. versión de MediaPipe incompatible
            self.problema.emit("modelo", f"No se pudo iniciar MediaPipe: {e}")

        inicio = time.monotonic()
        try:
            while not self._detener:
                if self._pausa:
                    self.msleep(40)
                    continue
                try:
                    bgr = camara.leer()
                except CamaraError as e:
                    self.problema.emit("camara", str(e))
                    break
                resultado = None
                if procesador is not None:
                    with self._cerrojo:
                        procesador.clasificador = self._clasificador
                    resultado = procesador.procesar(bgr, int((time.monotonic() - inicio) * 1000))
                rgb = bgr[:, :, ::-1].copy()
                alto, ancho = rgb.shape[:2]
                imagen = QImage(rgb.data, ancho, alto, 3 * ancho, QImage.Format.Format_RGB888).copy()
                self.fotograma.emit(imagen, resultado)
        finally:
            camara.cerrar()
            if procesador is not None:
                procesador.detector.cerrar()
