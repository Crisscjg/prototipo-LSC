# Prototipo de reconocimiento de señas básicas de la LSC

Letras estáticas del abecedario reconocidas con visión artificial (OpenCV, MediaPipe,
scikit-learn) y un autómata finito determinista que valida palabras deletreadas.
Universidad de Pamplona — Teoría de la Computación.

El plan completo (alcance, arquitectura, autómata, iteraciones) está en
[`docs/PLAN.md`](docs/PLAN.md).

## Instalación (Windows)

Requiere Python 3.10 a 3.12.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install numpy pytest PySide6
pip install -e .
$env:PYTHONUTF8=1
```

Linux/macOS: `python3`, `source .venv/bin/activate` y no hace falta la última línea.

La cámara y el clasificador (iteraciones 1 y 2) necesitarán además
`pip install -r requirements.txt` y el modelo `models/hand_landmarker.task`
de MediaPipe Hand Landmarker.

## Uso

```powershell
python -m lsc gui                  # aplicación de escritorio
pytest                             # pruebas
```

Comandos de consola:

```powershell
python -m lsc palabras             # diccionario y estados (árbol vs. minimizado)
python -m lsc afd                  # quíntupla y transiciones
python -m lsc afd "CASA#"          # evalúa una cadena con traza  (_ = ∅, # = fin)
python -m lsc validar              # casos generados desde las palabras
python -m lsc simular "C*20 A*20 S*20 A*20 _*50"   # fotogramas simulados (_ = sin mano)
python -m lsc dot > afd.dot        # diagrama para Graphviz
```

## Configuración

Todo está en `config/`. Después de editar, en la aplicación use **Archivo → Recargar
configuración (Ctrl+R)**.

- `palabras.json`: las palabras del diccionario (4–5 letras, solo letras estáticas,
  sin letras repetidas seguidas). El AFD se genera y minimiza automáticamente.
  Si una palabra no cumple las reglas, el programa dice exactamente por qué.
- `vocabulario.json`: el abecedario. Marque `"tipo": "dinamica"` en las letras con
  movimiento: se excluyen solas. Agregue `"descripcion"` e `"imagen"` para la guía.
- `app.json`: umbral de confianza, `fotogramas` para confirmar una letra,
  `fotogramas_fin` con la mano abajo para terminar la palabra, reinicio automático.
  `"modo": "manual"` usa en cambio el AFD escrito a mano en `afd.json` (ejemplo de vocales).

## Privacidad

No se guardan imágenes ni videos: solo coordenadas normalizadas de la mano, con
códigos de participante en lugar de nombres (Ley 1581 de 2012). `data/` y `models/`
están excluidos de Git.
