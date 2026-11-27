"""Pruebas de la interfaz sin pantalla ni cámara. Se omiten si PySide6 no está instalado."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from conftest import dataset_sintetico  # noqa: E402
from lsc.automata.afd import Resultado  # noqa: E402
from lsc.fabrica import construir_sistema  # noqa: E402
from lsc.gui.app import VentanaPrincipal, crear_aplicacion  # noqa: E402
from lsc.pipeline import ResultadoProcesamiento  # noqa: E402
from lsc.vision.detector_manos import DeteccionMano  # noqa: E402


@pytest.fixture
def ventana(config_temporal):
    app = crear_aplicacion([])
    v = VentanaPrincipal(construir_sistema(config_temporal), usar_camara=False)
    v.show()
    app.processEvents()
    yield v
    v.close()


def _resultado(etiqueta=None, confianza=0.0, vector=True):
    puntos = np.stack([np.linspace(0.4, 0.6, 21), np.linspace(0.8, 0.3, 21), np.zeros(21)], axis=1).astype(np.float32)
    det = DeteccionMano(puntos, "Right", 0.99)
    return ResultadoProcesamiento(det, np.random.default_rng(0).normal(size=63).astype(np.float32) if vector else None,
                                  etiqueta, confianza, {"deteccion": 20.0})


def _imagen():
    from PySide6.QtGui import QImage

    img = QImage(64, 48, QImage.Format.Format_RGB888)
    img.fill(0)
    return img


def test_navegacion_y_encabezado(ventana):
    for clave, titulo in [("afd", "Autómata (AFD)"), ("captura", "Captura de datos"),
                          ("resultados", "Resultados"), ("guia", "Guía de señas"),
                          ("reconocimiento", "Reconocimiento en vivo")]:
        ventana.ir_a(clave)
        assert ventana.lbl_titulo.text() == titulo
        assert ventana._botones_nav[clave].isChecked()
    assert "6 palabras" in ventana.chip_vocab.text()


# --- 01 · Reconocimiento --------------------------------------------------- #
def test_deletrear_con_el_teclado(ventana):
    rec = ventana.vistas["reconocimiento"]
    assert rec.lbl_sigue_titulo.text().startswith("Empieza a deletrear")
    for letra in "PAT":
        rec.simular_letra(letra)
    assert rec.casillas[3].text() == "O"  # la única palabra posible se completa en gris
    assert rec.lbl_sigue_titulo.text() == "Ahora haz la seña: O"
    rec.simular_letra("O")
    assert rec.dato_esperado.valor.text() == "# (fin)"
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent

    rec.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, " "))
    assert rec.motor.afd.resultado is Resultado.ACEPTADA
    assert rec.t_cadena.chip.text() == "Aceptada"
    assert "PATO" in rec.lbl_siguiente.text()
    tipos = [n.tipo for n in rec.nodos if n.isVisible()]
    assert tipos[-1] == "final_actual"


def test_palabra_invalida_y_reinicio(ventana):
    rec = ventana.vistas["reconocimiento"]
    for letra in "CAX":
        rec.simular_letra(letra)
    assert rec.motor.afd.resultado is Resultado.RECHAZADA
    assert rec.t_cadena.chip.text() == "Rechazada"
    assert any(n.tipo == "rechazo" for n in rec.nodos if n.isVisible())
    rec.reiniciar()
    assert rec.motor.afd.estado_actual == rec.motor.afd.estado_inicial


def test_letra_dinamica_no_esta_en_sigma(ventana):
    rec = ventana.vistas["reconocimiento"]
    rec.simular_letra("G")
    assert "no está en Σ" in rec.lbl_det_estado.text()


def test_fotograma_con_mano_sin_modelo(ventana):
    rec = ventana.vistas["reconocimiento"]
    rec.recibir_fotograma(_imagen(), _resultado())
    assert rec.t_det.chip.text() == "Sin modelo"
    assert "Mano derecha detectada" in [t for t, _ in rec.video.letreros_izq]


def test_fotograma_con_modelo_alimenta_el_motor(ventana):
    ventana.clasificador = object()  # basta con que exista
    rec = ventana.vistas["reconocimiento"]
    for _ in range(rec.motor.estabilizador.fotogramas):
        rec.recibir_fotograma(_imagen(), _resultado("C", 0.95))
    assert rec.motor.letras == ["C"]
    assert rec.t_det.chip.text() == "Estable"
    assert "95 %" in rec.barra_conf.fila.valor.text()


# --- 02 · Autómata --------------------------------------------------------- #
def test_vista_afd(ventana):
    a = ventana.vistas["afd"]
    a.ed_cadena.setText("CASA#")
    a.evaluar()
    assert a.chip_res.text().startswith("Aceptada")
    a.ed_cadena.setText("C A S A #")
    a.paso_a_paso()
    assert a.chip_res.text() == "Paso 1 de 5"
    a.version.seleccionar("trie")
    assert a.tabla.rowCount() == 30
    a.version.seleccionar("minimo")
    assert a.tabla.rowCount() == 14
    assert "Rechazada" == a.t_ejemplo.chip.text()


# --- 03 · Captura ---------------------------------------------------------- #
def test_captura_requiere_consentimiento_y_guarda(ventana):
    c = ventana.vistas["captura"]
    ventana.ir_a("captura")
    c._hay_detector = True
    c.capturar(3)
    assert c._pendientes == 0 and "consentimiento" in c.lbl_estado.text()
    c.chk_consentimiento.setChecked(True)
    c.op_sena.seleccionar("B")
    c.capturar(3)
    for _ in range(3 * 4):  # con 3 fotogramas de espera entre muestras
        c.recibir_fotograma(_imagen(), _resultado())
    assert c.almacen.conteo_por_sena() == {"B": 3}
    assert c.dato_total.valor.text() == "3"
    c.descartar()
    assert c.almacen.total == 0


# --- 04 · Resultados ------------------------------------------------------- #
def test_resultados_sin_y_con_modelo(ventana, config_temporal):
    r = ventana.vistas["resultados"]
    assert r.m_exactitud.valor.text() == "—"
    assert r.d_validas.valor.text() == "7 / 7"
    dataset_sintetico(config_temporal["datos"]["muestras"])
    from lsc.clasificacion.entrenamiento import entrenar_desde_csv

    s = ventana.sistema
    rep = entrenar_desde_csv(s.ruta("datos", "muestras"), s.ruta("clasificacion", "modelo"), s.ruta("clasificacion", "reporte"))
    r._fin_entrenamiento(rep)
    assert r.m_exactitud.valor.text().endswith("%")
    assert r.tabla.rowCount() == 4 and r.tabla.isVisibleTo(r)
    assert ventana.clasificador is not None
    assert r.t_modelo.chip.text().startswith("Entrenado")


# --- 05 · Guía ------------------------------------------------------------- #
def test_guia(ventana):
    g = ventana.vistas["guia"]
    assert len(g._fichas) == 27
    assert g.lbl_nombre.text() == "Vocal O" and g._pasos.count() == 3
    g.filtro.seleccionar("movimiento")
    assert sum(f.isVisibleTo(g) for f in g._fichas.values()) == 4
    ventana.ir_a("guia", letra="C")
    assert g.lbl_letra.text() == "C" and g._fichas["C"].isChecked()
    assert not g.chip_vocab.isHidden()
    g.seleccionar("G")
    assert not g.btn_practicar.isEnabled()


def test_recargar_configuracion(ventana):
    ventana.recargar()
    assert ventana.vistas["afd"].tabla.rowCount() > 0


def test_hilo_camara_con_camara_falsa(config_temporal, monkeypatch):
    """El hilo entrega fotogramas aunque falte el modelo de MediaPipe, y avisa del problema."""
    import time as _time

    from lsc.gui import hilo_camara

    class CamaraFalsa:
        def __init__(self, *a, **k):
            pass

        def abrir(self):
            pass

        def leer(self):
            _time.sleep(0.01)
            return np.zeros((48, 64, 3), np.uint8)

        def cerrar(self):
            pass

    monkeypatch.setattr(hilo_camara, "Camara", CamaraFalsa)
    app = crear_aplicacion([])
    hilo = hilo_camara.HiloCamara(construir_sistema(config_temporal))
    recibidos, problemas = [], []
    hilo.fotograma.connect(lambda img, res: recibidos.append((img.width(), res)))
    hilo.problema.connect(lambda tipo, msg: problemas.append(tipo))
    hilo.start()
    fin = _time.monotonic() + 3
    while len(recibidos) < 3 and _time.monotonic() < fin:
        app.processEvents()
        _time.sleep(0.01)
    hilo.detener()
    app.processEvents()
    assert problemas == ["modelo"]
    assert len(recibidos) >= 3 and recibidos[0] == (64, None)
