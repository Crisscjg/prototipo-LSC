"""Captura y almacenamiento de muestras de entrenamiento (RF13, RF14, CU04).

Cada muestra es una fila del CSV con los 63 valores normalizados de la mano y
los metadatos de la captura. Privacidad (RNF04): nunca se guardan imágenes ni
video; el participante se identifica con un código (P01, P02…) y solo se
permite capturar si se marcó su consentimiento informado.
"""
from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from lsc.procesamiento.normalizacion import TAMANO_VECTOR, nombres_columnas

COLUMNAS_META = ["fecha", "participante", "sena", "iluminacion", "fondo", "mano_dominante", "mano_detectada"]
COLUMNAS = COLUMNAS_META + nombres_columnas()


class ConsentimientoRequerido(PermissionError):
    pass


@dataclass(frozen=True)
class MetadatosCaptura:
    participante: str
    iluminacion: str = "natural"
    fondo: str = "uniforme"
    mano_dominante: str = "derecha"
    consentimiento: bool = False


class AlmacenMuestras:
    def __init__(self, ruta_csv: str | Path) -> None:
        self.ruta = Path(ruta_csv)
        self.filas: list[dict[str, str]] = []
        self._ultimo_lote: int = 0  # cuántas filas agregó la última captura (para "descartar última")
        if self.ruta.exists():
            with open(self.ruta, newline="", encoding="utf-8") as f:
                self.filas = list(csv.DictReader(f))

    # ------------------------------------------------------------------ #
    def agregar(self, vectores: list[np.ndarray] | np.ndarray, sena: str, meta: MetadatosCaptura,
                mano_detectada: str = "") -> int:
        """Agrega una o varias muestras (una ráfaga) de la misma seña. Devuelve cuántas se guardaron."""
        if not meta.consentimiento:
            raise ConsentimientoRequerido("Falta el consentimiento informado del participante")
        if not meta.participante.strip():
            raise ValueError("Falta el código del participante")
        lote = [vectores] if isinstance(vectores, np.ndarray) and vectores.ndim == 1 else list(vectores)
        nuevas = []
        fecha = datetime.now().isoformat(timespec="seconds")
        for v in lote:
            v = np.asarray(v, dtype=np.float32).reshape(-1)
            if v.shape != (TAMANO_VECTOR,):
                raise ValueError(f"Cada muestra debe tener {TAMANO_VECTOR} valores")
            fila = {
                "fecha": fecha,
                "participante": meta.participante.strip(),
                "sena": sena,
                "iluminacion": meta.iluminacion,
                "fondo": meta.fondo,
                "mano_dominante": meta.mano_dominante,
                "mano_detectada": mano_detectada,
            }
            fila.update({c: f"{x:.6f}" for c, x in zip(nombres_columnas(), v)})
            nuevas.append(fila)
        nuevo_archivo = not self.ruta.exists()
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(self.ruta, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNAS)
            if nuevo_archivo:
                w.writeheader()
            w.writerows(nuevas)
        self.filas += nuevas
        self._ultimo_lote = len(nuevas)
        return len(nuevas)

    def descartar_ultima(self) -> int:
        """Elimina la última captura (una muestra o una ráfaga completa)."""
        n = self._ultimo_lote
        if n == 0 or not self.filas:
            return 0
        self.filas = self.filas[:-n]
        self._ultimo_lote = 0
        self._reescribir()
        return n

    def corregir_lateralidad(self, respaldo: str | Path) -> int:
        """Convierte muestras capturadas con la lateralidad invertida (versiones <= 0.2.1).

        Con la lateralidad al revés, la mano derecha se guardó como "izquierda" y se reflejó.
        Al corregir el detector, esas muestras deben volver a su orientación: se invierte el
        signo de las coordenadas x y se intercambia ``mano_detectada``. Antes se copia el
        archivo a ``respaldo``. Devuelve cuántas muestras se convirtieron.
        """
        if not self.ruta.exists() or not self.filas:
            return 0
        respaldo = Path(respaldo)
        respaldo.parent.mkdir(parents=True, exist_ok=True)
        respaldo.write_bytes(self.ruta.read_bytes())
        columnas_x = [c for c in nombres_columnas() if c.startswith("x")]
        cambio = {"izquierda": "derecha", "derecha": "izquierda"}
        for f in self.filas:
            for c in columnas_x:
                f[c] = f"{-float(f[c]):.6f}"
            f["mano_detectada"] = cambio.get(f.get("mano_detectada", ""), f.get("mano_detectada", ""))
        self._ultimo_lote = 0
        self._reescribir()
        return len(self.filas)

    def _reescribir(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(self.ruta, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNAS)
            w.writeheader()
            w.writerows(self.filas)

    # ------------------------------------------------------------------ #
    def conteo_por_sena(self) -> dict[str, int]:
        return dict(Counter(f["sena"] for f in self.filas))

    def participantes(self) -> list[str]:
        return sorted({f["participante"] for f in self.filas})

    @property
    def total(self) -> int:
        return len(self.filas)

    def exportar(self, destino: str | Path) -> Path:
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        with open(destino, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNAS)
            w.writeheader()
            w.writerows(self.filas)
        return destino

    def matriz(self) -> tuple[np.ndarray, list[str], list[dict[str, str]]]:
        """X (n, 63), etiquetas y metadatos, para entrenar."""
        cols = nombres_columnas()
        X = np.array([[float(f[c]) for c in cols] for f in self.filas], dtype=np.float32).reshape(-1, TAMANO_VECTOR)
        y = [f["sena"] for f in self.filas]
        meta = [{k: f[k] for k in COLUMNAS_META} for f in self.filas]
        return X, y, meta


__all__ = ["AlmacenMuestras", "MetadatosCaptura", "ConsentimientoRequerido", "COLUMNAS"]
