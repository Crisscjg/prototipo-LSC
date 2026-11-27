"""Panel de video: imagen de la cámara, esqueleto de la mano y letreros superpuestos."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from lsc.gui import tema as T
from lsc.vision.detector_manos import CONEXIONES_MANO, DeteccionMano


class PanelVideo(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._imagen: QImage | None = None
        self._deteccion: DeteccionMano | None = None
        self.mostrar_landmarks = True
        self.mensaje = "Iniciando cámara…"
        self.submensaje = ""
        self.letreros_izq: list[tuple[str, str | None]] = []  # (texto, color del punto o None)
        self.letrero_der = ""
        self.letrero_abajo = ""

    # ------------------------------------------------------------------ #
    def fijar(self, imagen: QImage | None, deteccion: DeteccionMano | None) -> None:
        self._imagen = imagen
        self._deteccion = deteccion
        self.update()

    def fijar_mensaje(self, mensaje: str, submensaje: str = "") -> None:
        self._imagen = None
        self._deteccion = None
        self.mensaje, self.submensaje = mensaje, submensaje
        self.update()

    def fijar_letreros(self, izq: list[tuple[str, str | None]], der: str = "", abajo: str = "") -> None:
        self.letreros_izq, self.letrero_der, self.letrero_abajo = izq, der, abajo
        self.update()

    # ------------------------------------------------------------------ #
    def _area_imagen(self) -> QRectF:
        """Rectángulo donde se dibuja la imagen (cubre el panel, recortando el sobrante)."""
        r = QRectF(self.rect())
        if self._imagen is None or self._imagen.isNull():
            return r
        iw, ih = self._imagen.width(), self._imagen.height()
        escala = max(r.width() / iw, r.height() / ih)
        w, h = iw * escala, ih * escala
        return QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h)

    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        recorte = QPainterPath()
        recorte.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.setClipPath(recorte)
        p.fillRect(self.rect(), T.color(T.VIDEO_FONDO))

        area = self._area_imagen()
        if self._imagen is not None and not self._imagen.isNull():
            p.drawImage(area, self._imagen)
            p.fillRect(self.rect(), QColor(11, 15, 20, 70))  # oscurece un poco para que resalte el esqueleto
        else:
            self._texto_central(p)

        if self._deteccion is not None and self.mostrar_landmarks:
            self._dibujar_mano(p, area, self._deteccion)
        self._dibujar_letreros(p)

    def _texto_central(self, p: QPainter) -> None:
        f = QFont(self.font())
        f.setPointSizeF(11)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#d1d5db"))
        r = QRectF(self.rect()).adjusted(40, 0, -40, -16 if self.submensaje else 0)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.mensaje)
        if self.submensaje:
            f.setBold(False)
            f.setPointSizeF(9)
            p.setFont(f)
            p.setPen(QColor("#9ca3af"))
            p.drawText(QRectF(self.rect()).adjusted(40, 44, -40, 0), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       self.submensaje)

    def _dibujar_mano(self, p: QPainter, area: QRectF, det: DeteccionMano) -> None:
        pts = [QPointF(area.x() + x * area.width(), area.y() + y * area.height()) for x, y, _ in det.puntos]
        verde = T.color(T.VIDEO_PUNTOS)
        # Región de interés punteada
        xs, ys = [q.x() for q in pts], [q.y() for q in pts]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        margen = max(w, h) * 0.28 + 16
        roi = QRectF(min(xs) - margen, min(ys) - margen, w + 2 * margen, h + 2 * margen)
        roi = roi.intersected(QRectF(self.rect()).adjusted(10, 10, -10, -10))
        pen = QPen(verde, 1.6, Qt.PenStyle.CustomDashLine)
        pen.setDashPattern([5, 4])
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(roi)
        # Esqueleto
        p.setPen(QPen(verde, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for a, b in CONEXIONES_MANO:
            p.drawLine(pts[a], pts[b])
        for i, q in enumerate(pts):
            p.setPen(QPen(verde if i else QColor("white"), 2))
            p.setBrush(QBrush(QColor("white") if i == 0 else T.color(T.VIDEO_FONDO)))
            p.drawEllipse(q, 5.5, 5.5)

    def _dibujar_letreros(self, p: QPainter) -> None:
        f = QFont(self.font())
        f.setPointSizeF(9)
        f.setBold(True)
        p.setFont(f)
        fm = QFontMetrics(f)

        def letrero(x: float, y: float, texto: str, punto: str | None = None, derecha: bool = False) -> float:
            ancho = fm.horizontalAdvance(texto) + 20 + (14 if punto else 0)
            alto = 26
            if derecha:
                x -= ancho
            r = QRectF(x, y, ancho, alto)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(31, 41, 55, 215))
            p.drawRoundedRect(r, 6, 6)
            tx = x + 10
            if punto:
                p.setBrush(QColor(punto))
                p.drawEllipse(QPointF(x + 14, y + alto / 2), 4, 4)
                tx += 14
            p.setPen(QColor("white"))
            p.drawText(QRectF(tx, y, ancho, alto), Qt.AlignmentFlag.AlignVCenter, texto)
            return ancho

        x = 16.0
        for texto, punto in self.letreros_izq:
            x += letrero(x, 16, texto, punto) + 6
        if self.letrero_der:
            letrero(self.width() - 16, 16, self.letrero_der, derecha=True)
        if self.letrero_abajo:
            letrero(16, self.height() - 42, self.letrero_abajo)
