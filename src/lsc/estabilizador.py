"""Estabilizador temporal de etiquetas (RF06).

El clasificador da una etiqueta por fotograma y puede "parpadear" entre señas.
El estabilizador solo confirma (emite) una etiqueta cuando se repite durante
``fotogramas`` fotogramas consecutivos, y la emite una sola vez: mantener la
misma seña no la repite. Para repetir una seña hay que pasar por otra seña o
por ∅ (bajar la mano), igual que haría una persona.

Fin de palabra (opcional): si se configura ``simbolo_fin``, mantener ∅
(mano abajo o fuera de cuadro) durante ``fotogramas_fin`` fotogramas emite
ese símbolo, siempre que se haya emitido al menos una letra desde el último
fin. Así el usuario "cierra" la palabra bajando la mano.

No depende de la cámara: se prueba alimentándolo con listas de etiquetas.
"""
from __future__ import annotations


class Estabilizador:
    def __init__(
        self,
        fotogramas: int = 15,
        simbolo_vacio: str = "∅",
        simbolo_fin: str | None = None,
        fotogramas_fin: int = 45,
    ) -> None:
        if fotogramas < 1:
            raise ValueError("fotogramas debe ser >= 1")
        if simbolo_fin is not None and fotogramas_fin <= fotogramas:
            raise ValueError("fotogramas_fin debe ser mayor que fotogramas")
        self.fotogramas = int(fotogramas)
        self.simbolo_vacio = simbolo_vacio
        self.simbolo_fin = simbolo_fin
        self.fotogramas_fin = int(fotogramas_fin)
        self.reiniciar()

    def reiniciar(self, conservar_ultimo: bool = False) -> None:
        """Vuelve al estado inicial.

        Con ``conservar_ultimo=True`` se recuerda la última seña emitida, para
        que una seña que se sigue sosteniendo tras reiniciar el AFD no se
        vuelva a enviar sola.
        """
        self.candidato: str | None = None
        self.contador = 0
        self._letras_desde_fin = False
        if not conservar_ultimo or not hasattr(self, "ultimo_emitido"):
            # Arranca como si se hubiera emitido ∅: así un ∅ inicial no se emite.
            self.ultimo_emitido: str = self.simbolo_vacio

    def actualizar(self, etiqueta: str | None) -> str | None:
        """Recibe la etiqueta del fotograma actual.

        Devuelve el símbolo confirmado en este fotograma, o ``None`` si todavía
        no hay nada nuevo que enviar al AFD.
        """
        etiqueta = self.simbolo_vacio if etiqueta is None else etiqueta
        if etiqueta == self.candidato:
            self.contador += 1
        else:
            self.candidato = etiqueta
            self.contador = 1

        if self.contador == self.fotogramas and etiqueta != self.ultimo_emitido:
            self.ultimo_emitido = etiqueta
            if etiqueta != self.simbolo_vacio:
                self._letras_desde_fin = True
            return etiqueta

        if (
            self.simbolo_fin is not None
            and etiqueta == self.simbolo_vacio
            and self.contador == self.fotogramas_fin
            and self._letras_desde_fin
        ):
            self._letras_desde_fin = False
            return self.simbolo_fin
        return None

    @property
    def progreso(self) -> float:
        """Avance (0..1) del candidato actual hacia la confirmación; útil para una barra en la UI."""
        if self.candidato is None or self.candidato == self.ultimo_emitido:
            return 0.0
        return min(self.contador / self.fotogramas, 1.0)

    @property
    def progreso_fin(self) -> float:
        """Avance (0..1) hacia el símbolo de fin mientras la mano está abajo."""
        if self.simbolo_fin is None or self.candidato != self.simbolo_vacio or not self._letras_desde_fin:
            return 0.0
        return min(self.contador / self.fotogramas_fin, 1.0)
