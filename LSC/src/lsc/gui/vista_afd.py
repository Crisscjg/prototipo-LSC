"""02 · Autómata (AFD) (CU03 · RF11, RF12).

Diagrama de estados, función de transición δ, definición formal y prueba de
cadenas con traza (completa o paso a paso).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
)

from lsc.automata.afd import AFD, Evaluacion
from lsc.fabrica import Sistema
from lsc.gui import tema as T
from lsc.gui.componentes import Chip, GrupoOpciones, NodoEstado, Tarjeta, boton, etiqueta
from lsc.gui.diagrama import DiagramaAFD
from lsc.gui.vista_base import Vista


class VistaAFD(Vista):
    titulo = "Autómata (AFD)"
    subtitulo = "Definición formal, función de transición y prueba de cadenas del autómata generado desde las palabras."

    def __init__(self, ventana) -> None:
        super().__init__(ventana)
        self._afd: AFD = self.sistema.afd
        self._ev: Evaluacion | None = None
        self._paso = 0
        izq, der = self._dos_columnas()

        # --- Diagrama -------------------------------------------------- #
        self.t_diag = Tarjeta("Diagrama de estados", "", "primario")
        fila = QHBoxLayout()
        self.version = GrupoOpciones([("minimo", "AFD minimizado"), ("trie", "Árbol de prefijos")])
        self.version.cambio.connect(lambda _v: self._mostrar_version())
        fila.addWidget(self.version, 1)
        self.chk_prefijos = QCheckBox("Mostrar prefijos")
        self.chk_prefijos.setChecked(True)
        self.chk_prefijos.toggled.connect(self._cambiar_prefijos)
        fila.addWidget(self.chk_prefijos)
        btn_ajustar = boton("Ajustar")
        btn_ajustar.setStyleSheet("padding: 5px 12px; font-size: 9pt;")
        fila.addWidget(btn_ajustar)
        self.t_diag.cuerpo.addLayout(fila)
        self.diagrama = DiagramaAFD()
        self.diagrama.setFixedHeight(320)
        self.diagrama.setStyleSheet("border: none;")
        btn_ajustar.clicked.connect(self.diagrama.ajustar)
        self.t_diag.cuerpo.addWidget(self.diagrama)
        fila_r = QHBoxLayout()
        fila_r.setSpacing(12)
        self.nodo_qr = NodoEstado("qR", 44)
        self.nodo_qr.fijar("qR", "rechazo")
        fila_r.addWidget(self.nodo_qr, 0, Qt.AlignmentFlag.AlignTop)
        self.lbl_qr = etiqueta("", "nota", ajustar=True)
        fila_r.addWidget(self.lbl_qr, 1)
        self.t_diag.cuerpo.addLayout(fila_r)
        izq.addWidget(self.t_diag)

        # --- Tabla δ ------------------------------------------------- #
        self.t_tabla = Tarjeta("Función de transición δ")
        self.chk_sigma = QCheckBox("Mostrar Σ completo (incluye las letras que solo llevan a qR)")
        self.chk_sigma.toggled.connect(self._llenar_tabla)
        self.t_tabla.cuerpo.addWidget(self.chk_sigma)
        self.tabla = QTableWidget()
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setShowGrid(False)
        self.tabla.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.t_tabla.cuerpo.addWidget(self.tabla)
        self.t_tabla.cuerpo.addWidget(etiqueta(
            "En verde azulado: transiciones que avanzan o mantienen el estado. En rojo: transiciones al estado de rechazo.",
            "nota", ajustar=True))
        izq.addWidget(self.t_tabla)
        izq.addStretch(1)

        # --- Panel lateral ------------------------------------------- #
        self.t_def = Tarjeta("Definición formal", "Provisional", "aviso")
        self.lbl_def = etiqueta("", "recuadro", ajustar=True)
        self.lbl_def.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.t_def.cuerpo.addWidget(self.lbl_def)
        der.addWidget(self.t_def)

        self.t_prueba = Tarjeta("Probar una cadena")
        self.t_prueba.cuerpo.setSpacing(10)
        self.t_prueba.cuerpo.addWidget(etiqueta("Cadena de entrada", "nota"))
        self.ed_cadena = QLineEdit()
        self.ed_cadena.setObjectName("cadena")
        self.ed_cadena.setPlaceholderText("C A S A #")
        self.ed_cadena.returnPressed.connect(self.evaluar)
        self.t_prueba.cuerpo.addWidget(self.ed_cadena)
        fila_b = QHBoxLayout()
        fila_b.setSpacing(8)
        self.btn_evaluar = boton("Evaluar", primario=True)
        self.btn_evaluar.clicked.connect(self.evaluar)
        self.btn_paso = boton("Paso a paso")
        self.btn_paso.clicked.connect(self.paso_a_paso)
        fila_b.addWidget(self.btn_evaluar)
        fila_b.addWidget(self.btn_paso)
        fila_b.addStretch(1)
        self.t_prueba.cuerpo.addLayout(fila_b)
        self.chip_res = Chip("", "exito")
        self.chip_res.hide()
        self.t_prueba.cuerpo.addWidget(self.chip_res)
        self.lbl_traza = etiqueta("", ajustar=True)
        self.lbl_traza.setStyleSheet(f"font-family: {T.MONO}; font-size: 9.5pt; line-height: 150%;")
        self.lbl_traza.setTextFormat(Qt.TextFormat.RichText)
        self.t_prueba.cuerpo.addWidget(self.lbl_traza)
        self.t_prueba.cuerpo.addWidget(etiqueta("Escriba las letras separadas o juntas. _ = ∅ (sin reconocimiento) · # = fin de palabra.",
                                                 "nota", ajustar=True))
        der.addWidget(self.t_prueba)

        self.t_ejemplo = Tarjeta("Ejemplo", "Rechazada", "error")
        self.lbl_ejemplo = etiqueta("", "nota", ajustar=True)
        self.t_ejemplo.cuerpo.addWidget(self.lbl_ejemplo)
        der.addWidget(self.t_ejemplo)
        der.addStretch(1)

        self.set_sistema(self.sistema)

    # ------------------------------------------------------------------ #
    def set_sistema(self, sistema: Sistema) -> None:
        self.version.setVisible(sistema.generacion is not None)
        self.version.seleccionar("minimo")
        if sistema.generacion is None:
            self._mostrar(sistema.afd)
        self._llenar_ejemplo()

    def _mostrar_version(self) -> None:
        g = self.sistema.generacion
        if g is None:
            return
        self._mostrar(g.minimo if self.version.valor() == "minimo" else g.trie)

    def _cambiar_prefijos(self, activo: bool) -> None:
        self.diagrama.mostrar_prefijos = activo
        self.diagrama.set_afd(self._afd)
        self._resaltar()

    def _mostrar(self, afd: AFD) -> None:
        self._afd = afd
        g = self.sistema.generacion
        texto_chip = f"{len(afd.estados)} estados"
        if g is not None:
            texto_chip = f"{len(g.palabras)} palabras · {texto_chip}"
        self.t_diag.chip.set(texto_chip)
        self.lbl_qr.setText(
            f"{afd.estado_rechazo or 'qR'} es el estado de rechazo (trampa): se llega con cualquier letra que no forma "
            f"ninguna palabra y ya no se sale. Todos los estados tienen un lazo con {afd.simbolo_vacio} "
            "(sin reconocimiento), que los mantiene sin cambio; esas transiciones no se dibujan."
        )
        self.lbl_def.setText(self._quintupla(afd))
        self._llenar_tabla()
        self.diagrama.set_afd(afd)
        if self._ev is not None:
            self._ev = afd.evaluar(self._ev.cadena)
        self._pintar_traza()

    @staticmethod
    def _quintupla(afd: AFD) -> str:
        F = ", ".join(q for q in afd.estados if q in afd.estados_aceptacion)
        lineas = [
            "A = (Q, Σ, δ, q₀, F)",
            f"Q = {{ {', '.join(afd.estados)} }}",
            f"Σ = {{ {', '.join(afd.alfabeto)} }}",
            f"q₀ = {afd.estado_inicial}",
            f"F = {{ {F} }}",
        ]
        if afd.simbolo_fin:
            lineas.append(f"{afd.simbolo_fin} = fin de palabra · {afd.simbolo_vacio} = sin reconocimiento")
        return "\n".join(lineas)

    def _llenar_tabla(self) -> None:
        afd = self._afd
        if self.chk_sigma.isChecked() or afd.estado_rechazo is None:
            columnas = list(afd.alfabeto)
        else:
            utiles = {a for q in afd.estados for a in afd.alfabeto
                      if q != afd.estado_rechazo and afd.transiciones[q][a] != afd.estado_rechazo}
            columnas = [a for a in afd.alfabeto if a in utiles]
        self.tabla.clear()
        self.tabla.setRowCount(len(afd.estados))
        self.tabla.setColumnCount(len(columnas) + 1)
        self.tabla.setHorizontalHeaderLabels(["δ"] + columnas)
        negrita = QFont()
        negrita.setBold(True)
        for r, q in enumerate(afd.estados):
            nombre = ("→ " if q == afd.estado_inicial else "") + q + (" (final)" if q in afd.estados_aceptacion else "")
            it = QTableWidgetItem(nombre)
            it.setFont(negrita)
            it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if q in afd.estados_aceptacion:
                it.setForeground(QBrush(T.color(T.EXITO)))
            elif q == afd.estado_rechazo:
                it.setForeground(QBrush(T.color(T.ERROR)))
            it.setToolTip(afd.etiquetas.get(q, ""))
            self.tabla.setItem(r, 0, it)
            for c, a in enumerate(columnas, start=1):
                destino = afd.transiciones[q][a]
                cel = QTableWidgetItem(destino)
                cel.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                cel.setForeground(QBrush(T.color(T.ERROR if destino == afd.estado_rechazo else T.PRIMARIO)))
                if destino != afd.estado_rechazo and a != afd.simbolo_vacio:
                    cel.setFont(negrita)
                self.tabla.setItem(r, c, cel)
        h = self.tabla.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        h.setMinimumSectionSize(38)
        self.tabla.verticalHeader().setDefaultSectionSize(32)
        alto = 32 * len(afd.estados) + h.height() + 4
        self.tabla.setFixedHeight(min(alto, 560))
        if len(columnas) > 16:
            h.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

    # ------------------------------------------------------------------ #
    def evaluar(self) -> None:
        self._ev = self._afd.evaluar(self.ed_cadena.text())
        self._paso = len(self._ev.traza)
        self._pintar_traza()

    def paso_a_paso(self) -> None:
        texto = self.ed_cadena.text()
        if self._ev is None or self._ev.cadena != self._afd.parsear_cadena(texto) or self._paso >= len(self._ev.traza):
            self._ev = self._afd.evaluar(texto)
            self._paso = 0
        self._paso = min(self._paso + 1, len(self._ev.traza))
        self._pintar_traza()

    def _pintar_traza(self) -> None:
        ev = self._ev
        if ev is None:
            self.chip_res.hide()
            self.lbl_traza.setText("")
            self.diagrama.limpiar_resaltado()
            return
        completo = self._paso >= len(ev.traza)
        lineas = []
        for i, p in enumerate(ev.traza[: self._paso]):
            ultimo = completo and i == len(ev.traza) - 1
            marca = " ✓" if ultimo and ev.aceptada else (" ✗" if ultimo and p.destino == self._afd.estado_rechazo else "")
            color = T.ERROR if p.destino == self._afd.estado_rechazo else T.TEXTO
            lineas.append(f'<span style="color:{color}">δ({p.origen}, {p.simbolo}) = {p.destino}{marca}</span>')
        if not ev.traza and completo:
            lineas.append(f'<span style="color:{T.TEXTO_SUAVE}">{ev.motivo}</span>')
        self.lbl_traza.setText("<br>".join(lineas))
        self.chip_res.show()
        if not completo:
            self.chip_res.set(f"Paso {self._paso} de {len(ev.traza)}", "primario")
        elif ev.aceptada:
            letras = "".join(s for s in ev.cadena if s not in (self._afd.simbolo_vacio, self._afd.simbolo_fin))
            self.chip_res.set(f"Aceptada · {letras} · termina en {ev.estado_final} ∈ F", "exito")
        else:
            self.chip_res.set(f"Rechazada · {ev.motivo}", "error")
        self._resaltar()

    def _resaltar(self) -> None:
        if self._ev is None:
            return
        traza = self._ev.traza[: self._paso]
        estado = traza[-1].destino if traza else self._afd.estado_inicial
        self.diagrama.resaltar(traza, self._afd.clasificar_estado(estado))

    def _llenar_ejemplo(self) -> None:
        casos = [c for c in self.sistema.casos_validacion() if not c.esperado and c.cadena]
        caso = next((c for c in casos if "cambiada" in c.descripcion), casos[0] if casos else None)
        if caso is None:
            self.t_ejemplo.hide()
            return
        afd = self.sistema.afd
        ev = afd.evaluar(caso.cadena)
        self.t_ejemplo.lbl_titulo.setText(f"Ejemplo: {' '.join(ev.cadena)}")
        self.lbl_ejemplo.setText("  →  ".join(str(p) for p in ev.traza) + f"\n{caso.descripcion}.")
        self.t_ejemplo.show()

