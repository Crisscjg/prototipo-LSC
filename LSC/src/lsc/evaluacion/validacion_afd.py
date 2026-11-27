"""Validación del AFD con casos de prueba (RF16, CU06).

Cada caso indica una cadena y si se espera que sea aceptada o rechazada.
Se compara con lo que produce el AFD y se resume el resultado: sirve como
evidencia para el docente/evaluador de que el autómata cumple su diseño.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lsc.automata.afd import AFD, Evaluacion
from lsc.config import cargar_json


@dataclass(frozen=True)
class CasoPrueba:
    cadena: str
    esperado: bool  # True = debe aceptarse
    descripcion: str = ""


@dataclass(frozen=True)
class ResultadoCaso:
    caso: CasoPrueba
    evaluacion: Evaluacion

    @property
    def correcto(self) -> bool:
        return self.evaluacion.aceptada == self.caso.esperado


@dataclass
class ResumenValidacion:
    resultados: list[ResultadoCaso]

    @property
    def total(self) -> int:
        return len(self.resultados)

    @property
    def correctos(self) -> int:
        return sum(r.correcto for r in self.resultados)

    @property
    def fallidos(self) -> list[ResultadoCaso]:
        return [r for r in self.resultados if not r.correcto]

    def matriz(self) -> dict[str, int]:
        """Conteo esperado × obtenido (aceptada/rechazada)."""
        m = {"VA": 0, "FR": 0, "FA": 0, "VR": 0}
        for r in self.resultados:
            esp, obt = r.caso.esperado, r.evaluacion.aceptada
            if esp and obt:
                m["VA"] += 1  # válida aceptada
            elif esp and not obt:
                m["FR"] += 1  # válida rechazada (error)
            elif not esp and obt:
                m["FA"] += 1  # inválida aceptada (error)
            else:
                m["VR"] += 1  # inválida rechazada
        return m

    def texto(self) -> str:
        lineas = []
        for i, r in enumerate(self.resultados, 1):
            marca = "OK " if r.correcto else "ERR"
            esp = "acepta" if r.caso.esperado else "rechaza"
            obt = "aceptada" if r.evaluacion.aceptada else "rechazada"
            cadena = " ".join(r.evaluacion.cadena) or "ε"
            lineas.append(f"[{marca}] {i:>2}. {cadena:<20} esperado: {esp:<8} obtenido: {obt:<9} ({r.evaluacion.motivo})")
        m = self.matriz()
        lineas.append("")
        lineas.append(f"Correctos: {self.correctos}/{self.total}")
        lineas.append(
            f"Válidas aceptadas: {m['VA']} | Válidas rechazadas: {m['FR']} | "
            f"Inválidas aceptadas: {m['FA']} | Inválidas rechazadas: {m['VR']}"
        )
        return "\n".join(lineas)


def cargar_casos(ruta: str | Path) -> list[CasoPrueba]:
    datos: dict[str, Any] = cargar_json(ruta)
    return [
        CasoPrueba(cadena=c["cadena"], esperado=bool(c["acepta"]), descripcion=c.get("descripcion", ""))
        for c in datos["casos"]
    ]


def validar(afd: AFD, casos: list[CasoPrueba]) -> ResumenValidacion:
    return ResumenValidacion([ResultadoCaso(c, afd.evaluar(c.cadena)) for c in casos])


def generar_casos_palabras(
    palabras: list[list[str]],
    letras: list[str],
    simbolo_vacio: str = "∅",
    simbolo_fin: str | None = "#",
) -> list[CasoPrueba]:
    """Genera casos válidos e inválidos a partir del diccionario.

    El resultado esperado NO se toma del AFD: se calcula comparando directamente
    con la lista de palabras. Así la validación comprueba de forma independiente
    que el AFD generado (y minimizado) reconoce exactamente el diccionario.
    """
    diccionario = {tuple(p) for p in palabras}
    fin = [simbolo_fin] if simbolo_fin else []

    def pertenece(seq: list[str]) -> bool:
        s = [x for x in seq if x != simbolo_vacio]
        if simbolo_fin:
            return bool(s) and s[-1] == simbolo_fin and simbolo_fin not in s[:-1] and tuple(s[:-1]) in diccionario
        return tuple(s) in diccionario

    casos: list[CasoPrueba] = []
    vistas: set[str] = set()

    def agregar(seq: list[str], descripcion: str) -> None:
        cadena = " ".join(seq)
        if cadena not in vistas:
            vistas.add(cadena)
            casos.append(CasoPrueba(cadena, pertenece(seq), descripcion))

    for p in palabras:
        w = list(p)
        nombre = "".join(w)
        agregar(w + fin, f"{nombre}: palabra del diccionario")
        if simbolo_fin:
            agregar(w, f"{nombre}: sin símbolo de fin")
        agregar(w[:-1] + fin, f"{nombre}: incompleta (falta la última letra)")
        otra = next((l for l in letras if l not in (w[-1], w[-2] if len(w) > 1 else None)), None)
        if otra:
            agregar(w[:-1] + [otra] + fin, f"{nombre}: última letra cambiada por {otra}")
        agregar(list(reversed(w)) + fin, f"{nombre}: invertida")
        if simbolo_fin:
            agregar(w + fin + [w[0]], f"{nombre}: letra extra después del fin")

    primera = list(palabras[0])
    intercalada = [simbolo_vacio] + [x for l in primera for x in (l, simbolo_vacio)] + fin
    agregar(intercalada, f"{''.join(primera)}: con ∅ intercalados")
    agregar([], "Cadena vacía")
    if simbolo_fin:
        agregar(fin, "Solo el símbolo de fin")
    if len(palabras) > 1:
        agregar(list(palabras[0]) + list(palabras[1]) + fin, "Dos palabras seguidas sin fin entre ellas")
    return casos
