"""Captura y almacenamiento de muestras de entrenamiento (RF13, RF14, CU04).

ITERACIÓN 1 — pendiente.

Columnas del CSV (diseño de datos):
    fecha, participante, sena, iluminacion, fondo, mano_dominante, mano_detectada,
    x0, y0, z0, ..., x20, y20, z20   (landmarks ya normalizados)

Privacidad (RNF04): solo coordenadas, nunca imágenes ni video; el participante
se identifica con un código (P01, P02...) y se registra su consentimiento.

Interfaz prevista:

    class AlmacenMuestras:
        def __init__(self, ruta_csv): ...
        def agregar(self, vector, sena, metadatos: MetadatosCaptura) -> None
        def conteo_por_sena(self) -> dict[str, int]      # avance vs. meta (RF14)
        def exportar(self, ruta) -> Path
"""
