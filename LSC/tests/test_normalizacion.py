import numpy as np
import pytest

from lsc.procesamiento.normalizacion import (
    TAMANO_VECTOR,
    nombres_columnas,
    normalizar_landmarks,
)


@pytest.fixture
def mano() -> np.ndarray:
    rng = np.random.default_rng(0)
    p = rng.uniform(0.3, 0.7, size=(21, 3))
    p[:, 2] = rng.uniform(-0.05, 0.05, size=21)
    p[0] = [0.5, 0.8, 0.0]  # muñeca
    p[9] = [0.5, 0.5, 0.0]  # base del dedo medio
    return p


def test_forma_y_tipo(mano):
    v = normalizar_landmarks(mano)
    assert v.shape == (TAMANO_VECTOR,)
    assert v.dtype == np.float32
    assert len(nombres_columnas()) == TAMANO_VECTOR
    assert nombres_columnas()[:3] == ["x0", "y0", "z0"]


def test_muneca_en_origen_y_palma_unitaria(mano):
    p = normalizar_landmarks(mano).reshape(21, 3)
    assert np.allclose(p[0], 0)
    assert np.linalg.norm(p[9, :2]) == pytest.approx(1.0)


def test_invariante_a_traslacion(mano):
    desplazada = mano + np.array([0.1, -0.2, 0.0])
    assert np.allclose(normalizar_landmarks(mano), normalizar_landmarks(desplazada), atol=1e-6)


def test_invariante_a_escala(mano):
    centro = mano[0]
    mas_lejos = centro + (mano - centro) * 0.5
    assert np.allclose(normalizar_landmarks(mano), normalizar_landmarks(mas_lejos), atol=1e-5)


def test_espejo_mano_izquierda(mano):
    reflejada = mano.copy()
    reflejada[:, 0] = 2 * mano[0, 0] - mano[:, 0]  # espejo respecto a la muñeca
    derecha = normalizar_landmarks(mano, mano="Right")
    izquierda = normalizar_landmarks(reflejada, mano="Left")
    assert np.allclose(derecha, izquierda, atol=1e-6)
    sin_espejo = normalizar_landmarks(reflejada, mano="Left", espejar_izquierda=False)
    assert not np.allclose(derecha, sin_espejo)


def test_relacion_de_aspecto():
    # En una imagen 4:3 un desplazamiento de 0.3 en x equivale a 0.4 en y.
    p = np.zeros((21, 3))
    p[9] = [0.0, -0.4, 0.0]
    p[8] = [0.3, 0.0, 0.0]
    v = normalizar_landmarks(p, relacion_aspecto=4 / 3).reshape(21, 3)
    assert abs(v[8, 0]) == pytest.approx(abs(v[9, 1]))


def test_forma_incorrecta():
    with pytest.raises(ValueError, match="21x3"):
        normalizar_landmarks(np.zeros((20, 3)))


def test_valores_no_finitos(mano):
    mano[3, 1] = np.nan
    with pytest.raises(ValueError, match="no finitos"):
        normalizar_landmarks(mano)


def test_puntos_degenerados():
    with pytest.raises(ValueError, match="degenerados"):
        normalizar_landmarks(np.full((21, 3), 0.5))
