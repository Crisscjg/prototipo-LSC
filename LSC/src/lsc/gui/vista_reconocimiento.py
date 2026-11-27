"""01 · Reconocimiento en vivo (CU01 · RF01–RF10).

Cámara → MediaPipe → clasificador → estabilizador → AFD, con la palabra que se
va formando, la letra que sigue y el historial de símbolos.

Sin modelo entrenado se puede simular con el teclado: cada letra equivale a
sostener esa seña; Espacio = fin de palabra; Esc = reiniciar el autómata.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QKeyEvent
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout

from lsc.automata.afd import Resultado
from lsc.fabrica import Sistema
from lsc.gui.componentes import (
    BarraConEtiqueta,
    CasillaLetra,
    Chip,
    FilaDato,
    LetraGrande,
    NodoEstado,
    Tarjeta,
    boton,
    etiqueta,
)
from lsc.gui.panel_video import PanelVideo
from lsc.gui.vista_base import Vista
from lsc.motor import ResultadoFotograma

MAX_NODOS = 7
MAX_HISTORIAL = 6


class VistaReconocimiento(Vista):
    titulo = "Reconocimiento en vivo"
    subtitulo = "La cámara detecta la mano, el clasificador propone una letra y el AFD valida la palabra."
    usa_camara = True

    def __init__(self, ventana) -> None:
        super().__init__(ventana)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.motor = self.sistema.crear_motor()
        self._aviso_modelo = ""
        izq, der = self._dos_columnas()

        # --- Columna principal ---------------------------------------- #
        self.video = PanelVideo()
        self.video.setFixedHeight(400)
        izq.addWidget(self.video)

        fila = QHBoxLayout()
        fila.setSpacing(12)
        self.btn_pausa = boton("Pausar captura", primario=True)
        self.btn_pausa.clicked.connect(self._pausar)
        self.btn_reiniciar = boton("Reiniciar autómata")
        self.btn_reiniciar.clicked.connect(self.reiniciar)
        self.btn_landmarks = boton("Ocultar landmarks")
        self.btn_landmarks.clicked.connect(self._alternar_landmarks)
        for b in (self.btn_pausa, self.btn_reiniciar, self.btn_landmarks):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            fila.addWidget(b)
        fila.addStretch(1)
        self.lbl_atajos = etiqueta("", "suave", ajustar=True)
        self.lbl_atajos.setMaximumWidth(300)
        self.lbl_atajos.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        fila.addWidget(self.lbl_atajos)
        izq.addLayout(fila)

        self.t_cadena = Tarjeta("Cadena de entrada (símbolos aceptados por el AFD)", "En progreso", "aviso")
        fila_c = QHBoxLayout()
        fila_c.setSpacing(10)
        self.casillas = [CasillaLetra() for _ in range(6)]
        for c in self.casillas:
            fila_c.addWidget(c)
        self.lbl_siguiente = etiqueta("", "suave")
        fila_c.addSpacing(6)
        fila_c.addWidget(self.lbl_siguiente, 1)
        self.t_cadena.cuerpo.addLayout(fila_c)
        self.lbl_nota_cadena = etiqueta(
            "∅ (sin reconocimiento) no avanza el autómata: mantiene el estado actual. Una letra que no forma "
            "ninguna palabra lleva al estado de rechazo qR. Bajar la mano ~1,5 s envía # (fin de palabra).",
            "nota", ajustar=True)
        self.t_cadena.cuerpo.addWidget(self.lbl_nota_cadena)
        izq.addWidget(self.t_cadena)

        self.t_sigue = Tarjeta(resaltada=True)
        self.t_sigue.cuerpo.setContentsMargins(18, 16, 18, 16)
        fila_s = QHBoxLayout()
        fila_s.setSpacing(18)
        self.letra_sigue = LetraGrande(64, 24)
        fila_s.addWidget(self.letra_sigue)
        textos = QVBoxLayout()
        textos.setSpacing(4)
        self.lbl_sigue_titulo = etiqueta("", "tarjetaTitulo")
        self.lbl_sigue_texto = etiqueta("", "nota", ajustar=True)
        textos.addStretch(1)
        textos.addWidget(self.lbl_sigue_titulo)
        textos.addWidget(self.lbl_sigue_texto)
        textos.addStretch(1)
        fila_s.addLayout(textos, 1)
        self.btn_como = boton("Ver cómo se hace")
        self.btn_como.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_como.clicked.connect(self._ver_como)
        fila_s.addWidget(self.btn_como)
        self.t_sigue.cuerpo.addLayout(fila_s)
        izq.addWidget(self.t_sigue)
        izq.addStretch(1)

        # --- Panel lateral -------------------------------------------- #
        self.t_det = Tarjeta("Seña detectada", "Sin mano", "neutro")
        fila_d = QHBoxLayout()
        fila_d.setSpacing(16)
        self.letra_det = LetraGrande(88, 34)
        fila_d.addWidget(self.letra_det)
        col = QVBoxLayout()
        col.setSpacing(4)
        col.addStretch(1)
        self.lbl_det_nombre = etiqueta("—", "tarjetaTitulo")
        self.lbl_det_nombre.setStyleSheet("font-size: 13pt;")
        self.lbl_det_estado = etiqueta("Esperando una mano", "nota")
        col.addWidget(self.lbl_det_nombre)
        col.addWidget(self.lbl_det_estado)
        col.addStretch(1)
        fila_d.addLayout(col, 1)
        self.t_det.cuerpo.addLayout(fila_d)
        self.barra_conf = BarraConEtiqueta("Confianza del clasificador")
        self.barra_est = BarraConEtiqueta("Estabilizador temporal", "exito")
        self.t_det.cuerpo.addSpacing(4)
        self.t_det.cuerpo.addWidget(self.barra_conf)
        self.t_det.cuerpo.addWidget(self.barra_est)
        der.addWidget(self.t_det)

        self.t_afd = Tarjeta("Autómata (AFD)", "", "primario")
        fila_n = QHBoxLayout()
        fila_n.setSpacing(4)
        self.nodos = [NodoEstado(tamano=40) for _ in range(MAX_NODOS)]
        for n in self.nodos:
            fila_n.addWidget(n)
        fila_n.addStretch(1)
        self.t_afd.cuerpo.addLayout(fila_n)
        self.dato_estado = FilaDato("Estado actual")
        self.dato_esperado = FilaDato("Próximo símbolo esperado")
        self.t_afd.cuerpo.addWidget(self.dato_estado)
        self.t_afd.cuerpo.addWidget(self.dato_esperado)
        der.addWidget(self.t_afd)

        self.t_hist = Tarjeta("Historial de símbolos")
        self._grid_hist = QGridLayout()
        self._grid_hist.setHorizontalSpacing(12)
        self._grid_hist.setVerticalSpacing(10)
        self._filas_hist = []
        for i in range(MAX_HISTORIAL):
            hora = etiqueta("", "nota")
            chip = Chip("", "primario")
            chip.setMinimumWidth(30)
            chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            texto = etiqueta("")
            self._grid_hist.addWidget(hora, i, 0)
            self._grid_hist.addWidget(chip, i, 1, Qt.AlignmentFlag.AlignLeft)
            self._grid_hist.addWidget(texto, i, 2)
            self._filas_hist.append((hora, chip, texto))
        self._grid_hist.setColumnStretch(2, 1)
        self.t_hist.cuerpo.addLayout(self._grid_hist)
        self.lbl_hist_vacio = etiqueta("Todavía no hay símbolos.", "nota")
        self.t_hist.cuerpo.addWidget(self.lbl_hist_vacio)
        der.addWidget(self.t_hist)
        der.addStretch(1)

        self._actualizar_atajos()
        self._mostrar_deteccion(None, hay_mano=False)
        self._refrescar_afd()
        if not self.ventana.usar_camara:
            self.video.fijar_mensaje("Cámara desactivada", "Use el teclado para simular señas.")

    # ------------------------------------------------------------------ #
    def set_sistema(self, sistema: Sistema) -> None:
        self.motor = sistema.crear_motor()
        self._actualizar_atajos()
        self._refrescar_afd()

    def al_mostrar(self, **_kwargs) -> None:
        self.setFocus()

    def _actualizar_atajos(self) -> None:
        if self.ventana.clasificador is None:
            self.lbl_atajos.setText("Sin modelo: las teclas A–Z simulan una seña · Espacio = fin de palabra")
        else:
            self.lbl_atajos.setText("Espacio: terminar palabra · Esc: reiniciar")

    # ------------------------------------------------------------------ #
    # Entrada: cámara o teclado
    # ------------------------------------------------------------------ #
    def recibir_fotograma(self, imagen: QImage, resultado) -> None:
        det = resultado.deteccion if resultado is not None else None
        self.video.fijar(imagen, det)
        rend = self.ventana.rendimiento
        izq = [("EN VIVO", "#ffffff")]
        if resultado is None:
            izq.append(("MediaPipe no disponible", None))
        elif det is not None:
            izq.append((f"Mano {det.mano_es} detectada", None))
        else:
            izq.append(("Buscando la mano…", None))
        abajo = "Región de interés · 21 landmarks" if det is not None else self._aviso_modelo
        self.video.fijar_letreros(izq, f"{rend.fps:.0f} FPS · {rend.latencia_ms:.0f} ms/fotograma" if resultado else "", abajo)

        if resultado is None or self.ventana.clasificador is None:
            self._mostrar_solo_mano(det is not None)
            return
        r = self.motor.procesar(resultado.etiqueta if det is not None else None, resultado.confianza)
        self._mostrar(r, hay_mano=det is not None)

    def keyPressEvent(self, evento: QKeyEvent) -> None:  # noqa: N802
        tecla = evento.text().upper()
        if evento.key() == Qt.Key.Key_Space:
            if self.motor.forzar_fin() is not None:
                self._refrescar_afd()
            return
        if evento.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Backspace):
            self.reiniciar()
            return
        if tecla and (tecla.isalpha()):
            self.simular_letra(tecla)
            return
        super().keyPressEvent(evento)

    def simular_letra(self, letra: str) -> None:
        """Equivale a sostener la seña el número de fotogramas del estabilizador."""
        if letra not in self.motor.afd.alfabeto:
            self.lbl_det_estado.setText(f"{letra} no está en Σ (letra con movimiento o fuera del vocabulario)")
            return
        r = None
        for _ in range(self.motor.estabilizador.fotogramas):
            r = self.motor.procesar(letra, 0.99, t=time.monotonic())
        if r is not None:
            self._mostrar(r, hay_mano=True, simulada=True)

    def reiniciar(self) -> None:
        self.motor.reiniciar()
        self._refrescar_afd()

    def problema_camara(self, tipo: str, mensaje: str) -> None:
        if tipo == "camara":
            self.video.fijar_mensaje("No se pudo usar la cámara", mensaje + "\nMientras tanto puede simular señas con el teclado.")
        else:
            self._aviso_modelo = "Sin MediaPipe: ejecute python -m lsc descargar-modelo"

    # ------------------------------------------------------------------ #
    # Presentación
    # ------------------------------------------------------------------ #
    def _mostrar_solo_mano(self, hay_mano: bool) -> None:
        self.t_det.chip.set("Sin modelo" if hay_mano else "Sin mano", "aviso" if hay_mano else "neutro")
        self.letra_det.fijar("—", apagada=True)
        self.lbl_det_nombre.setText("Mano detectada" if hay_mano else "—")
        self.lbl_det_estado.setText("Entrene el clasificador en Resultados" if hay_mano else "Esperando una mano")
        self.barra_conf.fijar(0, "—")

    def _mostrar_deteccion(self, r: ResultadoFotograma | None, hay_mano: bool, simulada: bool = False) -> None:
        vacio = self.motor.vacio
        n_est = self.motor.estabilizador.fotogramas
        if r is None or (r.etiqueta == vacio and not hay_mano):
            self.t_det.chip.set("Sin mano", "neutro")
            self.letra_det.fijar("—", apagada=True)
            self.lbl_det_nombre.setText("—")
            self.lbl_det_estado.setText("Esperando una mano")
            self.barra_conf.fijar(0, "—")
        elif r.etiqueta == vacio:
            self.t_det.chip.set("Sin reconocimiento", "neutro")
            self.letra_det.fijar(vacio, apagada=True)
            self.lbl_det_nombre.setText("Sin reconocimiento")
            self.lbl_det_estado.setText("Confianza baja: se envía ∅")
            self.barra_conf.fijar(r.confianza, f"{r.confianza:.0%}".replace("%", " %"))
        else:
            sena = self.sistema.vocabulario.obtener(r.etiqueta) if r.etiqueta in self.sistema.vocabulario.ids else None
            confirmada = r.simbolo_emitido == r.etiqueta or r.progreso_estabilidad == 0
            self.t_det.chip.set("Estable" if confirmada else "Estabilizando", "exito" if confirmada else "aviso")
            self.letra_det.fijar(r.etiqueta)
            self.lbl_det_nombre.setText(sena.nombre if sena else r.etiqueta)
            self.lbl_det_estado.setText(("Simulada con el teclado · " if simulada else "") +
                                        ("Símbolo enviado al AFD" if confirmada else "Confirmando…"))
            self.barra_conf.fijar(r.confianza, f"{round(r.confianza * 100)} %")

        if r is not None and r.progreso_fin > 0:
            n_fin = self.motor.estabilizador.fotogramas_fin
            k = round(r.progreso_fin * n_fin)
            self.barra_est.fijar(r.progreso_fin, f"{k} / {n_fin} fotogramas", "Fin de palabra (mano abajo)")
        else:
            prog = r.progreso_estabilidad if r is not None else 0.0
            k = n_est if (r is not None and r.simbolo_emitido) else round(prog * n_est)
            frac = 1.0 if (r is not None and r.simbolo_emitido) else prog
            self.barra_est.fijar(frac, f"{k} / {n_est} fotogramas", "Estabilizador temporal")

    def _mostrar(self, r: ResultadoFotograma, hay_mano: bool, simulada: bool = False) -> None:
        self._mostrar_deteccion(r, hay_mano, simulada)
        if r.paso is not None or r.reiniciado:
            self._refrescar_afd()

    def _camino(self) -> tuple[list[str], list[str]]:
        """Estados recorridos desde q0 y, si la palabra ya es única, los que faltan."""
        afd, motor = self.motor.afd, self.motor
        ev = afd.evaluar(motor.letras)
        recorrido = [afd.estado_inicial] + [p.destino for p in ev.traza if p.destino != p.origen]
        if afd.estado_actual != ev.estado_final:
            recorrido.append(afd.estado_actual)
        futuro: list[str] = []
        candidatas = self.sistema.palabras_que_empiezan(motor.letras)
        if afd.resultado is Resultado.EN_PROGRESO and candidatas:
            # Estados que faltan para cada palabra posible; si todas pasan por los
            # mismos estados (pasa mucho en el AFD minimizado), se muestran.
            caminos = []
            for palabra in candidatas:
                q, camino = afd.estado_actual, []
                for s in palabra[len(motor.letras):] + ([afd.simbolo_fin] if afd.simbolo_fin else []):
                    q = afd.transiciones[q][s]
                    camino.append(q)
                caminos.append(tuple(camino))
            if len(set(caminos)) == 1:
                futuro = list(caminos[0])
        return recorrido, futuro

    def _refrescar_afd(self) -> None:
        afd, motor = self.motor.afd, self.motor
        letras = list(motor.letras)
        resultado = afd.resultado
        candidatas = self.sistema.palabras_que_empiezan(letras)
        esperados = motor.simbolos_esperados()
        fin = afd.simbolo_fin

        # Chip de la tarjeta de cadena
        chip = {Resultado.EN_PROGRESO: ("En progreso", "aviso"), Resultado.ACEPTADA: ("Aceptada", "exito"),
                Resultado.RECHAZADA: ("Rechazada", "error")}[resultado]
        self.t_cadena.chip.set(*chip)

        # Casillas
        unica = candidatas[0] if len(candidatas) == 1 else None
        largo = len(unica) if unica else max([len(p) for p in candidatas] + [len(letras), 4])
        for i, casilla in enumerate(self.casillas):
            casilla.setVisible(i < largo)
            if i < len(letras):
                tipo = "llena"
                if resultado is Resultado.ACEPTADA:
                    tipo = "fin"
                elif resultado is Resultado.RECHAZADA and i == len(letras) - 1 and not candidatas:
                    tipo = "error"
                casilla.fijar(letras[i], tipo)
            else:
                casilla.fijar(unica[i] if unica and i < len(unica) else "", "pendiente")

        letras_esperadas = [s for s in esperados if s != fin]
        if resultado is Resultado.ACEPTADA:
            self.lbl_siguiente.setText(f"✓ Palabra reconocida: {motor.palabra}")
        elif resultado is Resultado.RECHAZADA:
            self.lbl_siguiente.setText("✗ La secuencia no forma ninguna palabra del vocabulario")
        elif fin in esperados and letras:
            self.lbl_siguiente.setText("← palabra completa: baje la mano para terminar")
        elif letras_esperadas:
            self.lbl_siguiente.setText("← siguiente esperado: " + " o ".join(letras_esperadas))
        else:
            self.lbl_siguiente.setText("")

        # Tarjeta "Ahora haz la seña"
        self._letra_guia = None
        if resultado is Resultado.ACEPTADA:
            self.letra_sigue.fijar("✓")
            self.lbl_sigue_titulo.setText(f"Palabra reconocida: {motor.palabra}")
            self.lbl_sigue_texto.setText("El autómata vuelve a q0 en unos segundos, o use «Reiniciar autómata».")
        elif resultado is Resultado.RECHAZADA:
            self.letra_sigue.fijar("✗", apagada=True)
            self.lbl_sigue_titulo.setText("Secuencia rechazada")
            self.lbl_sigue_texto.setText("Reinicie el autómata (Esc) para intentarlo de nuevo.")
        elif fin in esperados and letras:
            self.letra_sigue.fijar(fin)
            self.lbl_sigue_titulo.setText("Ahora baja la mano para terminar")
            self.lbl_sigue_texto.setText("Mantenla fuera del cuadro unos 1,5 s (o presiona Espacio).")
        elif len(letras_esperadas) == 1:
            letra = letras_esperadas[0]
            self._letra_guia = letra
            self.letra_sigue.fijar(letra)
            self.lbl_sigue_titulo.setText(f"Ahora haz la seña: {letra}")
            pasos = self.sistema.vocabulario.obtener(letra).instrucciones if letra in self.sistema.vocabulario.ids else []
            self.lbl_sigue_texto.setText(pasos[0] if pasos else "Consulte la guía de señas para ver cómo se hace.")
        else:
            self.letra_sigue.fijar("?")
            inicio = not letras
            lista = ", ".join(letras_esperadas[:-1]) + " o " + letras_esperadas[-1] if len(letras_esperadas) > 1 else "".join(letras_esperadas)
            self.lbl_sigue_titulo.setText(("Empieza a deletrear: " if inicio else "Ahora haz la seña: ") + lista)
            self.lbl_sigue_texto.setText("Depende de la palabra que quiera formar.")
        self.btn_como.setEnabled(self._letra_guia is not None)

        # Tarjeta del AFD
        recorrido, futuro = self._camino()
        nodos = (recorrido + futuro)[-MAX_NODOS:]
        n_rec = len(recorrido) - max(0, len(recorrido) + len(futuro) - MAX_NODOS)
        for i, nodo in enumerate(self.nodos):
            if i >= len(nodos):
                nodo.hide()
                continue
            q = nodos[i]
            nodo.show()
            es_actual = i == n_rec - 1
            if q == afd.estado_rechazo:
                tipo = "rechazo"
            elif q in afd.estados_aceptacion:
                tipo = "final_actual" if es_actual else "final"
            else:
                tipo = "actual" if es_actual else "normal"
            nodo.fijar(q, tipo)
        if len(candidatas) and len(candidatas) <= 3:
            self.t_afd.chip.set(" · ".join("".join(p) for p in candidatas), "primario")
        else:
            self.t_afd.chip.set(f"{len(self.sistema.palabras)} palabras", "primario")
        self.dato_estado.set(afd.estado_actual)
        self.dato_esperado.set(" o ".join("# (fin)" if s == fin else s for s in esperados) or "—")

        # Historial
        entradas = list(reversed(motor.historial.entradas[-MAX_HISTORIAL:]))
        self.lbl_hist_vacio.setVisible(not entradas)
        for i, (hora, chip_w, texto) in enumerate(self._filas_hist):
            visible = i < len(entradas)
            for w in (hora, chip_w, texto):
                w.setVisible(visible)
            if not visible:
                continue
            e = entradas[i]
            hora.setText(e.hora[11:19])
            variante = "neutro" if e.simbolo == motor.vacio else ("exito" if e.simbolo == fin else "primario")
            chip_w.set(e.simbolo, variante)
            texto.setText(f"{e.origen} → {e.destino}" + ("  (sin cambio)" if e.origen == e.destino else ""))

    # ------------------------------------------------------------------ #
    def _pausar(self) -> None:
        pausa = not self.ventana.camara_en_pausa
        self.ventana.pausar_camara(pausa)
        self.btn_pausa.setText("Reanudar captura" if pausa else "Pausar captura")

    def _alternar_landmarks(self) -> None:
        self.video.mostrar_landmarks = not self.video.mostrar_landmarks
        self.btn_landmarks.setText("Ocultar landmarks" if self.video.mostrar_landmarks else "Mostrar landmarks")
        self.video.update()

    def _ver_como(self) -> None:
        if self._letra_guia:
            self.ventana.ir_a("guia", letra=self._letra_guia)

    def resumen_texto(self) -> str:  # usado en pruebas
        return f"{self.motor.afd.estado_actual} {self.motor.palabra} {self.motor.afd.resultado.value}"

