"""Arma los componentes del sistema a partir de la configuración.

Lo usan el CLI y la interfaz gráfica, para que ambos construyan exactamente lo mismo.

- modo "palabras": el AFD se genera desde ``palabras.json`` (y se minimiza).
- modo "manual":   el AFD se lee tal cual desde ``afd.json`` (p. ej. el de vocales).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from lsc.automata.afd import AFD
from lsc.automata.generador import Generacion, generar_afd_palabras
from lsc.config import (
    Vocabulario,
    cargar_config_app,
    cargar_json,
    cargar_vocabulario,
    ruta_proyecto,
    verificar_coherencia,
)
from lsc.estabilizador import Estabilizador
from lsc.evaluacion.validacion_afd import CasoPrueba, cargar_casos, generar_casos_palabras
from lsc.motor import MotorReconocimiento


@dataclass
class Sistema:
    config: dict[str, Any]
    vocabulario: Vocabulario
    afd: AFD
    generacion: Generacion | None = None  # solo en modo "palabras"
    avisos: list[str] = field(default_factory=list)

    @property
    def modo(self) -> str:
        return self.config["afd"]["modo"]

    @property
    def palabras(self) -> list[str]:
        return ["".join(p) for p in self.generacion.palabras] if self.generacion else []

    def crear_estabilizador(self) -> Estabilizador:
        c = self.config["estabilizador"]
        return Estabilizador(
            fotogramas=c["fotogramas"],
            simbolo_vacio=self.afd.simbolo_vacio,
            simbolo_fin=self.afd.simbolo_fin,
            fotogramas_fin=c["fotogramas_fin"],
        )

    def crear_motor(self) -> MotorReconocimiento:
        return MotorReconocimiento(
            self.afd,
            self.crear_estabilizador(),
            umbral_confianza=self.config["clasificacion"]["umbral_confianza"],
            reinicio_automatico_seg=self.config["afd"]["reinicio_automatico_seg"],
        )

    def ruta(self, seccion: str, clave: str):
        return ruta_proyecto(self.config[seccion][clave])

    def crear_detector(self):
        """Detector de MediaPipe. Lanza ModeloNoEncontrado si falta el archivo .task."""
        from lsc.vision.detector_manos import DetectorManos

        c = self.config["deteccion"]
        return DetectorManos(
            self.ruta("deteccion", "modelo"),
            num_manos=c["num_manos"],
            confianza_deteccion=c["confianza_deteccion"],
            confianza_presencia=c["confianza_presencia"],
            confianza_seguimiento=c["confianza_seguimiento"],
            invertir_lateralidad=bool(c.get("invertir_lateralidad", False)),
        )

    def cargar_clasificador(self):
        """Clasificador entrenado, o None si todavía no hay modelo."""
        from lsc.clasificacion.clasificador import ClasificadorSenas

        try:
            return ClasificadorSenas.cargar(self.ruta("clasificacion", "modelo"))
        except FileNotFoundError:
            return None

    def palabras_que_empiezan(self, letras: list[str]) -> list[list[str]]:
        """Palabras del diccionario que comienzan con las letras dadas."""
        if self.generacion is None:
            return []
        n = len(letras)
        return [p for p in self.generacion.palabras if p[:n] == letras]

    def casos_validacion(self) -> list[CasoPrueba]:
        if self.generacion is not None:
            letras = [a for a in self.afd.alfabeto if a not in (self.afd.simbolo_vacio, self.afd.simbolo_fin)]
            return generar_casos_palabras(
                self.generacion.palabras, letras, self.afd.simbolo_vacio, self.afd.simbolo_fin
            )
        return cargar_casos(ruta_proyecto("config/casos_afd.json"))


def construir_sistema(config: dict[str, Any] | None = None) -> Sistema:
    """Carga configuración, vocabulario y AFD. Lanza ConfigError, AFDError o PalabrasError."""
    config = config or cargar_config_app()
    vocab = cargar_vocabulario(config["vocabulario"]["archivo"])
    generacion = None

    if config["afd"]["modo"] == "palabras":
        datos = cargar_json(config["afd"]["archivo_palabras"])
        fin = datos.get("simbolo_fin", "#") if datos.get("usar_simbolo_fin", True) else None
        generacion = generar_afd_palabras(
            datos.get("palabras", []),
            letras_estaticas=vocab.estaticas,
            letras_dinamicas=vocab.dinamicas,
            min_letras=int(datos.get("min_letras", 4)),
            max_letras=int(datos.get("max_letras", 5)),
            simbolo_vacio=vocab.simbolo_vacio,
            simbolo_fin=fin,
        )
        afd = generacion.minimo if config["afd"].get("minimizar", True) else generacion.trie
    else:
        afd = AFD.desde_json(config["afd"]["archivo"])

    especiales = {afd.simbolo_fin} if afd.simbolo_fin else set()
    avisos = verificar_coherencia(vocab, set(afd.alfabeto), afd.simbolo_vacio, especiales)
    return Sistema(config, vocab, afd, generacion, avisos)
