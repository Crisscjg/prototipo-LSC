"""Métricas del clasificador (RF15) y de rendimiento (RNF01)."""
from __future__ import annotations

from collections import deque
from statistics import mean

import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support


def calcular_metricas(y_real: list[str], y_pred: list[str], clases: list[str]) -> dict:
    """Exactitud, precisión/recall/F1 (macro y por clase) y matriz de confusión.

    La matriz tiene filas = seña real y columnas = predicción, en el orden de ``clases``.
    """
    p, r, f, s = precision_recall_fscore_support(y_real, y_pred, labels=clases, zero_division=0)
    pm, rm, fm, _ = precision_recall_fscore_support(y_real, y_pred, labels=clases, average="macro", zero_division=0)
    matriz = confusion_matrix(y_real, y_pred, labels=clases)
    return {
        "exactitud": float(accuracy_score(y_real, y_pred)) if len(y_real) else 0.0,
        "aciertos": int(np.trace(matriz)),
        "total": int(len(y_real)),
        "precision_macro": float(pm),
        "recall_macro": float(rm),
        "f1_macro": float(fm),
        "por_clase": {
            c: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "soporte": int(s[i])}
            for i, c in enumerate(clases)
        },
        "matriz": matriz.astype(int).tolist(),
    }


def confusiones_frecuentes(clases: list[str], matriz: list[list[int]], n: int = 3) -> list[tuple[str, str, int]]:
    """Las ``n`` confusiones (real → predicha) más frecuentes fuera de la diagonal."""
    pares = [
        (clases[i], clases[j], v)
        for i, fila in enumerate(matriz)
        for j, v in enumerate(fila)
        if i != j and v > 0
    ]
    return sorted(pares, key=lambda x: -x[2])[:n]


class MedidorRendimiento:
    """Promedio móvil de FPS y latencia por fotograma."""

    def __init__(self, ventana: int = 60) -> None:
        self._marcas: deque[float] = deque(maxlen=ventana)
        self._latencias: deque[float] = deque(maxlen=ventana)
        self.latencias_sesion: list[float] = []

    def registrar(self, instante_s: float, latencia_ms: float) -> None:
        self._marcas.append(instante_s)
        self._latencias.append(latencia_ms)
        self.latencias_sesion.append(latencia_ms)

    @property
    def fps(self) -> float:
        if len(self._marcas) < 2:
            return 0.0
        dt = self._marcas[-1] - self._marcas[0]
        return (len(self._marcas) - 1) / dt if dt > 0 else 0.0

    @property
    def latencia_ms(self) -> float:
        return mean(self._latencias) if self._latencias else 0.0

    @property
    def latencia_media_sesion(self) -> float | None:
        return mean(self.latencias_sesion) if self.latencias_sesion else None
