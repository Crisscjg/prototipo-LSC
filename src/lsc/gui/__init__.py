"""Interfaz gráfica de escritorio en español con PySide6 (RNF05).

Una pestaña por caso de uso:

    app.py                   ventana principal, menú, recarga de configuración (Ctrl+R)
    vista_guia.py            CU02  abecedario, palabras y cómo deletrearlas (RF17)        ✅
    vista_afd.py             CU03  quíntupla, tabla δ, diagrama, cadena con traza (RF11, RF12) ✅
    vista_validacion.py      CU06  validación por lotes del AFD + exportar CSV (RF16)     ✅
    diagrama.py                    diagrama de estados dibujado con QGraphicsView         ✅
    vista_pendiente.py             marcador para las vistas que faltan:
        CU01 Reconocer (iteración 3) · CU04 Capturar (iteración 1) · CU05 Entrenar (iteración 2)

Regla: la GUI solo muestra y recoge datos; toda la lógica vive fuera de ``gui/``.
"""
