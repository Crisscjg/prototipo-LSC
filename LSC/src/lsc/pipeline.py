"""Procesamiento de un fotograma: MediaPipe → normalización → clasificador (RF03–RF05).

No depende de la interfaz ni de la cámara: recibe un fotograma y devuelve qué
se detectó y cuánto tardó cada etapa. El hilo de la interfaz
(``lsc.gui.hilo_camara``) lo llama en bucle con los fotogramas de la cámara, y
el resultado pasa al ``MotorReconocimiento`` (estabilizador + AFD).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from lsc.procesamiento.normalizacion import normalizar_landmarks
from lsc.vision.detector_manos import DeteccionMano


@dataclass
class ResultadoProcesamiento:
    deteccion: DeteccionMano | None
    vector: np.ndarray | None  # 63 valores normalizados (None si no hay mano)
    etiqueta: str | None  # letra predicha (None si no hay mano o no hay modelo)
    confianza: float
    tiempos_ms: dict[str, float] = field(default_factory=dict)

    @property
    def total_ms(self) -> float:
        return sum(self.tiempos_ms.values())


class ProcesadorFotograma:
    def __init__(self, detector, clasificador=None, espejar_izquierda: bool = True) -> None:
        self.detector = detector
        self.clasificador = clasificador  # puede ser None mientras no haya modelo entrenado
        self.espejar_izquierda = espejar_izquierda

    def procesar(self, fotograma_bgr: np.ndarray, marca_tiempo_ms: int) -> ResultadoProcesamiento:
        tiempos: dict[str, float] = {}
        t0 = time.perf_counter()
        deteccion = self.detector.detectar(fotograma_bgr, marca_tiempo_ms)
        tiempos["deteccion"] = (time.perf_counter() - t0) * 1000
        if deteccion is None:
            return ResultadoProcesamiento(None, None, None, 0.0, tiempos)

        t1 = time.perf_counter()
        alto, ancho = fotograma_bgr.shape[:2]
        vector = normalizar_landmarks(
            deteccion.puntos, deteccion.mano, self.espejar_izquierda, relacion_aspecto=ancho / alto
        )
        tiempos["normalizacion"] = (time.perf_counter() - t1) * 1000

        etiqueta, confianza = None, 0.0
        if self.clasificador is not None:
            t2 = time.perf_counter()
            etiqueta, confianza = self.clasificador.predecir(vector)
            tiempos["clasificacion"] = (time.perf_counter() - t2) * 1000
        return ResultadoProcesamiento(deteccion, vector, etiqueta, confianza, tiempos)
