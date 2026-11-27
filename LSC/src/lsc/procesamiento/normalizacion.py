"""Normalización de los 21 landmarks de MediaPipe con NumPy (RF04).

Objetivo: que el vector de características dependa de la *forma* de la mano y
no de dónde está en la imagen ni de qué tan cerca está de la cámara.

Pasos:
1. Corregir la relación de aspecto: MediaPipe entrega x normalizado por el
   ancho e y por el alto; se pasa todo a la misma escala.
2. Trasladar: la muñeca (landmark 0) pasa a ser el origen.
3. Espejar (opcional): una mano izquierda se refleja en x para que el
   clasificador vea siempre una mano "derecha".
4. Escalar: se divide por el tamaño de la palma (muñeca → base del dedo medio,
   landmark 9), que casi no cambia al abrir o cerrar los dedos.
5. Aplanar a un vector de 63 valores (x0, y0, z0, ..., x20, y20, z20).
"""
from __future__ import annotations

import numpy as np

NUM_LANDMARKS = 21
DIMENSIONES = 3
TAMANO_VECTOR = NUM_LANDMARKS * DIMENSIONES  # 63
VERSION = 1  # cambiar si se modifica la normalización: invalida modelos entrenados antes
MUNECA = 0
BASE_DEDO_MEDIO = 9
_EPS = 1e-6


def nombres_columnas() -> list[str]:
    return [f"{eje}{i}" for i in range(NUM_LANDMARKS) for eje in ("x", "y", "z")]


def normalizar_landmarks(
    puntos: np.ndarray | list,
    mano: str | None = None,
    espejar_izquierda: bool = True,
    relacion_aspecto: float = 1.0,
) -> np.ndarray:
    """Normaliza un arreglo (21, 3) de landmarks y devuelve un vector (63,) float32.

    Args:
        puntos: coordenadas (x, y, z) de los 21 landmarks de imagen de MediaPipe.
        mano: "Left" o "Right" según MediaPipe (``None`` si se desconoce).
        espejar_izquierda: reflejar las manos izquierdas.
        relacion_aspecto: ancho / alto del fotograma (p. ej. 640/480).
    """
    p = np.asarray(puntos, dtype=np.float64)
    if p.shape != (NUM_LANDMARKS, DIMENSIONES):
        raise ValueError(f"Se esperaban {NUM_LANDMARKS}x{DIMENSIONES} coordenadas y llegó {p.shape}")
    if not np.all(np.isfinite(p)):
        raise ValueError("Los landmarks contienen valores no finitos")

    p = p.copy()
    # 1. x y z de MediaPipe están en unidades del ancho; y en unidades del alto.
    p[:, 0] *= relacion_aspecto
    p[:, 2] *= relacion_aspecto

    # 2. Muñeca al origen.
    p -= p[MUNECA]

    # 3. Espejo de la mano izquierda.
    if espejar_izquierda and mano is not None and mano.lower().startswith("l"):
        p[:, 0] *= -1

    # 4. Escala por tamaño de palma (con respaldo si es degenerado).
    escala = np.linalg.norm(p[BASE_DEDO_MEDIO, :2])
    if escala < _EPS:
        escala = np.max(np.linalg.norm(p[:, :2], axis=1))
    if escala < _EPS:
        raise ValueError("Landmarks degenerados: todos los puntos coinciden")
    p /= escala

    # 5. Vector plano.
    return p.reshape(-1).astype(np.float32)
