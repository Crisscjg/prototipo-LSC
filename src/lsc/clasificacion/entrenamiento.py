"""Entrenamiento y evaluación del clasificador (RF15, CU05).

ITERACIÓN 2 — pendiente.

- Lee el CSV de muestras (pandas).
- Partición entrenamiento/prueba estratificada; opción de separar por
  participante para medir generalización a personas nuevas.
- Pipeline scikit-learn: StandardScaler + SVC(probability=True) o RandomForest.
- Guarda el modelo con joblib y un reporte (exactitud, precisión, recall, F1,
  matriz de confusión) usando ``lsc.evaluacion.metricas``.
"""
