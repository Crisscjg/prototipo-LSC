"""Componentes reutilizables del diseño: tarjetas, chips, botones, nodos de estado, fichas…"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from lsc.gui import tema as T


def repulir(w: QWidget) -> None:
    """Vuelve a aplicar la hoja de estilos tras cambiar una propiedad dinámica."""
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


def etiqueta(texto: str = "", nombre: str | None = None, ajustar: bool = False) -> QLabel:
    l = QLabel(texto)
    if nombre:
        l.setObjectName(nombre)
    l.setWordWrap(ajustar)
    return l


class Chip(QLabel):
    def __init__(self, texto: str = "", variante: str = "neutro", parent=None) -> None:
        super().__init__(texto, parent)
        self.setProperty("chip", variante)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def set(self, texto: str, variante: str | None = None) -> None:
        self.setText(texto)
        if variante and variante != self.property("chip"):
            self.setProperty("chip", variante)
            repulir(self)


def boton(texto: str, primario: bool = False) -> QPushButton:
    b = QPushButton(texto)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if primario:
        b.setProperty("primario", True)
    return b


class Tarjeta(QFrame):
    """Tarjeta blanca con título y (opcional) chip a la derecha."""

    def __init__(self, titulo: str = "", chip: str | None = None, variante_chip: str = "neutro",
                 resaltada: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("tarjeta")
        if resaltada:
            self.setProperty("resaltada", True)
        self.cuerpo = QVBoxLayout(self)
        self.cuerpo.setContentsMargins(20, 18, 20, 18)
        self.cuerpo.setSpacing(12)
        self.chip: Chip | None = None
        self.lbl_titulo: QLabel | None = None
        if titulo or chip:
            fila = QHBoxLayout()
            fila.setSpacing(8)
            self.lbl_titulo = etiqueta(titulo, "tarjetaTitulo")
            fila.addWidget(self.lbl_titulo, 1)
            self.cabecera = fila
            if chip is not None:
                self.chip = Chip(chip, variante_chip)
                fila.addWidget(self.chip)
            self.cuerpo.addLayout(fila)


class FilaDato(QWidget):
    """Etiqueta a la izquierda, valor en negrita a la derecha."""

    def __init__(self, texto: str, valor: str = "—", parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.lbl = etiqueta(texto, "etiquetaDato")
        self.valor = etiqueta(valor, "valorDato")
        self.valor.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.lbl, 1)
        lay.addWidget(self.valor)

    def set(self, valor: str) -> None:
        self.valor.setText(valor)


class Barra(QProgressBar):
    def __init__(self, variante: str = "primario", parent=None) -> None:
        super().__init__(parent)
        self.setTextVisible(False)
        self.setRange(0, 1000)
        self.setProperty("variante", variante)

    def fijar(self, fraccion: float) -> None:
        self.setValue(int(max(0.0, min(1.0, fraccion)) * 1000))


class BarraConEtiqueta(QWidget):
    """'Confianza del clasificador ……… 94 %' + barra debajo."""

    def __init__(self, texto: str, variante: str = "primario", parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.fila = FilaDato(texto, "—")
        self.barra = Barra(variante)
        lay.addWidget(self.fila)
        lay.addWidget(self.barra)

    def fijar(self, fraccion: float, texto_valor: str, texto: str | None = None) -> None:
        self.barra.fijar(fraccion)
        self.fila.set(texto_valor)
        if texto is not None:
            self.fila.lbl.setText(texto)


class NodoEstado(QWidget):
    """Círculo de un estado del AFD: normal, actual, final o rechazo (como en el Figma)."""

    def __init__(self, nombre: str = "q0", tamano: int = 42, parent=None) -> None:
        super().__init__(parent)
        self.nombre = nombre
        self.tipo = "normal"  # normal | actual | final | final_actual | rechazo | pendiente
        self.setFixedSize(tamano, tamano)

    def fijar(self, nombre: str, tipo: str) -> None:
        self.nombre, self.tipo = nombre, tipo
        self.setToolTip(nombre)
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(2, 2, -2, -2)
        borde, fondo, texto = T.BORDE, T.SUPERFICIE, "#4b5563"
        if self.tipo == "actual":
            borde, fondo, texto = T.PRIMARIO, T.PRIMARIO, "white"
        elif self.tipo in ("final", "final_actual"):
            borde, fondo, texto = T.EXITO, T.EXITO_SUAVE, T.EXITO
            if self.tipo == "final_actual":
                fondo, texto = T.EXITO, "white"
        elif self.tipo == "rechazo":
            borde, fondo, texto = T.ERROR, T.ERROR_SUAVE, T.ERROR
        elif self.tipo == "pendiente":
            borde, texto = "#d1d5db", T.TEXTO_TENUE
        p.setPen(QPen(T.color(borde), 2 if self.tipo != "normal" else 1.5))
        p.setBrush(QBrush(T.color(fondo)))
        p.drawEllipse(r)
        if self.tipo in ("final", "final_actual"):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(T.color(borde if self.tipo == "final" else "white"), 1.5))
            p.drawEllipse(r.adjusted(4, 4, -4, -4))
        f = QFont(self.font())
        f.setPointSizeF(9)
        f.setBold(True)
        p.setFont(f)
        p.setPen(T.color(texto))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.nombre)


class CasillaLetra(QLabel):
    """Casilla de la cadena de entrada: llena (aceptada), pendiente (punteada) o error."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(56, 56)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.fijar("", "pendiente")

    def fijar(self, letra: str, tipo: str) -> None:
        estilos = {
            "llena": f"background: {T.PRIMARIO_SUAVE}; border: 1.5px solid {T.PRIMARIO}; color: {T.PRIMARIO};",
            "pendiente": f"background: {T.SUPERFICIE_2}; border: 1.5px dashed #d1d5db; color: #c4c9d0;",
            "error": f"background: {T.ERROR_SUAVE}; border: 1.5px solid {T.ERROR}; color: {T.ERROR};",
            "fin": f"background: {T.EXITO_SUAVE}; border: 1.5px solid {T.EXITO}; color: {T.EXITO};",
        }
        self.setText(letra)
        self.setStyleSheet(estilos[tipo] + " border-radius: 8px; font-size: 18pt; font-weight: 700;")


class LetraGrande(QLabel):
    """Recuadro con una letra grande (seña detectada, ficha de guía)."""

    def __init__(self, tamano: int = 88, puntos: float = 34, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(tamano, tamano)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._puntos = puntos
        self.fijar("—")

    def fijar(self, letra: str, apagada: bool = False) -> None:
        color = T.TEXTO_TENUE if apagada else T.PRIMARIO
        self.setText(letra)
        self.setStyleSheet(
            f"background: {T.PRIMARIO_SUAVE if not apagada else T.SUPERFICIE_2}; border-radius: 12px;"
            f" color: {color}; font-size: {self._puntos}pt; font-weight: 800;"
        )


class FlujoLayout(QLayout):
    """Distribuye los elementos en filas que se ajustan al ancho (como texto)."""

    def __init__(self, parent=None, espacio: int = 6) -> None:
        super().__init__(parent)
        self._items = []
        self._espacio = espacio
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i):  # noqa: N802
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):  # noqa: N802
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, ancho: int) -> int:  # noqa: N802
        return self._colocar(QRect(0, 0, ancho, 0), probar=True)

    def setGeometry(self, rect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._colocar(rect, probar=False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _colocar(self, rect: QRect, probar: bool) -> int:
        x, y, alto_fila = rect.x(), rect.y(), 0
        for it in self._items:
            h = it.sizeHint()
            if x + h.width() > rect.right() and alto_fila > 0:
                x = rect.x()
                y += alto_fila + self._espacio
                alto_fila = 0
            if not probar:
                it.setGeometry(QRect(QPoint(x, y), h))
            x += h.width() + self._espacio
            alto_fila = max(alto_fila, h.height())
        return y + alto_fila - rect.y()


class GrupoOpciones(QWidget):
    """Opciones tipo chip, una sola seleccionada (iluminación, fondo, seña objetivo…)."""

    cambio = Signal(str)

    def __init__(self, opciones: list[tuple[str, str]], parent=None) -> None:
        """``opciones``: lista de (valor, texto)."""
        super().__init__(parent)
        self._lay = FlujoLayout(self, espacio=6)
        self._grupo = QButtonGroup(self)
        self._grupo.setExclusive(True)
        self._botones: dict[str, QPushButton] = {}
        self.fijar_opciones(opciones)
        self._grupo.buttonClicked.connect(lambda b: self.cambio.emit(b.property("valor")))

    def fijar_opciones(self, opciones: list[tuple[str, str]]) -> None:
        for b in list(self._botones.values()):
            self._grupo.removeButton(b)
            b.deleteLater()
        while self._lay.count():
            self._lay.takeAt(0)
        self._botones.clear()
        for valor, texto in opciones:
            b = QPushButton(texto)
            b.setCheckable(True)
            b.setProperty("opcion", True)
            b.setProperty("valor", valor)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self._grupo.addButton(b)
            self._lay.addWidget(b)
            self._botones[valor] = b
        if opciones:
            self._botones[opciones[0][0]].setChecked(True)
        self.updateGeometry()

    def valor(self) -> str:
        b = self._grupo.checkedButton()
        return b.property("valor") if b else ""

    def seleccionar(self, valor: str) -> None:
        if valor in self._botones:
            self._botones[valor].setChecked(True)
            self.cambio.emit(valor)


class FichaLetra(QPushButton):
    """Ficha del abecedario (guía): letra grande + 'Estática' / 'Con movimiento'."""

    def __init__(self, letra: str, subtitulo: str, en_vocabulario: bool, parent=None) -> None:
        super().__init__(parent)
        self.letra = letra
        self.setCheckable(True)
        self.setProperty("ficha", True)
        self.setProperty("vocabulario", en_vocabulario)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(108, 88)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 10, 4, 10)
        lay.setSpacing(2)
        self._l = QLabel(letra)
        self._l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._s = QLabel(subtitulo)
        self._s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w in (self._l, self._s):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            lay.addWidget(w)
        self._en_vocab = en_vocabulario
        self.toggled.connect(self._pintar)
        self._pintar()

    def _pintar(self, *_a) -> None:
        if self.isChecked():
            c1 = c2 = "white"
        elif self._en_vocab:
            c1, c2 = T.PRIMARIO, T.PRIMARIO
        else:
            c1, c2 = T.TEXTO, T.TEXTO_SUAVE
        self._l.setStyleSheet(f"color: {c1}; font-size: 20pt; font-weight: 800; background: transparent;")
        self._s.setStyleSheet(f"color: {c2}; font-size: 8pt; background: transparent;")


def separador_vertical(alto: int = 1) -> QWidget:
    w = QWidget()
    w.setFixedHeight(alto)
    return w
