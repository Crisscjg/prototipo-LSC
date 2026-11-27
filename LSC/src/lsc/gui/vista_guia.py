"""05 · Guía de señas (CU02 · RF17).

Cómo hacer cada letra del abecedario de la LSC, para quien no conoce la lengua
de señas. Indica qué letras se reconocen (estáticas), cuáles usan las palabras
del vocabulario actual y cuáles tienen movimiento.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from lsc.config import ruta_proyecto
from lsc.fabrica import Sistema
from lsc.gui import tema as T
from lsc.gui.componentes import Chip, FichaLetra, GrupoOpciones, Tarjeta, boton, etiqueta
from lsc.gui.vista_base import Vista

COLUMNAS = 6
CONSEJOS_CAMARA = [
    "Mano completa dentro del recuadro punteado.",
    "Palma y dedos visibles, sin taparlos con la otra mano.",
    "Buena luz y, si se puede, fondo liso.",
]


def _cuadro_leyenda(estilo: str) -> QLabel:
    l = QLabel()
    l.setFixedSize(14, 14)
    l.setStyleSheet(estilo + " border-radius: 3px;")
    return l


class VistaGuia(Vista):
    titulo = "Guía de señas"
    subtitulo = "Cómo hacer cada letra del abecedario de la LSC, para quien no conoce la lengua de señas."

    def __init__(self, ventana) -> None:
        super().__init__(ventana)
        self._fichas: dict[str, FichaLetra] = {}
        self._seleccion = ""
        izq, der = self._dos_columnas()

        self.t_abc = Tarjeta("Abecedario de la LSC", "", "neutro")
        self.filtro = GrupoOpciones([])
        self.filtro.cambio.connect(lambda _v: self._ubicar_fichas())
        self.t_abc.cuerpo.addWidget(self.filtro)
        self._grid_w = QWidget()
        self._grid = QGridLayout(self._grid_w)
        self._grid.setContentsMargins(0, 4, 0, 4)
        self._grid.setHorizontalSpacing(10)
        self._grid.setVerticalSpacing(10)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.t_abc.cuerpo.addWidget(self._grid_w)
        leyenda = QHBoxLayout()
        leyenda.setSpacing(6)
        for estilo, texto in (
            (f"background: {T.PRIMARIO_SUAVE}; border: 1.5px solid {T.PRIMARIO};", "En el vocabulario actual"),
            (f"background: {T.PRIMARIO};", "Seleccionada"),
            (f"background: white; border: 1px solid {T.BORDE};", "Fuera del vocabulario"),
        ):
            leyenda.addWidget(_cuadro_leyenda(estilo))
            leyenda.addWidget(etiqueta(texto, "nota"))
            leyenda.addSpacing(12)
        leyenda.addStretch(1)
        self.t_abc.cuerpo.addLayout(leyenda)
        self.lbl_dinamicas = etiqueta("", "nota", ajustar=True)
        self.t_abc.cuerpo.addWidget(self.lbl_dinamicas)
        izq.addWidget(self.t_abc)
        izq.addStretch(1)

        # --- Detalle -------------------------------------------------- #
        self.t_det = Tarjeta()
        self.foto = QLabel()
        self.foto.setFixedHeight(180)
        self.foto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.foto.setWordWrap(True)
        self.t_det.cuerpo.addWidget(self.foto)
        fila = QHBoxLayout()
        fila.setSpacing(12)
        self.lbl_letra = etiqueta("")
        self.lbl_letra.setStyleSheet(f"color: {T.PRIMARIO}; font-size: 30pt; font-weight: 800;")
        fila.addWidget(self.lbl_letra)
        col = QVBoxLayout()
        col.setSpacing(4)
        self.lbl_nombre = etiqueta("", "tarjetaTitulo")
        self.lbl_nombre.setStyleSheet("font-size: 12pt;")
        chips = QHBoxLayout()
        chips.setSpacing(6)
        self.chip_tipo = Chip("", "neutro")
        self.chip_vocab = Chip("En el vocabulario", "primario")
        chips.addWidget(self.chip_tipo)
        chips.addWidget(self.chip_vocab)
        chips.addStretch(1)
        col.addWidget(self.lbl_nombre)
        col.addLayout(chips)
        fila.addLayout(col, 1)
        self.t_det.cuerpo.addLayout(fila)

        self.t_det.cuerpo.addWidget(etiqueta("Cómo hacerla", "tarjetaTitulo"))
        self._pasos_w = QWidget()
        self._pasos = QVBoxLayout(self._pasos_w)
        self._pasos.setContentsMargins(0, 0, 0, 0)
        self._pasos.setSpacing(8)
        self.t_det.cuerpo.addWidget(self._pasos_w)
        self.t_det.cuerpo.addWidget(etiqueta("Para que la cámara la reconozca", "tarjetaTitulo"))
        self.t_det.cuerpo.addWidget(etiqueta("\n".join(f"•  {c}" for c in CONSEJOS_CAMARA), "nota", ajustar=True))
        fila_b = QHBoxLayout()
        self.btn_practicar = boton("Practicar esta seña", primario=True)
        self.btn_practicar.clicked.connect(lambda: self.ventana.ir_a("reconocimiento"))
        self.btn_fuente = boton("Ver fuente")
        self.btn_fuente.clicked.connect(self._ver_fuente)
        fila_b.addWidget(self.btn_practicar)
        fila_b.addWidget(self.btn_fuente)
        fila_b.addStretch(1)
        self.t_det.cuerpo.addLayout(fila_b)
        self.lbl_fuente = etiqueta("", "nota", ajustar=True)
        self.t_det.cuerpo.addWidget(self.lbl_fuente)
        der.addWidget(self.t_det)
        der.addStretch(1)

        self.set_sistema(self.sistema)

    # ------------------------------------------------------------------ #
    def _letras_en_palabras(self) -> set[str]:
        g = self.sistema.generacion
        return {l for p in g.palabras for l in p} if g else set(self.sistema.afd.alfabeto)

    def set_sistema(self, sistema: Sistema) -> None:
        vocab = sistema.vocabulario
        usadas = self._letras_en_palabras()
        self.t_abc.chip.set(f"{len(vocab.senas)} letras")
        en_vocab = [s.id for s in vocab.senas if s.id in usadas]
        self.filtro.fijar_opciones([
            ("todas", f"Todas ({len(vocab.senas)})"),
            ("vocabulario", f"En el vocabulario actual ({len(en_vocab)})"),
            ("estaticas", f"Estáticas ({len(vocab.estaticas)})"),
            ("movimiento", f"Con movimiento ({len(vocab.dinamicas)})"),
        ])
        for f in self._fichas.values():
            f.deleteLater()
        self._fichas.clear()
        for s in vocab.senas:
            f = FichaLetra(s.id, "Estática" if s.estatica else "Con movimiento", s.id in usadas)
            f.clicked.connect(lambda _=False, l=s.id: self.seleccionar(l))
            self._fichas[s.id] = f
        self._ubicar_fichas()
        din = ", ".join(vocab.dinamicas)
        self.lbl_dinamicas.setText(
            f"Las letras con movimiento ({din}) son señas dinámicas: el sistema tendría que analizar varios "
            "fotogramas seguidos, no una sola postura. Quedan fuera de esta versión." if din else "")
        self.lbl_fuente.setText(f"Fuente: {vocab.fuente_texto}" if vocab.fuente_texto else "")
        self.btn_fuente.setVisible(bool(vocab.fuente_url))
        primera = next((l for l in ("O",) if l in self._fichas), next(iter(self._fichas), ""))
        self.seleccionar(self._seleccion if self._seleccion in self._fichas else primera)

    def _ubicar_fichas(self) -> None:
        while self._grid.count():
            self._grid.takeAt(0)
        filtro = self.filtro.valor() or "todas"
        usadas = self._letras_en_palabras()
        vocab = self.sistema.vocabulario
        visibles = []
        for s in vocab.senas:
            ok = (filtro == "todas" or (filtro == "vocabulario" and s.id in usadas)
                  or (filtro == "estaticas" and s.estatica) or (filtro == "movimiento" and not s.estatica))
            self._fichas[s.id].setVisible(ok)
            if ok:
                visibles.append(self._fichas[s.id])
        for i, f in enumerate(visibles):
            self._grid.addWidget(f, i // COLUMNAS, i % COLUMNAS)

    def al_mostrar(self, letra: str | None = None, **_kwargs) -> None:
        if letra:
            self.filtro.seleccionar("todas")
            self.seleccionar(letra)

    def seleccionar(self, letra: str) -> None:
        if letra not in self._fichas:
            return
        self._seleccion = letra
        for l, f in self._fichas.items():
            f.setChecked(l == letra)
        s = self.sistema.vocabulario.obtener(letra)
        usada = letra in self._letras_en_palabras()
        self.lbl_letra.setText(letra)
        self.lbl_nombre.setText(s.nombre)
        self.chip_tipo.set("Estática" if s.estatica else "Con movimiento", "neutro" if s.estatica else "aviso")
        self.chip_vocab.setVisible(usada)
        self.btn_practicar.setEnabled(s.estatica)
        # Foto
        pix = QPixmap(str(ruta_proyecto(s.imagen))) if s.imagen else QPixmap()
        if not pix.isNull():
            self.foto.setPixmap(pix.scaled(320, 180, Qt.AspectRatioMode.KeepAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation))
            self.foto.setStyleSheet("border-radius: 8px;")
        else:
            self.foto.setPixmap(QPixmap())
            self.foto.setText(f"<b>Foto de referencia de la letra {letra}</b><br>"
                              f"<span style='color:{T.TEXTO_SUAVE}'>Agregar una foto propia del equipo</span>")
            self.foto.setStyleSheet(f"background: {T.SUPERFICIE_2}; border: 1.5px dashed #d1d5db; border-radius: 8px;"
                                    f" color: {T.TEXTO_SUAVE}; font-size: 9.5pt;")
        # Pasos
        while self._pasos.count():
            item = self._pasos.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                while item.layout().count():
                    w = item.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
        pasos = s.instrucciones
        if not pasos:
            self._pasos.addWidget(etiqueta(
                "Pendiente: escriba los pasos de esta letra en config/vocabulario.json (campo \"pasos\").",
                "nota", ajustar=True))
        for i, texto in enumerate(pasos, 1):
            fila = QHBoxLayout()
            fila.setSpacing(10)
            num = QLabel(str(i))
            num.setFixedSize(22, 22)
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            num.setStyleSheet(f"background: {T.PRIMARIO_SUAVE}; color: {T.PRIMARIO}; border-radius: 11px;"
                              " font-size: 8.5pt; font-weight: 700;")
            fila.addWidget(num, 0, Qt.AlignmentFlag.AlignTop)
            fila.addWidget(etiqueta(texto, ajustar=True), 1)
            self._pasos.addLayout(fila)

    def _ver_fuente(self) -> None:
        url = self.sistema.vocabulario.fuente_url
        if url:
            QDesktopServices.openUrl(QUrl(url))
