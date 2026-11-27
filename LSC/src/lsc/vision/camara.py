"""Captura de video en tiempo real con OpenCV (RF01)."""
from __future__ import annotations

import sys

import numpy as np


class CamaraError(RuntimeError):
    """No se pudo abrir o leer la cámara."""


class Camara:
    """Envoltorio de ``cv2.VideoCapture``.

    Uso:
        with Camara(indice=0) as cam:
            fotograma = cam.leer()   # BGR, espejado si espejo=True
    """

    def __init__(self, indice: int = 0, ancho: int = 640, alto: int = 480, espejo: bool = True, captura=None) -> None:
        self.indice = indice
        self.ancho = ancho
        self.alto = alto
        self.espejo = espejo
        self._cap = captura  # permite inyectar una fuente falsa en las pruebas

    def abrir(self) -> None:
        if self._cap is None:
            import cv2

            # En Windows, DirectShow abre la cámara mucho más rápido que el backend por defecto.
            backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
            self._cap = cv2.VideoCapture(self.indice, backend)
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.ancho)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.alto)
        if not self._cap.isOpened():
            self._cap = None
            raise CamaraError(
                f"No se pudo abrir la cámara {self.indice}. Revise que esté conectada, que otra "
                "aplicación no la esté usando y que el sistema le dé permiso a Python."
            )

    def leer(self) -> np.ndarray:
        if self._cap is None:
            raise CamaraError("La cámara no está abierta")
        ok, fotograma = self._cap.read()
        if not ok or fotograma is None:
            raise CamaraError("La cámara dejó de enviar imágenes")
        if self.espejo:
            fotograma = fotograma[:, ::-1].copy()
        return fotograma

    def cerrar(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    @property
    def abierta(self) -> bool:
        return self._cap is not None

    def __enter__(self) -> "Camara":
        self.abrir()
        return self

    def __exit__(self, *exc) -> None:
        self.cerrar()
