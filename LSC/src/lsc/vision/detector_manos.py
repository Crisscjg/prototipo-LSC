"""Detección de la mano y extracción de 21 landmarks con MediaPipe (RF03).

Usa la API actual de MediaPipe Tasks (``HandLandmarker`` en modo video). La API
antigua ``mp.solutions.hands`` ya no viene en las versiones recientes.
Requiere el modelo ``models/hand_landmarker.task``: ``python -m lsc descargar-modelo``.
"""
from __future__ import annotations

import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

URL_MODELO = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
)

# Pares de landmarks que forman el "esqueleto" de la mano (para dibujarlo).
CONEXIONES_MANO: tuple[tuple[int, int], ...] = (
    (0, 1), (1, 2), (2, 3), (3, 4),          # pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),          # índice
    (5, 9), (9, 10), (10, 11), (11, 12),     # medio
    (9, 13), (13, 14), (14, 15), (15, 16),   # anular
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),  # meñique y palma
)


class ModeloNoEncontrado(FileNotFoundError):
    pass


@dataclass(frozen=True)
class DeteccionMano:
    puntos: np.ndarray  # (21, 3): x, y normalizados a [0, 1] por ancho/alto; z relativo
    mano: str  # "Left" / "Right" según MediaPipe
    puntuacion: float  # confianza de la lateralidad

    @property
    def mano_es(self) -> str:
        return "derecha" if self.mano.lower().startswith("r") else "izquierda"


def descargar_modelo(destino: str | Path, url: str = URL_MODELO) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".descargando")
    urllib.request.urlretrieve(url, temporal)
    temporal.replace(destino)
    return destino


class DetectorManos:
    def __init__(
        self,
        ruta_modelo: str | Path,
        num_manos: int = 1,
        confianza_deteccion: float = 0.6,
        confianza_presencia: float = 0.5,
        confianza_seguimiento: float = 0.5,
        landmarker=None,
        invertir_lateralidad: bool = False,
    ) -> None:
        self._ultimo_ms = -1
        self.invertir_lateralidad = invertir_lateralidad
        if landmarker is not None:  # inyectable para pruebas
            self._lm = landmarker
            return
        ruta = Path(ruta_modelo)
        if not ruta.exists():
            raise ModeloNoEncontrado(
                f"No está el modelo de MediaPipe en {ruta}. Ejecute: python -m lsc descargar-modelo"
            )
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import HandLandmarker, HandLandmarkerOptions, RunningMode

        opciones = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ruta)),
            running_mode=RunningMode.VIDEO,
            num_hands=num_manos,
            min_hand_detection_confidence=confianza_deteccion,
            min_hand_presence_confidence=confianza_presencia,
            min_tracking_confidence=confianza_seguimiento,
        )
        self._lm = HandLandmarker.create_from_options(opciones)

    def detectar(self, fotograma_bgr: np.ndarray, marca_tiempo_ms: int) -> DeteccionMano | None:
        """Detecta la mano en un fotograma BGR. Las marcas de tiempo deben crecer."""
        import mediapipe as mp

        marca_tiempo_ms = max(int(marca_tiempo_ms), self._ultimo_ms + 1)
        self._ultimo_ms = marca_tiempo_ms
        rgb = np.ascontiguousarray(fotograma_bgr[:, :, ::-1])
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        resultado = self._lm.detect_for_video(imagen, marca_tiempo_ms)
        if not resultado.hand_landmarks:
            return None
        puntos = np.array([[p.x, p.y, p.z] for p in resultado.hand_landmarks[0]], dtype=np.float32)
        categoria = resultado.handedness[0][0] if resultado.handedness else None
        mano = categoria.category_name if categoria else "Right"
        if categoria and self.invertir_lateralidad:
            mano = "Right" if mano.lower().startswith("l") else "Left"
        return DeteccionMano(
            puntos=puntos,
            mano=mano,
            puntuacion=float(categoria.score) if categoria else 0.0,
        )

    def cerrar(self) -> None:
        if hasattr(self._lm, "close"):
            self._lm.close()
