"""Diagrama de estados del AFD dibujado con QGraphicsView (RF11).

Disposición por niveles: cada columna agrupa los estados que están a la misma
distancia (en letras) del estado inicial. No se dibujan qR ni los bucles de ∅:
se explican en una nota para que el diagrama siga siendo legible con 24 letras en Σ.

Rueda del ratón: zoom · arrastrar: desplazar.
"""
from __future__ import annotations

import math
from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsPathItem,
    QGraphicsPolygonItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
)

from lsc.automata.afd import AFD, Paso, Resultado
from lsc.gui import tema as E

R = 22  # radio de los estados
DX = 135  # separación horizontal entre niveles
DY = 78  # separación vertical


class DiagramaAFD(QGraphicsView):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(QBrush(E.color(E.SUPERFICIE)))
        self.setMinimumSize(320, 240)
        self._afd: AFD | None = None
        self._ocupado: list[QRectF] = []
        self._nodos: dict[str, list[QGraphicsEllipseItem]] = {}
        self._centros: dict[str, QPointF] = {}
        self._aristas: dict[tuple[str, str], tuple[QGraphicsPathItem, QGraphicsPolygonItem]] = {}
        self.mostrar_prefijos = True

    # ------------------------------------------------------------------ #
    def set_afd(self, afd: AFD) -> None:
        self._afd = afd
        self._construir()
        self.ajustar()

    def ajustar(self) -> None:
        rect = self.scene().itemsBoundingRect().adjusted(-20, -20, 20, 20)
        self.resetTransform()
        self.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)
        if self.transform().m11() > 1.4:  # no agrandar demasiado los AFD pequeños
            self.resetTransform()
            self.scale(1.4, 1.4)
        self.centerOn(rect.center())

    def wheelEvent(self, evento) -> None:  # noqa: N802 (API de Qt)
        factor = 1.15 ** (evento.angleDelta().y() / 120)
        self.scale(factor, factor)

    # ------------------------------------------------------------------ #
    def _niveles(self) -> dict[str, int]:
        afd = self._afd
        nivel = {afd.estado_inicial: 0}
        cola = deque([afd.estado_inicial])
        while cola:
            q = cola.popleft()
            for _, d, _ in (a for a in afd.aristas(ocultar_vacio=True) if a[0] == q):
                if d not in nivel:
                    nivel[d] = nivel[q] + 1
                    cola.append(d)
        maximo = max(nivel.values(), default=0)
        for q in afd.estados:  # inalcanzables (solo en AFD manuales): al final
            if q not in nivel and q != afd.estado_rechazo:
                nivel[q] = maximo + 1
        return nivel

    def _posiciones(self) -> dict[str, QPointF]:
        afd = self._afd
        nivel = self._niveles()
        columnas: dict[int, list[str]] = {}
        for q in afd.estados:
            if q in nivel:
                columnas.setdefault(nivel[q], []).append(q)
        predecesores: dict[str, list[str]] = {}
        for o, d, _ in afd.aristas(ocultar_vacio=True):
            if o != d:
                predecesores.setdefault(d, []).append(o)
        fila: dict[str, float] = {}
        for c in sorted(columnas):
            def baricentro(q: str) -> float:
                ps = [fila[p] for p in predecesores.get(q, []) if p in fila]
                return sum(ps) / len(ps) if ps else 0.0

            orden = sorted(columnas[c], key=lambda q: (baricentro(q), afd.estados.index(q)))
            n = len(orden)
            for i, q in enumerate(orden):
                fila[q] = i - (n - 1) / 2
        return {q: QPointF(nivel[q] * DX, fila[q] * DY) for q in fila}

    def _construir(self) -> None:
        escena = self.scene()
        escena.clear()
        self._nodos.clear()
        self._aristas.clear()
        afd = self._afd
        if afd is None:
            return
        self._centros = pos = self._posiciones()
        nivel_de = {q: round(p.x() / DX) for q, p in pos.items()}
        # Zonas ocupadas (estados + etiquetas ya puestas) para que las etiquetas no se encimen.
        self._ocupado: list[QRectF] = []
        for q, p in pos.items():
            self._ocupado.append(QRectF(p.x() - R, p.y() - R, 2 * R, 2 * R))
            if self.mostrar_prefijos and afd.etiquetas.get(q):
                ancho = min(len(afd.etiquetas[q]), 18) * 5.2  # ancho aproximado del texto de prefijos
                self._ocupado.append(QRectF(p.x() - ancho / 2, p.y() + R, ancho, 14))

        # Aristas primero (quedan debajo de los estados). Las horizontales se colocan
        # antes porque su etiqueta tiene menos espacio para moverse.
        aristas = [a for a in afd.aristas(ocultar_vacio=True) if a[0] in pos and a[1] in pos]
        aristas.sort(key=lambda a: abs(pos[a[0]].y() - pos[a[1]].y()) > 1)
        for o, d, simbolos in aristas:
            texto = ", ".join(simbolos)
            if o == d:
                self._bucle(pos[o], texto, (o, d))
                continue
            p1, p2 = pos[o], pos[d]
            curva = 0.0 if nivel_de[d] == nivel_de[o] + 1 else 45.0
            self._arista(p1, p2, curva, texto, (o, d))

        # Flecha de inicio
        p0 = pos[afd.estado_inicial]
        self._linea_con_flecha(QPointF(p0.x() - R - 34, p0.y()), QPointF(p0.x() - R, p0.y()), E.TEXTO_SUAVE)

        # Estados
        fuente = QFont()
        fuente.setPointSizeF(9.5)
        fuente.setBold(True)
        fuente_pref = QFont()
        fuente_pref.setPointSizeF(7.5)
        for q, p in pos.items():
            items = []
            c = QGraphicsEllipseItem(p.x() - R, p.y() - R, 2 * R, 2 * R)
            c.setPen(QPen(E.color("#c9ced6"), 1.6))
            c.setBrush(QBrush(E.color(E.SUPERFICIE)))
            c.setZValue(2)
            c.setToolTip(f"{q}: {afd.etiquetas.get(q, '')}")
            escena.addItem(c)
            items.append(c)
            if q in afd.estados_aceptacion:
                c.setPen(QPen(E.color(E.EXITO), 2))
                c.setBrush(QBrush(E.color(E.EXITO_SUAVE)))
                c2 = QGraphicsEllipseItem(p.x() - R + 4, p.y() - R + 4, 2 * R - 8, 2 * R - 8)
                c2.setPen(QPen(E.color(E.EXITO), 1.4))
                c2.setZValue(3)
                escena.addItem(c2)
                items.append(c2)
            t = QGraphicsSimpleTextItem(q)
            t.setFont(fuente)
            t.setBrush(QBrush(E.color(E.EXITO if q in afd.estados_aceptacion else "#4b5563")))
            t.setZValue(4)
            br = t.boundingRect()
            t.setPos(p.x() - br.width() / 2, p.y() - br.height() / 2)
            escena.addItem(t)
            if self.mostrar_prefijos and afd.etiquetas.get(q):
                etiqueta = afd.etiquetas[q]
                if len(etiqueta) > 18:
                    etiqueta = etiqueta[:17] + "…"
                tp = QGraphicsSimpleTextItem(etiqueta)
                tp.setFont(fuente_pref)
                tp.setBrush(QBrush(E.color(E.TEXTO_SUAVE)))
                tp.setZValue(4)
                bp = tp.boundingRect()
                tp.setPos(p.x() - bp.width() / 2, p.y() + R + 2)
                escena.addItem(tp)
            self._nodos[q] = items

        # Nota
        nota = QGraphicsSimpleTextItem(
            f"∅ conserva el estado en todos los estados  ·  toda transición no dibujada va a {afd.estado_rechazo or 'rechazo'}"
        )
        f = QFont()
        f.setPointSizeF(8.5)
        nota.setFont(f)
        nota.setBrush(QBrush(E.color(E.TEXTO_SUAVE)))
        alto = max((p.y() for p in pos.values()), default=0)
        nota.setPos(-R - 34, alto + R + 26)
        escena.addItem(nota)

    # ------------------------------------------------------------------ #
    def _arista(self, p1: QPointF, p2: QPointF, curva: float, texto: str, clave) -> None:
        dx, dy = p2.x() - p1.x(), p2.y() - p1.y()
        largo = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / largo, dx / largo
        ctrl = QPointF((p1.x() + p2.x()) / 2 + nx * curva, (p1.y() + p2.y()) / 2 + ny * curva)
        ini = self._borde(p1, ctrl)
        fin = self._borde(p2, ctrl)
        camino = QPainterPath(ini)
        camino.quadTo(ctrl, fin)
        item = QGraphicsPathItem(camino)
        item.setPen(QPen(E.color("#9ca3af"), 1.3))
        item.setZValue(0)
        self.scene().addItem(item)
        flecha = self._flecha(fin, ctrl, E.TEXTO_SUAVE)
        self._aristas[clave] = (item, flecha)
        if abs(dy) < 1 and curva == 0:
            posiciones = (0.5, 0.38, 0.62)
        elif curva != 0:  # curvas: su punto medio ya está separado de las rectas
            posiciones = (0.5, 0.4, 0.6, 0.3, 0.7)
        else:  # diagonales: lejos del centro, donde suelen cruzarse
            posiciones = (0.3, 0.7, 0.4, 0.6, 0.22, 0.78, 0.5)
        self._etiqueta([camino.pointAtPercent(t) for t in posiciones], texto)

    def _bucle(self, p: QPointF, texto: str, clave) -> None:
        camino = QPainterPath(QPointF(p.x() - 8, p.y() - R + 2))
        camino.cubicTo(QPointF(p.x() - 26, p.y() - R - 36), QPointF(p.x() + 26, p.y() - R - 36),
                       QPointF(p.x() + 8, p.y() - R + 2))
        item = QGraphicsPathItem(camino)
        item.setPen(QPen(E.color("#9ca3af"), 1.3))
        self.scene().addItem(item)
        flecha = self._flecha(QPointF(p.x() + 8, p.y() - R + 2), QPointF(p.x() + 20, p.y() - R - 20), E.TEXTO_SUAVE)
        self._aristas[clave] = (item, flecha)
        self._etiqueta([QPointF(p.x(), p.y() - R - 32)], texto)

    def _etiqueta(self, candidatos: list[QPointF], texto: str) -> None:
        """Coloca la etiqueta en el primer punto candidato que no choque con otra."""
        t = QGraphicsSimpleTextItem(texto)
        f = QFont()
        f.setPointSizeF(9)
        f.setBold(True)
        t.setFont(f)
        t.setBrush(QBrush(E.color(E.PRIMARIO)))
        br = t.boundingRect()

        def caja(p: QPointF) -> QRectF:
            return QRectF(p.x() - br.width() / 2 - 3, p.y() - br.height() / 2 - 1, br.width() + 6, br.height() + 2)

        def choque(p: QPointF) -> float:
            """Área encimada con lo ya colocado (con margen para que no queden pegadas)."""
            c = caja(p).adjusted(-8, -3, 8, 3)
            total = 0.0
            for o in self._ocupado:
                i = c.intersected(o)
                if not i.isEmpty():
                    total += i.width() * i.height()
            return total

        punto = next((p for p in candidatos if choque(p) == 0), None)
        if punto is None:
            punto = min(candidatos, key=choque)
        self._ocupado.append(caja(punto))
        fondo = QGraphicsRectItem(caja(punto))
        fondo.setBrush(QBrush(E.color(E.SUPERFICIE)))
        fondo.setPen(QPen(Qt.PenStyle.NoPen))
        fondo.setZValue(1)
        t.setPos(punto.x() - br.width() / 2, punto.y() - br.height() / 2)
        t.setZValue(1.5)
        self.scene().addItem(fondo)
        self.scene().addItem(t)

    @staticmethod
    def _borde(centro: QPointF, hacia: QPointF) -> QPointF:
        dx, dy = hacia.x() - centro.x(), hacia.y() - centro.y()
        d = math.hypot(dx, dy) or 1.0
        return QPointF(centro.x() + dx / d * R, centro.y() + dy / d * R)

    def _flecha(self, punta: QPointF, desde: QPointF, color: str) -> QGraphicsPolygonItem:
        ang = math.atan2(punta.y() - desde.y(), punta.x() - desde.x())
        tam = 9
        a = QPointF(punta.x() - tam * math.cos(ang - 0.4), punta.y() - tam * math.sin(ang - 0.4))
        b = QPointF(punta.x() - tam * math.cos(ang + 0.4), punta.y() - tam * math.sin(ang + 0.4))
        pol = QGraphicsPolygonItem(QPolygonF([punta, a, b]))
        pol.setBrush(QBrush(E.color(color)))
        pol.setPen(QPen(Qt.PenStyle.NoPen))
        pol.setZValue(0.5)
        self.scene().addItem(pol)
        return pol

    def _linea_con_flecha(self, a: QPointF, b: QPointF, color: str) -> None:
        linea = QGraphicsPathItem(QPainterPath(a))
        camino = QPainterPath(a)
        camino.lineTo(b)
        linea.setPath(camino)
        linea.setPen(QPen(E.color(color), 1.4))
        self.scene().addItem(linea)
        self._flecha(b, a, color)

    # ------------------------------------------------------------------ #
    def resaltar(self, traza: list[Paso], resultado: Resultado | None = None) -> None:
        """Marca el recorrido de una traza; el último estado se colorea según el resultado."""
        self.limpiar_resaltado()
        if self._afd is None:
            return
        visitados = {self._afd.estado_inicial}
        for paso in traza:
            visitados.add(paso.destino)
            arista = self._aristas.get((paso.origen, paso.destino))
            if arista and paso.simbolo != self._afd.simbolo_vacio:
                arista[0].setPen(QPen(E.color(E.ACENTO), 2.6))
                arista[1].setBrush(QBrush(E.color(E.ACENTO)))
        for q in visitados:
            if q in self._nodos:
                self._nodos[q][0].setPen(QPen(E.color(E.ACENTO), 2.4))
                self._nodos[q][0].setBrush(QBrush(E.color(E.ACENTO_SUAVE)))
        final = traza[-1].destino if traza else self._afd.estado_inicial
        if final in self._nodos and resultado is not None:
            fondo = {Resultado.ACEPTADA: E.ACEPTADA_SUAVE, Resultado.RECHAZADA: E.RECHAZADA_SUAVE}.get(resultado, E.ACENTO_SUAVE)
            borde = {Resultado.ACEPTADA: E.ACEPTADA, Resultado.RECHAZADA: E.RECHAZADA}.get(resultado, E.ACENTO)
            self._nodos[final][0].setBrush(QBrush(E.color(fondo)))
            self._nodos[final][0].setPen(QPen(E.color(borde), 3))

    def limpiar_resaltado(self) -> None:
        for q, items in self._nodos.items():
            final = self._afd is not None and q in self._afd.estados_aceptacion
            items[0].setPen(QPen(E.color(E.EXITO if final else "#c9ced6"), 2 if final else 1.6))
            items[0].setBrush(QBrush(E.color(E.EXITO_SUAVE if final else E.SUPERFICIE)))
        for linea, flecha in self._aristas.values():
            linea.setPen(QPen(E.color("#9ca3af"), 1.3))
            flecha.setBrush(QBrush(E.color(E.TEXTO_SUAVE)))
