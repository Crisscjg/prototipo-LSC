"""Clasificación de la postura de la mano (RF05).

ITERACIÓN 2 — pendiente.

Carga un modelo de scikit-learn entrenado (joblib) y devuelve la seña más
probable y su confianza (``predict_proba``). La decisión de convertir baja
confianza en ∅ la toma ``MotorReconocimiento``, no el clasificador.

Interfaz prevista:

    class ClasificadorSenas:
        @classmethod
        def cargar(cls, ruta) -> "ClasificadorSenas"
        def predecir(self, vector: np.ndarray) -> tuple[str, float]
        clases: list[str]
"""
