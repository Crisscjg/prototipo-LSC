"""Bucle en tiempo real: Cámara → MediaPipe → Normalización → Clasificador → Motor (RF01–RF09).

ITERACIÓN 3 — pendiente.

Se ejecutará en un hilo aparte de la interfaz para no congelarla. En cada
fotograma produce un ``ResultadoFotograma`` (ver ``lsc.motor``) más el
fotograma con los landmarks dibujados, y mide la latencia.
"""
