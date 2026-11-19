"""Vista del autómata (CU03 · RF11, RF12).

- Quíntupla y significado de cada estado (qué prefijos representa).
- Tabla de transiciones δ.
- Diagrama de estados.
- Prueba de una cadena escrita a mano con traza paso a paso; al seleccionar un
  paso, el diagrama muestra el recorrido hasta ese punto.
- Selector para comparar el AFD minimizado con el árbol de prefijos.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QFont, QFontDatabase
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from lsc.automata.afd import AFD, Evaluacion
from lsc.fabrica import Sistema
from lsc.gui import estilos as E
from lsc.gui.diagrama import DiagramaAFD


class VistaAFD(QWidget):
    def __init__(self, sistema: Sistema, parent=None) -> None:
        super().__init__(parent)
        self._sistema = sistema
        self._afd: AFD = sistema.afd
        self._ultima: Evaluacion | None = None
        self._construir_ui()
        self.set_sistema(sistema)

    # ------------------------------------------------------------------ #
    def _construir_ui(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(12, 12, 12, 12)
        raiz.setSpacing(10)

        # Cabecera: nombre + selector de versión
        cab = QHBoxLayout()
        self.lbl_titulo = QLabel()
        self.lbl_titulo.setObjectName("titulo")
        self.lbl_info = QLabel()
        self.lbl_info.setObjectName("suave")
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(self.lbl_titulo)
        col.addWidget(self.lbl_info)
        cab.addLayout(col, 1)
        self.rb_minimo = QRadioButton("AFD minimizado")
        self.rb_trie = QRadioButton("Árbol de prefijos")
        self.grupo_version = QButtonGroup(self)
        self.grupo_version.addButton(self.rb_minimo)
        self.grupo_version.addButton(self.rb_trie)
        self.rb_minimo.setChecked(True)
        self.rb_minimo.toggled.connect(self._cambiar_version)
        cab.addWidget(self.rb_minimo)
        cab.addWidget(self.rb_trie)
        raiz.addLayout(cab)

        # Cuerpo: (quíntupla | tabla) a la izquierda, diagrama a la derecha
        divisor = QSplitter(Qt.Orientation.Horizontal)
        pestañas = QTabWidget()
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self.txt_quintupla = QPlainTextEdit(readOnly=True)
        self.txt_quintupla.setFont(mono)
        pestañas.addTab(self.txt_quintupla, "Quíntupla y estados")

        tabla_w = QWidget()
        tl = QVBoxLayout(tabla_w)
        tl.setContentsMargins(6, 6, 6, 6)
        self.chk_sigma = QCheckBox("Mostrar Σ completo (incluye letras que solo llevan a qR)")
        self.chk_sigma.toggled.connect(self._llenar_tabla)
        tl.addWidget(self.chk_sigma)
        self.tabla = QTableWidget()
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tabla.verticalHeader().setVisible(False)
        tl.addWidget(self.tabla)
        pestañas.addTab(tabla_w, "Tabla δ")
        divisor.addWidget(pestañas)

        caja_diag = QGroupBox("Diagrama de estados")
        dl = QVBoxLayout(caja_diag)
        self.diagrama = DiagramaAFD()
        dl.addWidget(self.diagrama)
        barra = QHBoxLayout()
        self.chk_prefijos = QCheckBox("Mostrar prefijos")
        self.chk_prefijos.setChecked(True)
        self.chk_prefijos.toggled.connect(self._cambiar_prefijos)
        btn_ajustar = QPushButton("Ajustar a la ventana")
        btn_ajustar.clicked.connect(self.diagrama.ajustar)
        barra.addWidget(self.chk_prefijos)
        barra.addStretch(1)
        barra.addWidget(QLabel("Rueda: zoom · arrastrar: mover"))
        barra.addWidget(btn_ajustar)
        dl.addLayout(barra)
        divisor.addWidget(caja_diag)
        divisor.setStretchFactor(0, 2)
        divisor.setStretchFactor(1, 3)
        raiz.addWidget(divisor, 3)

        # Prueba de cadenas
        caja = QGroupBox("Probar una cadena")
        cl = QVBoxLayout(caja)
        fila = QHBoxLayout()
        self.ed_cadena = QLineEdit()
        self.ed_cadena.setPlaceholderText("Ej.: CASA#   ·   C A S A #   ·   _ = ∅")
        self.ed_cadena.returnPressed.connect(self.evaluar)
        btn = QPushButton("Evaluar")
        btn.setObjectName("primario")
        btn.clicked.connect(self.evaluar)
        self.lbl_resultado = QLabel("—")
        self.lbl_resultado.setObjectName("resultado")
        self.lbl_resultado.setMinimumWidth(160)
        self.lbl_resultado.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fila.addWidget(self.ed_cadena, 1)
        fila.addWidget(btn)
        fila.addWidget(self.lbl_resultado)
        cl.addLayout(fila)
        self.lbl_motivo = QLabel()
        self.lbl_motivo.setObjectName("suave")
        cl.addWidget(self.lbl_motivo)
        self.traza = QTableWidget(0, 4)
        self.traza.setHorizontalHeaderLabels(["Paso", "Estado", "Símbolo", "Siguiente estado"])
        self.traza.verticalHeader().setVisible(False)
        self.traza.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.traza.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.traza.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.traza.itemSelectionChanged.connect(self._paso_seleccionado)
        self.traza.setMaximumHeight(170)
        cl.addWidget(self.traza)
        raiz.addWidget(caja, 2)

    # ------------------------------------------------------------------ #
    def set_sistema(self, sistema: Sistema) -> None:
        self._sistema = sistema
        hay_trie = sistema.generacion is not None
        self.rb_trie.setVisible(hay_trie)
        self.rb_minimo.setVisible(hay_trie)
        self.rb_minimo.setChecked(True)
        self._mostrar(sistema.afd)

    def _cambiar_version(self) -> None:
        g = self._sistema.generacion
        if g is None:
            return
        self._mostrar(g.minimo if self.rb_minimo.isChecked() else g.trie)

    def _cambiar_prefijos(self, activo: bool) -> None:
        self.diagrama.mostrar_prefijos = activo
        self.diagrama.set_afd(self._afd)
        self._repintar_traza()

    def _mostrar(self, afd: AFD) -> None:
        self._afd = afd
        self.lbl_titulo.setText(afd.nombre)
        partes = [afd.descripcion, f"|Q| = {len(afd.estados)}", f"|Σ| = {len(afd.alfabeto)}"]
        g = self._sistema.generacion
        if g is not None:
            partes.append(f"árbol: {g.resumen['estados_trie']} estados → minimizado: {g.resumen['estados_minimo']}")
        self.lbl_info.setText("   ·   ".join(p for p in partes if p))
        self._llenar_quintupla()
        self._llenar_tabla()
        self.diagrama.set_afd(afd)
        self._repintar_traza()

    def _llenar_quintupla(self) -> None:
        afd = self._afd
        lineas = [afd.quintupla(), ""]
        if afd.simbolo_fin:
            lineas.append(f"Símbolo de fin: {afd.simbolo_fin}  (bajar la mano al terminar de deletrear)")
        lineas.append(f"Símbolo vacío: {afd.simbolo_vacio}  (sin mano o confianza baja; conserva el estado)")
        lineas += ["", "Estados (→ inicial, * aceptación) y lo que representan:"]
        for q in afd.estados:
            marca = ("→" if q == afd.estado_inicial else " ") + ("*" if q in afd.estados_aceptacion else " ")
            lineas.append(f"  {marca} {q:<4} {afd.etiquetas.get(q, '')}")
        self.txt_quintupla.setPlainText("\n".join(lineas))

    def _llenar_tabla(self) -> None:
        afd = self._afd
        if self.chk_sigma.isChecked() or afd.estado_rechazo is None:
            columnas = list(afd.alfabeto)
        else:
            utiles = {a for q in afd.estados for a in afd.alfabeto if afd.transiciones[q][a] not in (afd.estado_rechazo,)}
            columnas = [a for a in afd.alfabeto if a in utiles]
        encabezados, filas = afd.tabla_transiciones()
        idx = [encabezados.index(a) for a in columnas]
        self.tabla.clear()
        self.tabla.setRowCount(len(filas))
        self.tabla.setColumnCount(len(columnas) + 1)
        self.tabla.setHorizontalHeaderLabels(["δ"] + columnas)
        negrita = QFont()
        negrita.setBold(True)
        for r, fila in enumerate(filas):
            item = QTableWidgetItem(fila[0])
            item.setFont(negrita)
            self.tabla.setItem(r, 0, item)
            for c, i in enumerate(idx, start=1):
                destino = fila[i]
                cel = QTableWidgetItem(destino)
                cel.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if destino == afd.estado_rechazo:
                    cel.setForeground(QBrush(E.color("#afb8c1")))
                elif destino == afd.estados[r] and columnas[c - 1] == afd.simbolo_vacio:
                    cel.setForeground(QBrush(E.color(E.TEXTO_SUAVE)))
                else:
                    cel.setFont(negrita)
                    cel.setBackground(QBrush(E.color(E.ACENTO_SUAVE)))
                self.tabla.setItem(r, c, cel)
        self.tabla.resizeColumnsToContents()

    # ------------------------------------------------------------------ #
    def evaluar(self) -> None:
        texto = self.ed_cadena.text()
        self._ultima = self._afd.evaluar(texto)
        self._repintar_traza()

    def _repintar_traza(self) -> None:
        ev = self._ultima
        self.traza.setRowCount(0)
        if ev is None:
            self.diagrama.limpiar_resaltado()
            return
        # Se reevalúa sobre el AFD mostrado (por si se cambió de versión)
        ev = self._ultima = self._afd.evaluar(ev.cadena)
        for i, paso in enumerate(ev.traza, 1):
            self.traza.insertRow(i - 1)
            for c, v in enumerate([str(i), paso.origen, paso.simbolo, paso.destino]):
                it = QTableWidgetItem(v)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.traza.setItem(i - 1, c, it)
        resultado = self._afd.clasificar_estado(ev.estado_final)
        if ev.aceptada:
            letras = "".join(s for s in ev.cadena if s not in (self._afd.simbolo_vacio, self._afd.simbolo_fin))
            self._pintar_resultado(f"ACEPTADA · {letras}", E.ACEPTADA, E.ACEPTADA_SUAVE)
        else:
            self._pintar_resultado("RECHAZADA", E.RECHAZADA, E.RECHAZADA_SUAVE)
        self.lbl_motivo.setText(f"Cadena: {' '.join(ev.cadena) or 'ε'}   →   {ev.motivo}")
        self.diagrama.resaltar(ev.traza, resultado)

    def _pintar_resultado(self, texto: str, fg: str, bg: str) -> None:
        self.lbl_resultado.setText(texto)
        self.lbl_resultado.setStyleSheet(f"color: {fg}; background: {bg};")

    def _paso_seleccionado(self) -> None:
        filas = self.traza.selectionModel().selectedRows()
        if not filas or self._ultima is None:
            return
        n = filas[0].row() + 1
        traza = self._ultima.traza[:n]
        self.diagrama.resaltar(traza, self._afd.clasificar_estado(traza[-1].destino))
