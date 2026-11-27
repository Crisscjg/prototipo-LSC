"""Clasificación de la postura de la mano (RF05).

Carga el modelo entrenado (joblib) y devuelve la seña más probable con su
confianza. La decisión de convertir baja confianza en ∅ la toma
``MotorReconocimiento``, no el clasificador.
"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np

from lsc.procesamiento.normalizacion import VERSION as VERSION_NORMALIZACION


class ModeloIncompatible(ValueError):
    pass


class ClasificadorSenas:
    def __init__(self, modelo, clases: list[str], info: dict | None = None) -> None:
        # Se predice una muestra por fotograma: repartir esa única predicción entre
        # varios núcleos (n_jobs=-1) cuesta más de lo que ahorra (~40 ms con
        # Random Forest). Para predecir se usa un solo núcleo.
        if hasattr(modelo, "n_jobs"):
            modelo.n_jobs = 1
        self.modelo = modelo
        self.clases = list(clases)
        self.info = info or {}

    @classmethod
    def cargar(cls, ruta: str | Path) -> "ClasificadorSenas":
        ruta = Path(ruta)
        if not ruta.exists():
            raise FileNotFoundError(f"No hay modelo entrenado en {ruta}")
        datos = joblib.load(ruta)
        if datos.get("version_normalizacion") != VERSION_NORMALIZACION:
            raise ModeloIncompatible(
                "El modelo se entrenó con otra versión de la normalización: vuelva a entrenarlo."
            )
        info = {k: v for k, v in datos.items() if k != "modelo"}
        return cls(datos["modelo"], datos["clases"], info)

    def predecir(self, vector: np.ndarray) -> tuple[str, float]:
        proba = self.modelo.predict_proba(np.asarray(vector, dtype=np.float32).reshape(1, -1))[0]
        i = int(np.argmax(proba))
        return str(self.modelo.classes_[i]), float(proba[i])
