# Plan del programa — Prototipo de reconocimiento de señas LSC con AFD

Aplicación de escritorio (Python 3 + PySide6) que reconoce las **letras estáticas
del abecedario de la LSC** con visión artificial (OpenCV + MediaPipe + scikit-learn)
y valida, con un autómata finito determinista, que la secuencia de letras deletreadas
forme una **palabra del diccionario** (4 a 5 letras, 5 a 8 palabras).

Metodología: prototipado evolutivo en iteraciones pequeñas (sprints de una semana),
alineadas con los prototipos P1, P2 y P3 del documento del proyecto.

---

## 1. Alcance

| Dentro | Fuera |
|---|---|
| Letras **estáticas** del abecedario (las dinámicas se marcan en `vocabulario.json` y se excluyen) | Letras con movimiento (trabajo futuro) |
| Diccionario de 5–8 palabras de 4–5 letras deletreadas (dactilología) | Señas léxicas de la LSC (palabras con seña propia) |
| AFD **generado y minimizado** automáticamente desde el diccionario | Deletreo a velocidad natural, dos manos, corrección de letras |
| Métricas por letra y por palabra | Traducción de frases |

Aclaración para el documento: deletrear una palabra no es decirla en LSC; el
prototipo valida palabras deletreadas, no vocabulario léxico de la LSC.

**Reglas de las palabras** (las valida el programa al cargar `palabras.json`):
solo letras estáticas · 4 a 5 letras (LL y RR cuentan como una) · sin la misma
letra dos veces seguidas · sin repetidas. Las tildes se ignoran.

## 2. Flujo por fotograma

```
Cámara RGB ─► OpenCV ─► MediaPipe HandLandmarker ─► NumPy (normalizar) ─► Clasificador
 (RF01)        fotograma      21 landmarks (RF03)        vector 63 (RF04)     letra + confianza (RF05)
                                                                                    │
         ┌──────────────────────────────────────────────────────────────────────────┘
         ▼
 Umbral de confianza ─► Estabilizador ─────────────► AFD ─► Historial ─► Interfaz
 sin mano / baja ⇒ ∅     letra sostenida 15 fot. ⇒ letra   δ(q,a)  (RF10)    (RF09)
                         mano abajo 45 fot.     ⇒ #     (RF08)
                         (RF06)
```

Reglas:

- Solo los símbolos **estables** llegan al AFD; sostener una letra la emite una vez.
- Sin mano, confianza baja o letra fuera de Σ ⇒ **∅**, y δ(q, ∅) = q.
- Bajar la mano ~1,5 s después de deletrear emite **#** (fin de palabra).
- Cualquier letra fuera del diccionario lleva a **qR** (sumidero).
- Resultado: **en progreso**, **aceptada** (muestra la palabra) o **rechazada**.
- Tras aceptar o rechazar, vuelve a q0 tras `reinicio_automatico_seg`.

## 3. El autómata

Lenguaje: **L = { w# : w ∈ Diccionario }**, con ∅ permitido en cualquier punto.

1. **Árbol de prefijos (trie)**: un estado por prefijo ("", "C", "CA", "CAS", …).
   Es determinista por construcción.
2. **δ total**: Σ = todas las letras estáticas + ∅ + #. Las transiciones que no
   forman parte de ninguna palabra van a qR.
3. **Minimización (Moore)**: partición inicial {F, Q−F}; se separan los estados
   cuyas transiciones caen en clases distintas, hasta que no cambia. Se fusionan los
   estados con los mismos sufijos pendientes (p. ej. GAT y PAT → solo falta "O#").

Con las 6 palabras de ejemplo: **30 estados en el árbol → 14 minimizado.**
Con 8 palabras de 4–5 letras mezcladas: 41 → 23.

El AFD es un *reconocedor*: decide si la cadena pertenece a L. La palabra
reconocida es la propia cadena aceptada (la arma el motor).

**Validación (RF16)**: los casos se generan desde el diccionario (palabra, sin fin,
incompleta, letra cambiada, invertida, letra extra, ∅ intercalados, dos palabras
pegadas…) y el resultado esperado se calcula **contra la lista de palabras, no
contra el AFD**, así la prueba es independiente.

## 4. Arquitectura y estructura de carpetas

La interfaz no contiene lógica; todo lo que no es cámara ni ventana se prueba con pytest (RNF03).

```
prototipo-lsc/
├── config/                    Configuración externa en JSON (RNF02)
│   ├── app.json               cámara, umbrales, fotogramas, modo del AFD, rutas
│   ├── vocabulario.json       abecedario: estática/dinámica, descripción, imagen
│   ├── palabras.json          diccionario (el AFD se genera de aquí)
│   ├── afd.json               AFD escrito a mano (modo "manual": ejemplo de vocales)
│   └── casos_afd.json         casos del modo manual
├── data/  models/             (no se versionan; RNF04)
├── src/lsc/
│   ├── __main__.py            CLI: python -m lsc <comando>
│   ├── config.py              carga/validación de JSON, vocabulario
│   ├── fabrica.py             arma AFD, estabilizador y motor desde la config
│   ├── automata/
│   │   ├── afd.py             RF08, RF11, RF12  AFD, traza, tabla, DOT, tokenizador
│   │   └── generador.py       diccionario → trie → AFD mínimo
│   ├── estabilizador.py       RF06  letra estable + fin de palabra
│   ├── motor.py               RF06–RF10  umbral + estabilizador + AFD + historial + palabra
│   ├── procesamiento/normalizacion.py   RF04
│   ├── vision/                RF01, RF03  (sprint 2)
│   ├── clasificacion/         RF05, RF15  (sprint 3)
│   ├── datos/                 RF10, RF13, RF14
│   ├── evaluacion/            RF15, RF16, RNF01
│   ├── pipeline.py            bucle en tiempo real (sprint 4)
│   └── gui/                   PySide6, una pestaña por caso de uso
└── tests/                     pytest (RNF06)
```

| Caso de uso | Pantalla (Figma) | Módulo | Estado |
|---|---|---|---|
| CU01 Reconocer señas en vivo | 01 · Reconocimiento en vivo | `gui/vista_reconocimiento.py` | 🟢 programado |
| CU03 Probar cadena en el AFD | 02 · Autómata (AFD) | `gui/vista_afd.py` | ✅ |
| CU04 Capturar muestras | 03 · Captura de datos | `gui/vista_captura.py` | 🟢 programado |
| CU05 Entrenar y evaluar | 04 · Resultados (tarjeta Modelo) | `gui/vista_resultados.py` | 🟢 programado |
| CU06 Validar el AFD | 04 · Resultados (Validación del AFD) | `gui/vista_resultados.py` | ✅ |
| CU02 Consultar guía de señas | 05 · Guía de señas | `gui/vista_guia.py` | ✅ |

## 5. Diseño de datos

**Muestras (CSV)**: `fecha, participante, sena, iluminacion, fondo, mano_dominante, mano_detectada, x0, y0, z0, …, x20, y20, z20` — sin imágenes.

**Historial (CSV)**: `hora, simbolo, origen, destino, resultado, confianza`.

**Normalización (63 valores)**: corregir aspecto → muñeca al origen → espejar mano
izquierda → dividir por tamaño de palma → aplanar.

## 6. Plan de trabajo

Las tareas, responsables y criterios de cada sprint están en
[`PLAN_DE_TRABAJO.md`](PLAN_DE_TRABAJO.md). Resumen:

| Sprint | Semana | Prototipo | Contenido |
|---|---|---|---|
| — | — | — | ✅ Núcleo, AFD por palabras (generado y minimizado), interfaz: Guía, Autómata, Validar |
| S2 | 6 | P1 | Cámara + MediaPipe, pestaña Capturar muestras, protocolo y consentimiento |
| S3 | 7 | P1 | Recolección de datos, clasificador, métricas, pestaña Entrenar |
| S4 | 8 | P2 | Pipeline en tiempo real, pestaña Reconocer, calibración, palabras definitivas |
| S5 | 9 | P3 | Modo de pruebas, pruebas con participantes, análisis, correcciones |
| S6 | 10 | — | Ejecutable, manual, documento final, demo |

## 7. Decisiones tomadas

- **Aplicación de escritorio, no sistema web** (revisado con el diseño en Figma). Todas las
  pantallas del diseño giran alrededor de una cámara local y un solo equipo (no hay usuarios,
  inicio de sesión ni datos compartidos). En escritorio, la cámara, MediaPipe y el clasificador
  corren en el mismo proceso Python, sin red: menor latencia, las imágenes nunca salen del
  equipo (Ley 1581) y se reutiliza todo el núcleo y sus pruebas. El diseño se replica en PySide6.

- **PySide6** para la interfaz, siguiendo el Figma (`gui/tema.py` tiene los colores); el diagrama se dibuja con QGraphicsView (no requiere Graphviz).
- **MediaPipe Tasks (`HandLandmarker`)**: la API `mp.solutions.hands` ya no viene en las versiones actuales.
- **Fin de palabra con `#`** = mano abajo ~1,5 s; permite palabras que son prefijo de otras y da al usuario una acción clara de "terminé".
- **Letras dinámicas**: marcadas en `vocabulario.json`; se excluyen de Σ y del clasificador.

## 8. Pendiente del equipo

1. Confirmar qué letras son dinámicas. Se usa G, J, Ñ, Z (nota y filtro del Figma), pero las fichas del Figma también marcan H y S como «Con movimiento»: hay que decidir.
2. Definir las palabras reales en `palabras.json` (evitar letras que se confundan entre sí: M/N, R/T, K/V/W).
3. Escribir la descripción de cada letra (y opcionalmente una imagen) en `vocabulario.json`.
4. Presentar el alcance a la docente (Product Owner).
5. Asignar los frentes A, B y C del plan de trabajo.
