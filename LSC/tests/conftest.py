import numpy as np
import pytest

from lsc.config import cargar_config_app
from lsc.datos.muestras import AlmacenMuestras, MetadatosCaptura


def dataset_sintetico(ruta, clases=("A", "B", "C", "∅"), participantes=("P01", "P02", "P03", "P04"),
                      por_clase=12, semilla=0):
    """Muestras artificiales separables: un centro por clase + ruido por participante."""
    rng = np.random.default_rng(semilla)
    centros = {c: rng.normal(0, 1, 63) for c in clases}
    almacen = AlmacenMuestras(ruta)
    for i, p in enumerate(participantes):
        sesgo = rng.normal(0, 0.05, 63)
        for c in clases:
            meta = MetadatosCaptura(p, "natural" if i % 2 == 0 else "artificial", "uniforme", "derecha", True)
            vectores = [centros[c] + sesgo + rng.normal(0, 0.1, 63) for _ in range(por_clase)]
            almacen.agregar(vectores, c, meta, "derecha")
    return almacen


@pytest.fixture
def config_temporal(tmp_path):
    """Configuración del proyecto con datos y modelos en una carpeta temporal."""
    c = cargar_config_app()
    c["datos"]["muestras"] = str(tmp_path / "muestras.csv")
    c["datos"]["historial"] = str(tmp_path / "historial")
    c["clasificacion"]["modelo"] = str(tmp_path / "clasificador.joblib")
    c["clasificacion"]["reporte"] = str(tmp_path / "reporte.json")
    c["deteccion"]["modelo"] = str(tmp_path / "no_existe.task")
    return c
