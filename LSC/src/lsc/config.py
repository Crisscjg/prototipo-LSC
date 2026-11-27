"""Carga de la configuración externa en JSON (RNF02).

Todos los parámetros ajustables (cámara, umbrales, fotogramas de estabilización,
AFD, vocabulario, rutas de datos) viven en la carpeta ``config/`` para poder
cambiarlos sin tocar el código.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Raíz del proyecto: .../prototipo-lsc  (src/lsc/config.py -> parents[2])
RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
RUTA_CONFIG_APP = RAIZ_PROYECTO / "config" / "app.json"

# Valores por defecto: si app.json omite una clave, se usa la de aquí.
CONFIG_POR_DEFECTO: dict[str, Any] = {
    "camara": {"indice": 0, "ancho": 640, "alto": 480, "espejo": True},
    "deteccion": {
        "modelo": "models/hand_landmarker.task",
        "num_manos": 1,
        "confianza_deteccion": 0.6,
        "confianza_presencia": 0.5,
        "confianza_seguimiento": 0.5,
        # Con la imagen en espejo, el modelo de MediaPipe Tasks entrega la lateralidad al revés
        # (la mano derecha sale como "Left"). true = intercambiar Left/Right.
        "invertir_lateralidad": True,
    },
    "normalizacion": {"espejar_mano_izquierda": True},
    "clasificacion": {
        "modelo": "models/clasificador.joblib",
        "reporte": "data/resultados/reporte_entrenamiento.json",
        "algoritmo": "svm",
        "umbral_confianza": 0.70,
    },
    "captura": {"muestras_por_rafaga": 10, "fotogramas_entre_muestras": 3},
    "estabilizador": {"fotogramas": 15, "fotogramas_fin": 45},
    "afd": {
        "modo": "palabras",  # "palabras": se genera desde palabras.json · "manual": se lee afd.json
        "archivo_palabras": "config/palabras.json",
        "minimizar": True,
        "archivo": "config/afd.json",
        "reinicio_automatico_seg": 3.0,
    },
    "vocabulario": {"archivo": "config/vocabulario.json"},
    "datos": {"muestras": "data/muestras/muestras.csv", "historial": "data/historial"},
    "rendimiento": {"fps_objetivo": 20, "latencia_max_ms": 50},
}


class ConfigError(ValueError):
    """Error de formato o contenido en un archivo de configuración."""


def ruta_proyecto(relativa: str | Path) -> Path:
    """Convierte una ruta relativa a la raíz del proyecto en absoluta."""
    ruta = Path(relativa)
    return ruta if ruta.is_absolute() else RAIZ_PROYECTO / ruta


def cargar_json(ruta: str | Path) -> dict[str, Any]:
    ruta = ruta_proyecto(ruta)
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError as e:
        raise ConfigError(f"No existe el archivo de configuración: {ruta}") from e
    except json.JSONDecodeError as e:
        raise ConfigError(f"JSON inválido en {ruta}: {e}") from e
    if not isinstance(datos, dict):
        raise ConfigError(f"{ruta} debe contener un objeto JSON en la raíz")
    return datos


def _mezclar(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    """Mezcla recursiva: ``extra`` sobrescribe a ``base``."""
    resultado = copy.deepcopy(base)
    for clave, valor in extra.items():
        if isinstance(valor, dict) and isinstance(resultado.get(clave), dict):
            resultado[clave] = _mezclar(resultado[clave], valor)
        else:
            resultado[clave] = valor
    return resultado


def cargar_config_app(ruta: str | Path = RUTA_CONFIG_APP) -> dict[str, Any]:
    config = _mezclar(CONFIG_POR_DEFECTO, cargar_json(ruta))
    _validar_config_app(config)
    return config


def _validar_config_app(c: dict[str, Any]) -> None:
    umbral = c["clasificacion"]["umbral_confianza"]
    if not 0.0 <= umbral <= 1.0:
        raise ConfigError("clasificacion.umbral_confianza debe estar entre 0 y 1")
    if int(c["estabilizador"]["fotogramas"]) < 1:
        raise ConfigError("estabilizador.fotogramas debe ser >= 1")
    if int(c["estabilizador"]["fotogramas_fin"]) <= int(c["estabilizador"]["fotogramas"]):
        raise ConfigError("estabilizador.fotogramas_fin debe ser mayor que estabilizador.fotogramas")
    if c["afd"]["modo"] not in ("palabras", "manual"):
        raise ConfigError("afd.modo debe ser 'palabras' o 'manual'")
    if c["afd"]["reinicio_automatico_seg"] < 0:
        raise ConfigError("afd.reinicio_automatico_seg no puede ser negativo")


# --------------------------------------------------------------------------- #
# Vocabulario (guía de señas, RF17; metas de recolección, RF14)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Sena:
    id: str
    nombre: str
    tipo: str = "estatica"
    pasos: tuple[str, ...] = ()  # "Cómo hacerla", paso a paso (guía de señas)
    imagen: str | None = None  # foto propia del equipo, ruta relativa al proyecto
    descripcion: str = ""  # compatibilidad con versiones anteriores del JSON

    @property
    def estatica(self) -> bool:
        return self.tipo == "estatica"

    @property
    def instrucciones(self) -> list[str]:
        if self.pasos:
            return list(self.pasos)
        return [self.descripcion] if self.descripcion else []


@dataclass
class Vocabulario:
    senas: list[Sena]
    simbolo_vacio: str = "∅"
    meta_muestras_por_sena: int = 200
    fuente_texto: str = ""
    fuente_url: str = ""
    _por_id: dict[str, Sena] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self._por_id = {s.id: s for s in self.senas}

    @property
    def ids(self) -> list[str]:
        return [s.id for s in self.senas]

    @property
    def estaticas(self) -> list[str]:
        """Letras que entran al clasificador y al alfabeto Σ (las dinámicas quedan fuera)."""
        return [s.id for s in self.senas if s.tipo == "estatica"]

    @property
    def dinamicas(self) -> list[str]:
        return [s.id for s in self.senas if s.tipo != "estatica"]

    def obtener(self, id_sena: str) -> Sena:
        return self._por_id[id_sena]


def cargar_vocabulario(ruta: str | Path) -> Vocabulario:
    datos = cargar_json(ruta)
    try:
        senas = [Sena(**{**s, "pasos": tuple(s.get("pasos") or ())}) for s in datos["senas"]]
    except (KeyError, TypeError) as e:
        raise ConfigError(f"Formato de vocabulario inválido: {e}") from e
    ids = [s.id for s in senas]
    if len(ids) != len(set(ids)):
        raise ConfigError("El vocabulario tiene ids de seña repetidos")
    vacio = datos.get("simbolo_vacio", "∅")
    if vacio in ids:
        raise ConfigError(f"El símbolo vacío '{vacio}' no puede ser una seña")
    fuente = datos.get("fuente") or {}
    return Vocabulario(
        senas=senas,
        simbolo_vacio=vacio,
        meta_muestras_por_sena=int(datos.get("meta_muestras_por_sena", 200)),
        fuente_texto=fuente.get("texto", ""),
        fuente_url=fuente.get("url", ""),
    )


def verificar_coherencia(
    vocabulario: Vocabulario,
    alfabeto: set[str],
    simbolo_vacio: str,
    especiales: set[str] | None = None,
) -> list[str]:
    """Compara las señas estáticas del vocabulario con el alfabeto Σ del AFD.

    ``especiales`` son símbolos de Σ que no produce el clasificador (p. ej. '#').
    Devuelve una lista de advertencias (vacía si todo es coherente).
    """
    avisos: list[str] = []
    if vocabulario.simbolo_vacio != simbolo_vacio:
        avisos.append(
            f"El símbolo vacío difiere: vocabulario='{vocabulario.simbolo_vacio}', AFD='{simbolo_vacio}'"
        )
    senas = set(vocabulario.estaticas)
    sigma = set(alfabeto) - {simbolo_vacio} - (especiales or set())
    for s in sorted(senas - sigma):
        avisos.append(f"La seña '{s}' está en el vocabulario pero no en Σ del AFD (se tratará como ∅)")
    for s in sorted(sigma - senas):
        avisos.append(f"El símbolo '{s}' está en Σ pero ninguna seña estática del vocabulario lo produce")
    return avisos
