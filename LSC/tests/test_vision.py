"""Cámara, detector y procesamiento de fotogramas con fuentes simuladas (sin hardware)."""
from types import SimpleNamespace

import numpy as np
import pytest

from lsc.pipeline import ProcesadorFotograma
from lsc.vision.camara import Camara, CamaraError
from lsc.vision.detector_manos import DetectorManos, ModeloNoEncontrado


class CapturaFalsa:
    def __init__(self, abierta=True, fotogramas=3):
        self._abierta, self._n = abierta, fotogramas
        self.liberada = False

    def isOpened(self):  # noqa: N802
        return self._abierta

    def read(self):
        if self._n <= 0:
            return False, None
        self._n -= 1
        img = np.zeros((4, 6, 3), np.uint8)
        img[:, 0] = 255  # columna izquierda blanca
        return True, img

    def release(self):
        self.liberada = True


def test_camara_lee_y_espeja():
    cap = CapturaFalsa()
    with Camara(captura=cap, espejo=True) as cam:
        f = cam.leer()
        assert f[:, -1].max() == 255 and f[:, 0].max() == 0
    assert cap.liberada


def test_camara_no_abre():
    with pytest.raises(CamaraError, match="No se pudo abrir"):
        Camara(captura=CapturaFalsa(abierta=False)).abrir()


def test_camara_deja_de_enviar():
    cam = Camara(captura=CapturaFalsa(fotogramas=0))
    cam.abrir()
    with pytest.raises(CamaraError, match="dejó de enviar"):
        cam.leer()


def test_detector_sin_modelo(tmp_path):
    with pytest.raises(ModeloNoEncontrado, match="descargar-modelo"):
        DetectorManos(tmp_path / "no.task")


def _resultado_mediapipe(con_mano=True):
    puntos = [SimpleNamespace(x=0.5 + 0.01 * i, y=0.8 - 0.02 * i, z=0.0) for i in range(21)]
    return SimpleNamespace(
        hand_landmarks=[puntos] if con_mano else [],
        handedness=[[SimpleNamespace(category_name="Left", score=0.97)]] if con_mano else [],
    )


class LandmarkerFalso:
    def __init__(self, con_mano=True):
        self.con_mano, self.marcas = con_mano, []

    def detect_for_video(self, imagen, ms):
        self.marcas.append(ms)
        return _resultado_mediapipe(self.con_mano)

    def close(self):
        pass


def test_detector_convierte_el_resultado():
    lm = LandmarkerFalso()
    det = DetectorManos(None, landmarker=lm)
    d = det.detectar(np.zeros((48, 64, 3), np.uint8), 10)
    assert d.puntos.shape == (21, 3) and d.mano == "Left" and d.mano_es == "izquierda"
    det.detectar(np.zeros((48, 64, 3), np.uint8), 10)  # misma marca: se corrige para que crezca
    assert lm.marcas == [10, 11]


def test_detector_sin_mano():
    assert DetectorManos(None, landmarker=LandmarkerFalso(False)).detectar(np.zeros((8, 8, 3), np.uint8), 0) is None


class ClasificadorFalso:
    def predecir(self, vector):
        assert vector.shape == (63,)
        return "C", 0.88


def test_procesador_completo():
    proc = ProcesadorFotograma(DetectorManos(None, landmarker=LandmarkerFalso()), ClasificadorFalso())
    r = proc.procesar(np.zeros((480, 640, 3), np.uint8), 0)
    assert r.etiqueta == "C" and r.confianza == 0.88 and r.vector.shape == (63,)
    assert set(r.tiempos_ms) == {"deteccion", "normalizacion", "clasificacion"}


def test_procesador_sin_clasificador_y_sin_mano():
    r = ProcesadorFotograma(DetectorManos(None, landmarker=LandmarkerFalso()), None).procesar(np.zeros((48, 64, 3), np.uint8), 0)
    assert r.vector is not None and r.etiqueta is None
    r = ProcesadorFotograma(DetectorManos(None, landmarker=LandmarkerFalso(False))).procesar(np.zeros((48, 64, 3), np.uint8), 0)
    assert r.deteccion is None and r.vector is None


def test_detector_invierte_la_lateralidad_si_se_pide():
    # Con la imagen en espejo, MediaPipe Tasks reporta la mano derecha como "Left".
    det = DetectorManos(None, landmarker=LandmarkerFalso(), invertir_lateralidad=True)
    d = det.detectar(np.zeros((48, 64, 3), np.uint8), 0)
    assert d.mano == "Right" and d.mano_es == "derecha"


def test_la_config_por_defecto_invierte_la_lateralidad():
    from lsc.config import cargar_config_app

    assert cargar_config_app()["deteccion"]["invertir_lateralidad"] is True
