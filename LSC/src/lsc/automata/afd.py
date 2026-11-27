"""Autómata finito determinista A = (Q, Σ, δ, q0, F).

Implementación sin bibliotecas externas: δ es un diccionario
``{estado: {símbolo: estado_siguiente}}``.

El AFD no ve píxeles: recibe los símbolos estables que produce el
componente de visión (RF08) y valida su secuencia.

Dos modos de uso:
- En vivo (RF08/RF09): ``procesar(simbolo)`` avanza el estado actual paso a paso.
- Cadena manual (RF12/RF16): ``evaluar(cadena)`` recorre una cadena completa y
  devuelve la traza, sin alterar el estado en vivo.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Iterable

from lsc.config import cargar_json

# Formas alternativas de escribir el símbolo vacío al teclear una cadena.
ALIAS_VACIO = {"_", "-", "NADA", "VACIO", "VACÍO"}


def tokenizar(texto: str, simbolos: Iterable[str]) -> list[str] | None:
    """Descompone ``texto`` en símbolos tomando siempre el más largo posible.

    tokenizar("CALLE", {"A", "C", "E", "L", "LL"}) → ["C", "A", "LL", "E"]
    Devuelve ``None`` si algún trozo no corresponde a ningún símbolo.
    """
    ordenados = sorted(set(simbolos), key=len, reverse=True)
    tokens, i = [], 0
    while i < len(texto):
        for s in ordenados:
            if s and texto.startswith(s, i):
                tokens.append(s)
                i += len(s)
                break
        else:
            return None
    return tokens


class AFDError(ValueError):
    """Definición del AFD inválida."""


class SimboloInvalido(ValueError):
    """Se recibió un símbolo que no pertenece a Σ."""


class Resultado(str, Enum):
    EN_PROGRESO = "en progreso"
    ACEPTADA = "aceptada"
    RECHAZADA = "rechazada"


@dataclass(frozen=True)
class Paso:
    """Una transición aplicada: δ(origen, símbolo) = destino."""

    origen: str
    simbolo: str
    destino: str

    def __str__(self) -> str:
        return f"δ({self.origen}, {self.simbolo}) = {self.destino}"


@dataclass
class Evaluacion:
    """Resultado de evaluar una cadena completa."""

    cadena: list[str]
    traza: list[Paso] = field(default_factory=list)
    estado_final: str = ""
    aceptada: bool = False
    motivo: str = ""


class AFD:
    def __init__(
        self,
        estados: Iterable[str],
        alfabeto: Iterable[str],
        transiciones: dict[str, dict[str, str]],
        estado_inicial: str,
        estados_aceptacion: Iterable[str],
        simbolo_vacio: str = "∅",
        estado_rechazo: str | None = None,
        vacio_conserva_estado: bool = True,
        completar_con_rechazo: bool = True,
        nombre: str = "AFD",
        descripcion: str = "",
        simbolo_fin: str | None = None,
        etiquetas: dict[str, str] | None = None,
    ) -> None:
        self.nombre = nombre
        self.descripcion = descripcion
        self.simbolo_fin = simbolo_fin  # p. ej. '#': fin de palabra (None si no se usa)
        self.etiquetas: dict[str, str] = dict(etiquetas or {})  # qué representa cada estado
        self.estados: list[str] = list(dict.fromkeys(estados))  # Q, ordenado y sin repetir
        self.alfabeto: list[str] = list(dict.fromkeys(alfabeto))  # Σ
        self.estado_inicial = estado_inicial  # q0
        self.estados_aceptacion: set[str] = set(estados_aceptacion)  # F
        self.simbolo_vacio = simbolo_vacio
        self.estado_rechazo = estado_rechazo
        self._validar_basico(transiciones)
        self.transiciones = self._construir_delta(
            transiciones, vacio_conserva_estado, completar_con_rechazo
        )  # δ total
        self.estado_actual = self.estado_inicial

    # ------------------------------------------------------------------ #
    # Construcción y validación
    # ------------------------------------------------------------------ #
    @classmethod
    def desde_dict(cls, d: dict[str, Any]) -> "AFD":
        try:
            return cls(
                estados=d["estados"],
                alfabeto=d["alfabeto"],
                transiciones=d.get("transiciones", {}),
                estado_inicial=d["estado_inicial"],
                estados_aceptacion=d["estados_aceptacion"],
                simbolo_vacio=d.get("simbolo_vacio", "∅"),
                estado_rechazo=d.get("estado_rechazo"),
                vacio_conserva_estado=d.get("vacio_conserva_estado", True),
                completar_con_rechazo=d.get("completar_con_rechazo", True),
                nombre=d.get("nombre", "AFD"),
                descripcion=d.get("descripcion", ""),
                simbolo_fin=d.get("simbolo_fin"),
                etiquetas=d.get("etiquetas"),
            )
        except KeyError as e:
            raise AFDError(f"Falta la clave obligatoria {e} en la definición del AFD") from e

    @classmethod
    def desde_json(cls, ruta: str | Path) -> "AFD":
        return cls.desde_dict(cargar_json(ruta))

    def _validar_basico(self, transiciones: dict[str, dict[str, str]]) -> None:
        Q, S = set(self.estados), set(self.alfabeto)
        if not Q:
            raise AFDError("Q no puede estar vacío")
        if not S:
            raise AFDError("Σ no puede estar vacío")
        if self.estado_inicial not in Q:
            raise AFDError(f"El estado inicial '{self.estado_inicial}' no pertenece a Q")
        if not self.estados_aceptacion <= Q:
            raise AFDError(f"F contiene estados que no están en Q: {sorted(self.estados_aceptacion - Q)}")
        if self.simbolo_vacio not in S:
            raise AFDError(f"El símbolo vacío '{self.simbolo_vacio}' debe pertenecer a Σ")
        if self.simbolo_fin is not None and self.simbolo_fin not in S:
            raise AFDError(f"El símbolo de fin '{self.simbolo_fin}' debe pertenecer a Σ")
        if self.estado_rechazo is not None:
            if self.estado_rechazo not in Q:
                raise AFDError(f"El estado de rechazo '{self.estado_rechazo}' no pertenece a Q")
            if self.estado_rechazo in self.estados_aceptacion:
                raise AFDError("El estado de rechazo no puede ser de aceptación")
        for origen, salidas in transiciones.items():
            if origen not in Q:
                raise AFDError(f"Transición desde un estado desconocido: '{origen}'")
            for simbolo, destino in salidas.items():
                if simbolo not in S:
                    raise AFDError(f"Transición con símbolo fuera de Σ: δ({origen}, {simbolo})")
                if destino not in Q:
                    raise AFDError(f"Transición hacia un estado desconocido: δ({origen}, {simbolo}) = {destino}")

    def _construir_delta(
        self,
        transiciones: dict[str, dict[str, str]],
        vacio_conserva_estado: bool,
        completar_con_rechazo: bool,
    ) -> dict[str, dict[str, str]]:
        """Construye δ como función total Q × Σ → Q."""
        delta: dict[str, dict[str, str]] = {q: {} for q in self.estados}
        for q in self.estados:
            for a in self.alfabeto:
                if a in transiciones.get(q, {}):
                    delta[q][a] = transiciones[q][a]
                elif q == self.estado_rechazo:
                    delta[q][a] = q  # estado sumidero
                elif a == self.simbolo_vacio and vacio_conserva_estado:
                    delta[q][a] = q  # ∅ no avanza el estado
                elif completar_con_rechazo and self.estado_rechazo is not None:
                    delta[q][a] = self.estado_rechazo
        faltantes = [(q, a) for q in self.estados for a in self.alfabeto if a not in delta[q]]
        if faltantes:
            muestra = ", ".join(f"δ({q},{a})" for q, a in faltantes[:5])
            raise AFDError(
                f"δ no es total: faltan {len(faltantes)} transiciones ({muestra}...). "
                "Defínalas o active 'completar_con_rechazo' con un 'estado_rechazo'."
            )
        return delta

    # ------------------------------------------------------------------ #
    # Uso en vivo (RF08, RF09)
    # ------------------------------------------------------------------ #
    def reiniciar(self) -> None:
        self.estado_actual = self.estado_inicial

    def procesar(self, simbolo: str) -> Paso:
        self._verificar_simbolo(simbolo)
        origen = self.estado_actual
        self.estado_actual = self.transiciones[origen][simbolo]
        return Paso(origen, simbolo, self.estado_actual)

    @property
    def resultado(self) -> Resultado:
        return self.clasificar_estado(self.estado_actual)

    def clasificar_estado(self, estado: str) -> Resultado:
        if estado in self.estados_aceptacion:
            return Resultado.ACEPTADA
        if estado == self.estado_rechazo:
            return Resultado.RECHAZADA
        return Resultado.EN_PROGRESO

    # ------------------------------------------------------------------ #
    # Evaluación de cadenas (RF12, RF16)
    # ------------------------------------------------------------------ #
    def evaluar(self, cadena: Iterable[str] | str) -> Evaluacion:
        simbolos = self.parsear_cadena(cadena) if isinstance(cadena, str) else list(cadena)
        ev = Evaluacion(cadena=simbolos)
        estado = self.estado_inicial
        for i, s in enumerate(simbolos):
            if s not in self.transiciones[estado]:
                ev.estado_final = estado
                ev.motivo = f"El símbolo '{s}' (posición {i + 1}) no pertenece a Σ"
                return ev
            destino = self.transiciones[estado][s]
            ev.traza.append(Paso(estado, s, destino))
            estado = destino
        ev.estado_final = estado
        ev.aceptada = estado in self.estados_aceptacion
        if ev.aceptada:
            ev.motivo = f"Termina en {estado} ∈ F"
        elif estado == self.estado_rechazo:
            ev.motivo = f"Llega al estado de rechazo {estado}"
        else:
            ev.motivo = f"Termina en {estado} ∉ F (secuencia incompleta)"
        return ev

    def parsear_cadena(self, texto: str) -> list[str]:
        """Convierte texto en una lista de símbolos de Σ.

        - Separadores: espacios, comas, punto y coma o flechas (->, →):
          'A, E ∅ I' → ['A', 'E', '∅', 'I'].
        - Sin separadores se reconocen símbolos de varios caracteres:
          'CALLE#' → ['C', 'A', 'LL', 'E', '#'].
        - '_' (o NADA, VACIO) equivale a ∅.
        Un trozo que no se pueda descomponer se deja tal cual, para que
        ``evaluar`` informe que no pertenece a Σ.
        """
        texto = texto.strip()
        if not texto:
            return []
        simbolos_vacio = {a for a in ALIAS_VACIO if len(a) == 1}
        conocidos = set(self.alfabeto) | simbolos_vacio
        resultado: list[str] = []
        for trozo in (t for t in re.split(r"[\s,;]+|->|→", texto) if t):
            if trozo in self.alfabeto:
                resultado.append(trozo)
            elif trozo.upper() in ALIAS_VACIO:
                resultado.append(self.simbolo_vacio)
            else:
                partes = tokenizar(trozo.upper(), conocidos)
                if partes is None:
                    resultado.append(trozo)
                else:
                    resultado += [self.simbolo_vacio if p in simbolos_vacio else p for p in partes]
        return resultado

    def _verificar_simbolo(self, simbolo: str) -> None:
        if simbolo not in self.transiciones[self.estado_inicial]:
            raise SimboloInvalido(f"'{simbolo}' no pertenece a Σ = {{{', '.join(self.alfabeto)}}}")

    # ------------------------------------------------------------------ #
    # Representaciones para la interfaz (RF11)
    # ------------------------------------------------------------------ #
    def quintupla(self) -> str:
        Q = ", ".join(self.estados)
        S = ", ".join(self.alfabeto)
        F = ", ".join(q for q in self.estados if q in self.estados_aceptacion)
        return (
            f"A = (Q, Σ, δ, q0, F)\n"
            f"Q  = {{{Q}}}\n"
            f"Σ  = {{{S}}}\n"
            f"q0 = {self.estado_inicial}\n"
            f"F  = {{{F}}}"
        )

    def tabla_transiciones(self) -> tuple[list[str], list[list[str]]]:
        """Encabezados y filas de la tabla δ. Marca → inicial, * aceptación."""
        encabezados = ["δ"] + self.alfabeto
        filas = []
        for q in self.estados:
            marca = ("→" if q == self.estado_inicial else "") + ("*" if q in self.estados_aceptacion else "")
            filas.append([f"{marca}{q}"] + [self.transiciones[q][a] for a in self.alfabeto])
        return encabezados, filas

    def tabla_texto(self) -> str:
        encabezados, filas = self.tabla_transiciones()
        anchos = [max(len(str(f[i])) for f in [encabezados] + filas) for i in range(len(encabezados))]
        linea = lambda celdas: " | ".join(str(c).ljust(w) for c, w in zip(celdas, anchos))  # noqa: E731
        sep = "-+-".join("-" * w for w in anchos)
        return "\n".join([linea(encabezados), sep] + [linea(f) for f in filas])

    def aristas(self, ocultar_rechazo: bool = True, ocultar_vacio: bool = False) -> list[tuple[str, str, list[str]]]:
        """Transiciones agrupadas: [(origen, destino, [símbolos])].

        Con ``ocultar_rechazo`` se omiten las que van a qR (en un diccionario son
        la mayoría). Con ``ocultar_vacio`` se omiten los bucles δ(q, ∅) = q.
        """
        salida = []
        for q in self.estados:
            if ocultar_rechazo and q == self.estado_rechazo:
                continue
            grupos: dict[str, list[str]] = {}
            for a in self.alfabeto:
                destino = self.transiciones[q][a]
                if ocultar_rechazo and destino == self.estado_rechazo:
                    continue
                if ocultar_vacio and a == self.simbolo_vacio and destino == q:
                    continue
                grupos.setdefault(destino, []).append(a)
            salida += [(q, d, s) for d, s in grupos.items()]
        return salida

    def a_dot(self, ocultar_rechazo: bool = True) -> str:
        """Diagrama en formato Graphviz DOT (agrupa símbolos por arista)."""
        lineas = [
            "digraph AFD {",
            "  rankdir=LR;",
            '  inicio [shape=point, label=""];',
        ]
        for q in self.estados:
            if ocultar_rechazo and q == self.estado_rechazo:
                continue
            forma = "doublecircle" if q in self.estados_aceptacion else "circle"
            lineas.append(f'  "{q}" [shape={forma}];')
        lineas.append(f'  inicio -> "{self.estado_inicial}";')
        for origen, destino, simbolos in self.aristas(ocultar_rechazo):
            lineas.append(f'  "{origen}" -> "{destino}" [label="{", ".join(simbolos)}"];')
        lineas.append("}")
        return "\n".join(lineas)

    def __repr__(self) -> str:
        return f"AFD({self.nombre!r}, |Q|={len(self.estados)}, |Σ|={len(self.alfabeto)})"
