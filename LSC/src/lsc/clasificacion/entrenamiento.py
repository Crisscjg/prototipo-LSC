"""Entrenamiento y evaluación del clasificador (RF15, CU05).

- Lee el CSV de muestras.
- Separa entrenamiento y prueba **por participante** cuando hay al menos 3
  (así la prueba mide cómo funciona con personas que el modelo no vio). Con
  menos participantes usa una partición aleatoria estratificada y lo advierte.
- Compara SVM o Random Forest (scikit-learn).
- Evalúa en la parte de prueba y luego reentrena con todos los datos para el
  modelo final.
- Guarda el modelo (joblib) y un reporte JSON que lee la pantalla Resultados.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from lsc.datos.muestras import AlmacenMuestras
from lsc.evaluacion.metricas import calcular_metricas
from lsc.procesamiento.normalizacion import VERSION as VERSION_NORMALIZACION

ALGORITMOS = {"svm": "SVM (kernel RBF)", "rf": "Random Forest"}
MIN_MUESTRAS_POR_CLASE = 10


class DatosInsuficientes(ValueError):
    pass


def crear_modelo(algoritmo: str = "svm", semilla: int = 0, pliegues_calibracion: int = 3):
    if algoritmo == "svm":
        # La SVM no da probabilidades por sí sola: se calibran con validación cruzada
        # para obtener la "confianza" que usa el umbral del motor.
        svm = SVC(kernel="rbf", C=10.0, gamma="scale", class_weight="balanced", random_state=semilla)
        return make_pipeline(
            StandardScaler(),
            CalibratedClassifierCV(svm, cv=pliegues_calibracion, ensemble=False),
        )
    if algoritmo == "rf":
        return RandomForestClassifier(n_estimators=300, class_weight="balanced", n_jobs=-1, random_state=semilla)
    raise ValueError(f"Algoritmo desconocido: {algoritmo}. Opciones: {', '.join(ALGORITMOS)}")


def _particion(y: np.ndarray, grupos: np.ndarray, fraccion_prueba: float, semilla: int):
    clases = set(y)
    if len(set(grupos)) >= 3:
        gss = GroupShuffleSplit(n_splits=20, test_size=fraccion_prueba, random_state=semilla)
        for ent, pru in gss.split(y, y, grupos):
            if set(y[ent]) == clases and set(y[pru]) == clases:
                return ent, pru, "por participante"
    ent, pru = train_test_split(
        np.arange(len(y)), test_size=fraccion_prueba, stratify=y, random_state=semilla
    )
    return ent, pru, "aleatoria estratificada (pocos participantes: no mide el desempeño con personas nuevas)"


def entrenar(
    X: np.ndarray,
    y: list[str],
    meta: list[dict[str, str]],
    algoritmo: str = "svm",
    fraccion_prueba: float = 0.25,
    semilla: int = 0,
):
    """Devuelve (modelo_final, reporte)."""
    y = np.asarray(y)
    if len(y) == 0:
        raise DatosInsuficientes("No hay muestras. Capture datos en la pantalla Captura de datos.")
    conteo = Counter(y.tolist())
    pocas = [c for c, n in conteo.items() if n < MIN_MUESTRAS_POR_CLASE]
    if pocas:
        raise DatosInsuficientes(
            f"Se necesitan al menos {MIN_MUESTRAS_POR_CLASE} muestras por seña. Faltan en: {', '.join(sorted(pocas))}"
        )
    if len(conteo) < 2:
        raise DatosInsuficientes("Se necesitan al menos 2 señas distintas para entrenar.")

    clases = sorted(conteo)
    grupos = np.array([m["participante"] for m in meta])
    ent, pru, metodo = _particion(y, grupos, fraccion_prueba, semilla)

    pliegues = max(2, min(3, min(Counter(y[ent].tolist()).values())))
    modelo = crear_modelo(algoritmo, semilla, pliegues)
    modelo.fit(X[ent], y[ent])
    pred = modelo.predict(X[pru])
    metricas = calcular_metricas(y[pru].tolist(), pred.tolist(), clases)

    por_condicion: dict[str, dict[str, dict[str, float]]] = {}
    for campo in ("iluminacion", "fondo", "participante"):
        valores = np.array([meta[i][campo] for i in pru])
        por_condicion[campo] = {}
        for v in sorted(set(valores)):
            sel = valores == v
            por_condicion[campo][v] = {
                "exactitud": float(np.mean(pred[sel] == y[pru][sel])),
                "muestras": int(sel.sum()),
            }

    modelo_final = crear_modelo(algoritmo, semilla, max(2, min(3, min(conteo.values()))))
    modelo_final.fit(X, y)

    reporte = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "algoritmo": algoritmo,
        "algoritmo_nombre": ALGORITMOS[algoritmo],
        "metodo_validacion": metodo,
        "n_muestras": int(len(y)),
        "n_entrenamiento": int(len(ent)),
        "n_prueba": int(len(pru)),
        "participantes": sorted(set(grupos.tolist())),
        "participantes_prueba": sorted(set(grupos[pru].tolist())),
        "clases": clases,
        "muestras_por_clase": {c: int(conteo[c]) for c in clases},
        "condiciones": {
            "iluminacion": sorted({m["iluminacion"] for m in meta}),
            "fondo": sorted({m["fondo"] for m in meta}),
        },
        "metricas": metricas,
        "por_condicion": por_condicion,
        "version_normalizacion": VERSION_NORMALIZACION,
    }
    return modelo_final, reporte


def guardar_modelo(modelo, reporte: dict, ruta_modelo: str | Path, ruta_reporte: str | Path) -> None:
    ruta_modelo, ruta_reporte = Path(ruta_modelo), Path(ruta_reporte)
    ruta_modelo.parent.mkdir(parents=True, exist_ok=True)
    ruta_reporte.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "modelo": modelo,
            "clases": reporte["clases"],
            "algoritmo": reporte["algoritmo"],
            "fecha": reporte["fecha"],
            "version_normalizacion": reporte["version_normalizacion"],
        },
        ruta_modelo,
    )
    ruta_reporte.write_text(json.dumps(reporte, ensure_ascii=False, indent=2), encoding="utf-8")


def entrenar_desde_csv(
    ruta_csv: str | Path, ruta_modelo: str | Path, ruta_reporte: str | Path, algoritmo: str = "svm"
) -> dict:
    almacen = AlmacenMuestras(ruta_csv)
    X, y, meta = almacen.matriz()
    modelo, reporte = entrenar(X, y, meta, algoritmo)
    reporte["archivo_muestras"] = Path(ruta_csv).name
    guardar_modelo(modelo, reporte, ruta_modelo, ruta_reporte)
    return reporte


def cargar_reporte(ruta: str | Path) -> dict | None:
    ruta = Path(ruta)
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))
