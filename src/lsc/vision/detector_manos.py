"""Detección de la mano y extracción de 21 landmarks con MediaPipe (RF03).

ITERACIÓN 1 — pendiente.

Usa la API actual de MediaPipe Tasks (``HandLandmarker``). La API antigua
``mp.solutions.hands`` ya no viene en las versiones recientes de mediapipe.
Requiere el modelo ``models/hand_landmarker.task`` (ver README).

Interfaz prevista:

    @dataclass
    class DeteccionMano:
        puntos: np.ndarray        # (21, 3) coordenadas de imagen normalizadas
        mano: str                 # "Left" / "Right"
        puntuacion: float         # confianza de la lateralidad

    class DetectorManos:
        def __init__(self, ruta_modelo, num_manos=1, confianza_deteccion=0.6,
                     confianza_presencia=0.5, confianza_seguimiento=0.5): ...
        def detectar(self, fotograma_bgr, marca_tiempo_ms) -> DeteccionMano | None
        def cerrar(self) -> None
"""
