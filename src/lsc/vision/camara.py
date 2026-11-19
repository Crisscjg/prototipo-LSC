"""Captura de video en tiempo real con OpenCV (RF01).

ITERACIÓN 1 — pendiente.

Interfaz prevista:

    class Camara:
        def __init__(self, indice=0, ancho=640, alto=480, espejo=True): ...
        def abrir(self) -> None              # cv2.VideoCapture; error claro si no hay cámara
        def leer(self) -> np.ndarray | None  # fotograma BGR (espejado si espejo=True)
        def cerrar(self) -> None
        # usable como context manager:  with Camara(...) as cam: ...
"""
