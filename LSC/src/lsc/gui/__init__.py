"""Interfaz gráfica de escritorio (PySide6) según el diseño en Figma.

    app.py                    ventana principal: barra lateral, encabezado, navegación, cámara compartida
    tema.py                   colores y hoja de estilos del diseño
    componentes.py            tarjetas, chips, botones, nodos de estado, fichas, barras
    panel_video.py            video con el esqueleto de la mano y letreros
    hilo_camara.py            hilo que lee la cámara y procesa cada fotograma
    diagrama.py               diagrama de estados del AFD
    vista_reconocimiento.py   01 · Reconocimiento en vivo   (CU01)
    vista_afd.py              02 · Autómata (AFD)           (CU03)
    vista_captura.py          03 · Captura de datos         (CU04)
    vista_resultados.py       04 · Resultados               (CU05, CU06)
    vista_guia.py             05 · Guía de señas            (CU02)

Regla: la GUI solo muestra y recoge datos; la lógica vive fuera de ``gui/``.
"""
