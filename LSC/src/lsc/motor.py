"""Motor de reconocimiento: integra umbral de confianza, estabilizador, AFD e historial.

Es la parte del flujo que NO depende de la cámara:

    (etiqueta, confianza) del clasificador
        → umbral (baja confianza, sin mano o seña fuera de Σ ⇒ ∅)
        → Estabilizador (solo pasan símbolos estables; sin mano un rato ⇒ fin de palabra)
        → AFD (actualiza estado)
        → Historial
        → ResultadoFotograma (lo que la interfaz muestra)

La interfaz y el bucle de cámara solo llaman a ``procesar`` en cada fotograma,
así toda la lógica se puede probar con pytest sin hardware (RNF03).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from lsc.automata.afd import AFD, Paso, Resultado
from lsc.datos.historial import Historial
from lsc.estabilizador import Estabilizador


@dataclass(frozen=True)
class ResultadoFotograma:
    etiqueta: str  # etiqueta del fotograma tras aplicar el umbral (puede ser ∅)
    confianza: float
    simbolo_emitido: str | None  # símbolo estable enviado al AFD en este fotograma
    paso: Paso | None
    estado: str
    resultado: Resultado
    palabra: str  # letras aceptadas por el AFD desde el último reinicio
    progreso_estabilidad: float
    progreso_fin: float = 0.0
    reiniciado: bool = False  # True si en este fotograma hubo reinicio automático


class MotorReconocimiento:
    def __init__(
        self,
        afd: AFD,
        estabilizador: Estabilizador,
        umbral_confianza: float = 0.7,
        reinicio_automatico_seg: float = 0.0,
        historial: Historial | None = None,
    ) -> None:
        if estabilizador.simbolo_vacio != afd.simbolo_vacio:
            raise ValueError("El estabilizador y el AFD deben usar el mismo símbolo vacío")
        if estabilizador.simbolo_fin != afd.simbolo_fin:
            raise ValueError("El estabilizador y el AFD deben usar el mismo símbolo de fin")
        self.afd = afd
        self.estabilizador = estabilizador
        self.umbral_confianza = umbral_confianza
        self.reinicio_automatico_seg = reinicio_automatico_seg
        self.historial = historial if historial is not None else Historial()
        self.letras: list[str] = []
        self._t_final: float | None = None  # momento en que se llegó a aceptada/rechazada

    @property
    def vacio(self) -> str:
        return self.afd.simbolo_vacio

    @property
    def palabra(self) -> str:
        return "".join(self.letras)

    def reiniciar(self) -> None:
        """Reinicia el AFD a q0. La seña que se esté sosteniendo no se reenvía:
        el usuario debe cambiarla o bajar la mano para empezar de nuevo."""
        self.afd.reiniciar()
        self.estabilizador.reiniciar(conservar_ultimo=True)
        self.letras.clear()
        self._t_final = None

    def procesar(self, etiqueta: str | None, confianza: float = 0.0, t: float | None = None) -> ResultadoFotograma:
        """Procesa la predicción de un fotograma.

        Args:
            etiqueta: seña predicha, o ``None`` si no se detectó mano.
            confianza: probabilidad de la seña predicha (0..1).
            t: instante en segundos (para pruebas); por defecto ``time.monotonic()``.
        """
        t = time.monotonic() if t is None else t
        reiniciado = self._reinicio_automatico(t)

        especiales = {self.vacio, self.afd.simbolo_fin}
        if (
            etiqueta is None
            or confianza < self.umbral_confianza
            or etiqueta in especiales
            or etiqueta not in self.afd.alfabeto
        ):
            etiqueta_efectiva = self.vacio
        else:
            etiqueta_efectiva = etiqueta

        simbolo = self.estabilizador.actualizar(etiqueta_efectiva, mano_presente=etiqueta is not None)
        paso = None
        if simbolo is not None:
            paso = self.afd.procesar(simbolo)
            if simbolo not in especiales:
                self.letras.append(simbolo)
            self.historial.registrar(
                simbolo=simbolo,
                origen=paso.origen,
                destino=paso.destino,
                resultado=self.afd.resultado.value,
                confianza=None if simbolo in especiales else confianza,
            )
            if self.afd.resultado is not Resultado.EN_PROGRESO and self._t_final is None:
                self._t_final = t

        return ResultadoFotograma(
            etiqueta=etiqueta_efectiva,
            confianza=float(confianza),
            simbolo_emitido=simbolo,
            paso=paso,
            estado=self.afd.estado_actual,
            resultado=self.afd.resultado,
            palabra=self.palabra,
            progreso_estabilidad=self.estabilizador.progreso,
            progreso_fin=self.estabilizador.progreso_fin,
            reiniciado=reiniciado,
        )

    def forzar_fin(self, t: float | None = None) -> Paso | None:
        """Envía el símbolo de fin de inmediato (tecla de respaldo en la interfaz)."""
        fin = self.afd.simbolo_fin
        if fin is None or not self.letras or self.afd.resultado is not Resultado.EN_PROGRESO:
            return None
        t = time.monotonic() if t is None else t
        paso = self.afd.procesar(fin)
        self.estabilizador._letras_desde_fin = False
        self.historial.registrar(fin, paso.origen, paso.destino, self.afd.resultado.value)
        if self.afd.resultado is not Resultado.EN_PROGRESO:
            self._t_final = t
        return paso

    def simbolos_esperados(self) -> list[str]:
        """Símbolos que desde el estado actual no llevan al rechazo (sin contar ∅)."""
        afd = self.afd
        q = afd.estado_actual
        if q == afd.estado_rechazo:
            return []
        return [a for a in afd.alfabeto if a != afd.simbolo_vacio and afd.transiciones[q][a] != afd.estado_rechazo]

    def _reinicio_automatico(self, t: float) -> bool:
        if (
            self._t_final is not None
            and self.reinicio_automatico_seg > 0
            and t - self._t_final >= self.reinicio_automatico_seg
        ):
            self.reiniciar()
            return True
        return False
