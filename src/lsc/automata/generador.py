"""Generación automática del AFD a partir de un diccionario de palabras.

Lenguaje reconocido (con símbolo de fin '#'):

    L = { w# : w ∈ Diccionario }      con ∅ permitido en cualquier punto

Construcción en dos pasos:

1. **Árbol de prefijos (trie)**. Cada estado representa un prefijo leído
   ("", "C", "CA", "CAS", ...). Es determinista por construcción: desde un
   prefijo, cada letra lleva a un único prefijo más largo.
2. **Minimización** por refinamiento de particiones (algoritmo de Moore):
   se fusionan los estados que aceptan exactamente los mismos sufijos.
   Ejemplo: después de leer "GAT" y "PAT" solo falta "O#", así que esos dos
   estados se vuelven uno.

El AFD es un *reconocedor*: decide si la secuencia pertenece a L. La palabra
reconocida es la propia cadena aceptada (la arma ``MotorReconocimiento``).
"""
from __future__ import annotations

import unicodedata
from collections import deque
from dataclasses import dataclass, field
from typing import Iterable

from lsc.automata.afd import AFD, tokenizar

ESTADO_RECHAZO = "qR"


class PalabrasError(ValueError):
    """La lista de palabras no cumple las reglas del prototipo."""

    def __init__(self, errores: list[str]) -> None:
        self.errores = errores
        super().__init__("Palabras inválidas:\n- " + "\n- ".join(errores))


# --------------------------------------------------------------------------- #
# Preparación de las palabras
# --------------------------------------------------------------------------- #
def normalizar_palabra(texto: str) -> str:
    """Mayúsculas y sin tildes (la dactilología no las marca); conserva la Ñ."""
    texto = texto.strip().upper()
    salida = []
    for ch in unicodedata.normalize("NFD", texto):
        if unicodedata.combining(ch):
            if ch == "̃" and salida and salida[-1] == "N":  # tilde de la Ñ
                salida[-1] = "Ñ"
            continue
        salida.append(ch)
    return "".join(salida)


def preparar_palabras(
    palabras: Iterable[str],
    letras_estaticas: Iterable[str],
    letras_dinamicas: Iterable[str] = (),
    min_letras: int = 4,
    max_letras: int = 5,
    requiere_fin: bool = True,
) -> list[list[str]]:
    """Normaliza, tokeniza y valida las palabras. Devuelve cada palabra como lista de letras.

    Reglas:
    - solo letras estáticas del vocabulario (LL, RR, etc. cuentan como una letra);
    - entre ``min_letras`` y ``max_letras`` letras;
    - sin la misma letra dos veces seguidas (el estabilizador no puede emitirla dos veces);
    - sin repetidas;
    - si no se usa símbolo de fin, ninguna palabra puede ser prefijo de otra.
    """
    estaticas = set(letras_estaticas)
    todas = estaticas | set(letras_dinamicas)
    errores: list[str] = []
    resultado: list[list[str]] = []
    vistas: dict[tuple[str, ...], str] = {}

    lista = list(palabras)
    if not lista:
        errores.append("La lista de palabras está vacía")

    for original in lista:
        palabra = normalizar_palabra(original)
        if not palabra:
            errores.append(f"'{original}': palabra vacía")
            continue
        letras = tokenizar(palabra, todas)
        if letras is None:
            errores.append(f"'{original}': contiene caracteres que no son letras del vocabulario")
            continue
        dinamicas = [l for l in letras if l not in estaticas]
        if dinamicas:
            errores.append(f"'{original}': usa letras dinámicas (no reconocibles): {', '.join(dict.fromkeys(dinamicas))}")
        if not min_letras <= len(letras) <= max_letras:
            errores.append(f"'{original}': tiene {len(letras)} letras; se permiten de {min_letras} a {max_letras}")
        dobles = [letras[i] for i in range(1, len(letras)) if letras[i] == letras[i - 1]]
        if dobles:
            errores.append(f"'{original}': repite la letra {dobles[0]} seguida")
        clave = tuple(letras)
        if clave in vistas:
            errores.append(f"'{original}': repetida (igual a '{vistas[clave]}')")
        vistas.setdefault(clave, original)
        resultado.append(letras)

    if not requiere_fin:
        for a in resultado:
            for b in resultado:
                if a != b and b[: len(a)] == a:
                    errores.append(
                        f"'{''.join(a)}' es prefijo de '{''.join(b)}': active el símbolo de fin"
                    )
    if errores:
        raise PalabrasError(errores)
    return resultado


# --------------------------------------------------------------------------- #
# Construcción del AFD
# --------------------------------------------------------------------------- #
@dataclass
class Generacion:
    """Resultado de generar el AFD: versión trie, versión minimizada y datos para el informe."""

    palabras: list[list[str]]
    trie: AFD
    minimo: AFD
    resumen: dict[str, int] = field(default_factory=dict)


def construir_trie(
    palabras: list[list[str]],
    letras: Iterable[str],
    simbolo_vacio: str = "∅",
    simbolo_fin: str | None = "#",
) -> AFD:
    """AFD en forma de árbol de prefijos. Σ = todas las letras estáticas + ∅ (+ fin)."""
    letras = list(dict.fromkeys(letras))
    alfabeto = letras + [simbolo_vacio] + ([simbolo_fin] if simbolo_fin else [])

    # Nodos identificados por la tupla de símbolos leídos (el prefijo).
    raiz: tuple[str, ...] = ()
    hijos: dict[tuple[str, ...], dict[str, tuple[str, ...]]] = {raiz: {}}
    finales: set[tuple[str, ...]] = set()
    for palabra in palabras:
        camino = list(palabra) + ([simbolo_fin] if simbolo_fin else [])
        nodo = raiz
        for s in camino:
            sig = nodo + (s,)
            hijos[nodo].setdefault(s, sig)
            hijos.setdefault(sig, {})
            nodo = sig
        finales.add(nodo)

    # Nombres q0, q1, ... en orden de anchura (BFS) para que el diagrama se lea por niveles.
    nombres: dict[tuple[str, ...], str] = {}
    cola = deque([raiz])
    while cola:
        nodo = cola.popleft()
        nombres[nodo] = f"q{len(nombres)}"
        for s in alfabeto:
            if s in hijos[nodo]:
                cola.append(hijos[nodo][s])

    transiciones = {nombres[n]: {s: nombres[d] for s, d in hijos[n].items()} for n in hijos}
    etiquetas = {nombres[n]: ("".join(n) or "ε") for n in hijos}
    etiquetas[ESTADO_RECHAZO] = "rechazo"
    return AFD(
        estados=list(nombres.values()) + [ESTADO_RECHAZO],
        alfabeto=alfabeto,
        transiciones=transiciones,
        estado_inicial=nombres[raiz],
        estados_aceptacion=[nombres[n] for n in finales],
        simbolo_vacio=simbolo_vacio,
        estado_rechazo=ESTADO_RECHAZO,
        simbolo_fin=simbolo_fin,
        nombre="Diccionario (árbol de prefijos)",
        descripcion=f"Reconoce {len(palabras)} palabras deletreadas" + (f" terminadas en '{simbolo_fin}'" if simbolo_fin else ""),
        etiquetas=etiquetas,
    )


def estados_alcanzables(afd: AFD) -> list[str]:
    vistos, cola = [afd.estado_inicial], deque([afd.estado_inicial])
    while cola:
        q = cola.popleft()
        for a in afd.alfabeto:
            d = afd.transiciones[q][a]
            if d not in vistos:
                vistos.append(d)
                cola.append(d)
    return vistos


def minimizar(afd: AFD) -> AFD:
    """Minimiza un AFD (δ total) por refinamiento de particiones (Moore).

    1. Se eliminan los estados inalcanzables.
    2. Partición inicial: {F, Q − F}.
    3. Se separan los estados de una clase que, con algún símbolo, van a clases distintas.
    4. Se repite hasta que la partición no cambia; cada clase es un estado del AFD mínimo.
    """
    Q = estados_alcanzables(afd)
    S = afd.alfabeto
    clase = {q: (1 if q in afd.estados_aceptacion else 0) for q in Q}
    n_clases = len(set(clase.values()))
    while True:
        firmas: dict[tuple, int] = {}
        nueva = {}
        for q in Q:
            firma = (clase[q],) + tuple(clase[afd.transiciones[q][a]] for a in S)
            nueva[q] = firmas.setdefault(firma, len(firmas))
        clase = nueva
        if len(firmas) == n_clases:
            break
        n_clases = len(firmas)

    miembros: dict[int, list[str]] = {}
    for q in Q:
        miembros.setdefault(clase[q], []).append(q)

    # La clase muerta (no acepta y todo símbolo la deja en sí misma) se llama qR.
    def es_muerta(c: int) -> bool:
        q = miembros[c][0]
        return q not in afd.estados_aceptacion and all(clase[afd.transiciones[q][a]] == c for a in S)

    clase_muerta = next((c for c in miembros if es_muerta(c)), None)

    # Renombrar por BFS desde la clase inicial.
    nombre: dict[int, str] = {}
    cola = deque([clase[afd.estado_inicial]])
    while cola:
        c = cola.popleft()
        if c in nombre:
            continue
        nombre[c] = ESTADO_RECHAZO if c == clase_muerta else f"q{sum(1 for v in nombre.values() if v != ESTADO_RECHAZO)}"
        rep = miembros[c][0]
        for a in S:
            d = clase[afd.transiciones[rep][a]]
            if d not in nombre:
                cola.append(d)

    transiciones = {
        nombre[c]: {a: nombre[clase[afd.transiciones[miembros[c][0]][a]]] for a in S} for c in miembros
    }
    etiquetas = {
        nombre[c]: " | ".join(afd.etiquetas.get(q, q) for q in miembros[c]) for c in miembros
    }
    estados = sorted((n for n in nombre.values() if n != ESTADO_RECHAZO), key=lambda s: int(s[1:]))
    if clase_muerta is not None:
        estados.append(ESTADO_RECHAZO)
    return AFD(
        estados=estados,
        alfabeto=S,
        transiciones=transiciones,
        estado_inicial=nombre[clase[afd.estado_inicial]],
        estados_aceptacion=[nombre[c] for c in miembros if miembros[c][0] in afd.estados_aceptacion],
        simbolo_vacio=afd.simbolo_vacio,
        estado_rechazo=ESTADO_RECHAZO if clase_muerta is not None else None,
        simbolo_fin=afd.simbolo_fin,
        vacio_conserva_estado=False,
        completar_con_rechazo=False,
        nombre=afd.nombre.replace("(árbol de prefijos)", "(minimizado)"),
        descripcion=afd.descripcion,
        etiquetas=etiquetas,
    )


def generar_afd_palabras(
    palabras: Iterable[str],
    letras_estaticas: Iterable[str],
    letras_dinamicas: Iterable[str] = (),
    min_letras: int = 4,
    max_letras: int = 5,
    simbolo_vacio: str = "∅",
    simbolo_fin: str | None = "#",
) -> Generacion:
    letras_estaticas = list(letras_estaticas)
    preparadas = preparar_palabras(
        palabras, letras_estaticas, letras_dinamicas, min_letras, max_letras, requiere_fin=simbolo_fin is not None
    )
    trie = construir_trie(preparadas, letras_estaticas, simbolo_vacio, simbolo_fin)
    minimo = minimizar(trie)
    resumen = {
        "palabras": len(preparadas),
        "letras_en_sigma": len(letras_estaticas),
        "estados_trie": len(trie.estados),
        "estados_minimo": len(minimo.estados),
    }
    return Generacion(preparadas, trie, minimo, resumen)
