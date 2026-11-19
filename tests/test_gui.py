"""Pruebas de humo de la interfaz (sin pantalla). Se omiten si PySide6 no está instalado."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from lsc.fabrica import construir_sistema  # noqa: E402
from lsc.gui.app import VentanaPrincipal, crear_aplicacion  # noqa: E402


@pytest.fixture(scope="module")
def ventana():
    app = crear_aplicacion([])
    v = VentanaPrincipal(construir_sistema())
    v.show()
    app.processEvents()
    yield v
    v.close()


def test_evaluar_cadena_en_la_vista_afd(ventana):
    vista = ventana.vista_afd
    vista.ed_cadena.setText("CASA#")
    vista.evaluar()
    assert vista.lbl_resultado.text().startswith("ACEPTADA")
    assert vista.traza.rowCount() == 5
    vista.ed_cadena.setText("CAPA#")
    vista.evaluar()
    assert vista.lbl_resultado.text() == "RECHAZADA"


def test_cambiar_a_arbol_de_prefijos(ventana):
    vista = ventana.vista_afd
    vista.rb_trie.setChecked(True)
    assert vista.tabla.rowCount() == 30
    vista.rb_minimo.setChecked(True)
    assert vista.tabla.rowCount() == 14


def test_validacion(ventana):
    vista = ventana.vista_validacion
    vista.ejecutar()
    assert "correctos" in vista.lbl_total.text()
    assert vista.celdas["FA"].text() == "0" and vista.celdas["FR"].text() == "0"


def test_guia_lista_el_abecedario(ventana):
    vista = ventana.vista_guia
    assert vista.lista.rowCount() == len(ventana.sistema.vocabulario.senas)
    assert vista.lista_palabras.rowCount() == len(ventana.sistema.palabras)


def test_recargar_configuracion(ventana):
    ventana.recargar()
    assert ventana.vista_afd.tabla.rowCount() > 0
