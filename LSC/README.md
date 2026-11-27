# Señas LSC — prototipo de reconocimiento con visión artificial y AFD

Aplicación de escritorio (Python + PySide6) que reconoce las letras estáticas del abecedario
de la Lengua de Señas Colombiana con la cámara (OpenCV + MediaPipe + scikit-learn) y valida
con un autómata finito determinista que las letras deletreadas formen una palabra del vocabulario.
Universidad de Pamplona — Teoría de la Computación.

- Arquitectura, alcance y diseño del autómata: [`docs/PLAN.md`](docs/PLAN.md)
- Tareas por sprint, roles y forma de trabajo en GitHub: [`docs/PLAN_DE_TRABAJO.md`](docs/PLAN_DE_TRABAJO.md)

## Instalación (Windows)

Requiere Python 3.10 a 3.12 y una cámara web.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
$env:PYTHONUTF8=1
python -m lsc descargar-modelo
```

El último comando descarga el modelo de manos de MediaPipe (`models/hand_landmarker.task`, ~7,5 MB).
Si falla, descárguelo desde la URL que muestra el mensaje y guárdelo en esa ruta.

Linux/macOS: `python3`, `source .venv/bin/activate` y no hace falta `PYTHONUTF8`.

## Uso

```powershell
python -m lsc gui
```

Flujo de trabajo en la aplicación:

1. **Guía de señas**: cómo se hace cada letra y cuáles usan las palabras del vocabulario.
2. **Captura de datos**: elija participante, letra y condiciones, marque el consentimiento y
   grabe muestras (botón o barra espaciadora). Solo se guardan coordenadas, nunca imágenes.
3. **Resultados → Entrenar modelo**: entrena el clasificador con las muestras y muestra
   exactitud, precisión, recall, F1, matriz de confusión y la validación del AFD.
4. **Reconocimiento en vivo**: deletree una palabra frente a la cámara, letra por letra
   (sostenga cada una ~0,5 s) y baje la mano ~1,5 s para terminar.
   Sin modelo entrenado se puede probar con el teclado: **A–Z** simula una seña,
   **Espacio** termina la palabra y **Esc** reinicia el autómata.
5. **Autómata (AFD)**: quíntupla, tabla δ, diagrama (minimizado o árbol de prefijos) y prueba
   de cadenas, completa o paso a paso.

Comandos de consola:

```powershell
python -m lsc palabras             # vocabulario y estados del AFD (árbol vs. minimizado)
python -m lsc afd "CASA#"          # evalúa una cadena con traza  (_ = ∅, # = fin)
python -m lsc validar              # casos generados desde las palabras
python -m lsc muestras             # avance de la captura de datos por letra
python -m lsc entrenar --algoritmo svm   # o rf; genera el modelo y el reporte
python -m lsc simular "C*20 A*20 S*20 A*20 _*50"   # fotogramas simulados
pytest                             # 142 pruebas (no necesitan cámara)
```

## Configuración

Todo está en `config/`. Después de editar, en la aplicación use **Archivo → Recargar
configuración (Ctrl+R)**.

- `palabras.json`: las palabras (4–5 letras, solo letras estáticas, sin letras repetidas
  seguidas). El AFD se genera y minimiza automáticamente; si una palabra no cumple las reglas,
  el programa dice por qué.
- `vocabulario.json`: las 27 letras. `"tipo": "dinamica"` las excluye; `"pasos"` e `"imagen"`
  llenan la guía de señas.
- `app.json`: cámara, umbral de confianza, `fotogramas` para confirmar una letra,
  `fotogramas_fin` sin mano para terminar la palabra, muestras por ráfaga, algoritmo.

## Privacidad

No se guardan imágenes ni videos: solo coordenadas normalizadas de la mano, con códigos de
participante en lugar de nombres, y solo si se marcó el consentimiento (Ley 1581 de 2012).
`data/` y `models/` están excluidos de Git.
