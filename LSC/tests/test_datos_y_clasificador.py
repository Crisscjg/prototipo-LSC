import numpy as np
import pytest

from conftest import dataset_sintetico
from lsc.clasificacion.clasificador import ClasificadorSenas, ModeloIncompatible
from lsc.clasificacion.entrenamiento import DatosInsuficientes, cargar_reporte, entrenar_desde_csv
from lsc.datos.muestras import AlmacenMuestras, ConsentimientoRequerido, MetadatosCaptura
from lsc.evaluacion.metricas import MedidorRendimiento, calcular_metricas, confusiones_frecuentes


# --- Muestras (RF13, RF14) ------------------------------------------------- #
def test_agregar_y_releer(tmp_path):
    ruta = tmp_path / "m.csv"
    a = AlmacenMuestras(ruta)
    meta = MetadatosCaptura("P01", consentimiento=True)
    assert a.agregar([np.zeros(63), np.ones(63)], "A", meta, "derecha") == 2
    a.agregar(np.full(63, 0.5), "B", meta)
    b = AlmacenMuestras(ruta)
    assert b.total == 3 and b.conteo_por_sena() == {"A": 2, "B": 1}
    X, y, m = b.matriz()
    assert X.shape == (3, 63) and y == ["A", "A", "B"] and m[0]["participante"] == "P01"


def test_sin_consentimiento_no_guarda(tmp_path):
    a = AlmacenMuestras(tmp_path / "m.csv")
    with pytest.raises(ConsentimientoRequerido):
        a.agregar(np.zeros(63), "A", MetadatosCaptura("P01", consentimiento=False))
    assert not (tmp_path / "m.csv").exists()


def test_descartar_ultima_rafaga(tmp_path):
    ruta = tmp_path / "m.csv"
    a = AlmacenMuestras(ruta)
    meta = MetadatosCaptura("P01", consentimiento=True)
    a.agregar([np.zeros(63)] * 3, "A", meta)
    a.agregar([np.zeros(63)] * 10, "B", meta)
    assert a.descartar_ultima() == 10
    assert a.descartar_ultima() == 0  # solo la última captura
    assert AlmacenMuestras(ruta).conteo_por_sena() == {"A": 3}


def test_csv_sin_imagenes(tmp_path):
    a = AlmacenMuestras(tmp_path / "m.csv")
    a.agregar(np.zeros(63), "A", MetadatosCaptura("P01", consentimiento=True))
    encabezado = (tmp_path / "m.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
    assert encabezado[:7] == ["fecha", "participante", "sena", "iluminacion", "fondo", "mano_dominante", "mano_detectada"]
    assert len(encabezado) == 7 + 63


def test_vector_de_tamano_incorrecto(tmp_path):
    with pytest.raises(ValueError):
        AlmacenMuestras(tmp_path / "m.csv").agregar(np.zeros(10), "A", MetadatosCaptura("P01", consentimiento=True))


# --- Entrenamiento y clasificador (RF05, RF15) ----------------------------- #
@pytest.mark.parametrize("algoritmo", ["svm", "rf"])
def test_entrenar_y_predecir(tmp_path, algoritmo):
    almacen = dataset_sintetico(tmp_path / "m.csv")
    r = entrenar_desde_csv(tmp_path / "m.csv", tmp_path / "mod.joblib", tmp_path / "rep.json", algoritmo)
    assert r["metodo_validacion"] == "por participante"
    assert set(r["participantes_prueba"]) < set(r["participantes"])
    assert r["metricas"]["exactitud"] > 0.9
    assert len(r["metricas"]["matriz"]) == len(r["clases"]) == 4
    assert cargar_reporte(tmp_path / "rep.json")["algoritmo"] == algoritmo
    clf = ClasificadorSenas.cargar(tmp_path / "mod.joblib")
    X, y, _ = almacen.matriz()
    etiqueta, confianza = clf.predecir(X[0])
    assert etiqueta == y[0] and 0 < confianza <= 1


def test_pocos_participantes_usa_particion_aleatoria(tmp_path):
    dataset_sintetico(tmp_path / "m.csv", participantes=("P01", "P02"))
    r = entrenar_desde_csv(tmp_path / "m.csv", tmp_path / "mod.joblib", tmp_path / "rep.json")
    assert r["metodo_validacion"].startswith("aleatoria")


def test_datos_insuficientes(tmp_path):
    with pytest.raises(DatosInsuficientes, match="No hay muestras"):
        entrenar_desde_csv(tmp_path / "nada.csv", tmp_path / "m.joblib", tmp_path / "r.json")
    dataset_sintetico(tmp_path / "m.csv", por_clase=3, participantes=("P01",))
    with pytest.raises(DatosInsuficientes, match="al menos"):
        entrenar_desde_csv(tmp_path / "m.csv", tmp_path / "m.joblib", tmp_path / "r.json")


def test_modelo_incompatible(tmp_path):
    import joblib

    joblib.dump({"modelo": None, "clases": [], "version_normalizacion": 999}, tmp_path / "viejo.joblib")
    with pytest.raises(ModeloIncompatible):
        ClasificadorSenas.cargar(tmp_path / "viejo.joblib")


def test_metricas():
    m = calcular_metricas(["A", "A", "B", "B"], ["A", "B", "B", "B"], ["A", "B"])
    assert m["exactitud"] == 0.75 and m["matriz"] == [[1, 1], [0, 2]]
    assert confusiones_frecuentes(["A", "B"], m["matriz"]) == [("A", "B", 1)]


def test_medidor_rendimiento():
    med = MedidorRendimiento()
    for i in range(31):
        med.registrar(i / 30, 20.0)
    assert med.fps == pytest.approx(30, rel=0.01)
    assert med.latencia_ms == 20.0 and med.latencia_media_sesion == 20.0


def test_prediccion_rapida_con_random_forest(tmp_path):
    """Regresión: con n_jobs=-1 cada predicción tardaba ~40 ms (presupuesto: 50 ms por fotograma)."""
    import time

    dataset_sintetico(tmp_path / "m.csv")
    entrenar_desde_csv(tmp_path / "m.csv", tmp_path / "rf.joblib", tmp_path / "r.json", "rf")
    clf = ClasificadorSenas.cargar(tmp_path / "rf.joblib")
    assert clf.modelo.n_jobs == 1
    x = np.zeros(63)
    clf.predecir(x)
    t0 = time.perf_counter()
    for _ in range(20):
        clf.predecir(x)
    assert (time.perf_counter() - t0) / 20 * 1000 < 25


def test_corregir_lateralidad_de_muestras_antiguas(tmp_path):
    from lsc.procesamiento.normalizacion import normalizar_landmarks

    rng = np.random.default_rng(3)
    puntos = rng.random((21, 3))
    ruta = tmp_path / "m.csv"
    a = AlmacenMuestras(ruta)
    meta = MetadatosCaptura("P01", consentimiento=True)
    # v0.2.1: la mano derecha llegaba como "Left" y se reflejaba
    a.agregar([normalizar_landmarks(puntos, "Left")], "A", meta, "izquierda")
    n = AlmacenMuestras(ruta).corregir_lateralidad(tmp_path / "respaldo.csv")
    assert n == 1 and (tmp_path / "respaldo.csv").exists()
    b = AlmacenMuestras(ruta)
    X, y, metas = b.matriz()
    # Igual a lo que produce ahora el detector corregido para la misma mano derecha
    np.testing.assert_allclose(X[0], normalizar_landmarks(puntos, "Right"), atol=1e-5)
    assert metas[0]["mano_detectada"] == "derecha" and y == ["A"]


def test_comando_corregir_lateralidad_no_se_aplica_dos_veces(tmp_path, monkeypatch, capsys):
    import lsc.__main__ as principal

    ruta = tmp_path / "muestras.csv"
    a = AlmacenMuestras(ruta)
    a.agregar([np.ones(63, np.float32)], "A", MetadatosCaptura("P01", consentimiento=True), "izquierda")
    sistema = type("S", (), {"ruta": lambda self, *_: ruta})()
    args = type("A", (), {"forzar": False})()
    assert principal.cmd_corregir_lateralidad(args, sistema) == 0
    assert principal.cmd_corregir_lateralidad(args, sistema) == 1  # ya existe el respaldo
    assert AlmacenMuestras(ruta).filas[0]["x1"] == "-1.000000"
