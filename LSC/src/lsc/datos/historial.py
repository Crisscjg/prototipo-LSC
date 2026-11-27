"""Historial de símbolos recibidos por el AFD (RF10).

Guarda hora, símbolo recibido y transición realizada. No guarda imágenes (RNF04).
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class EntradaHistorial:
    hora: str
    simbolo: str
    origen: str
    destino: str
    resultado: str
    confianza: float | None = None


class Historial:
    def __init__(self) -> None:
        self.entradas: list[EntradaHistorial] = []

    def registrar(
        self,
        simbolo: str,
        origen: str,
        destino: str,
        resultado: str,
        confianza: float | None = None,
        hora: datetime | None = None,
    ) -> EntradaHistorial:
        hora = hora or datetime.now()
        entrada = EntradaHistorial(
            hora=hora.isoformat(timespec="milliseconds"),
            simbolo=simbolo,
            origen=origen,
            destino=destino,
            resultado=resultado,
            confianza=None if confianza is None else round(float(confianza), 4),
        )
        self.entradas.append(entrada)
        return entrada

    def limpiar(self) -> None:
        self.entradas.clear()

    def exportar_csv(self, ruta: str | Path) -> Path:
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        campos = list(EntradaHistorial.__dataclass_fields__)
        with open(ruta, "w", newline="", encoding="utf-8") as f:
            escritor = csv.DictWriter(f, fieldnames=campos)
            escritor.writeheader()
            for e in self.entradas:
                escritor.writerow(asdict(e))
        return ruta

    def __len__(self) -> int:
        return len(self.entradas)
