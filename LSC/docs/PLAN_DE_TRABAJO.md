# Plan de trabajo — de aquí al cierre

**Alcance fijado:** reconocimiento de las **letras estáticas** del abecedario de la LSC y
validación con AFD de **palabras deletreadas de 4 a 5 letras** (diccionario de 5 a 8 palabras).
Las letras con movimiento y las señas léxicas quedan como trabajo futuro.

Este plan sigue el cronograma del documento del proyecto (sprints de una semana,
semanas 6 a 10). El documento de arquitectura está en [`PLAN.md`](PLAN.md).

---

## 1. Dónde estamos

> **Actualización v0.2 (interfaz según el Figma):** se decidió mantener la **aplicación de escritorio**
> y se implementaron las 5 pantallas del diseño. Con eso quedó **programado** casi todo lo de S2–S4;
> lo que falta es lo que necesita al equipo en persona: probar con la cámara real, recolectar datos,
> calibrar y hacer las pruebas formales. Las tareas programadas están marcadas con 🟢 abajo.

| Del cronograma | Estado | Qué hay en el repositorio |
|---|---|---|
| Fase 2 · Alcance y datos (S1) | Parcial | Abecedario (27 letras, G J Ñ Z con movimiento) y palabras de ejemplo en `config/`; **falta** confirmar letras dinámicas, palabras finales, protocolo de captura y consentimiento |
| Fase 3 · Diseño (S1–S2) | ✅ | Quíntupla, tabla δ y diagrama **generados automáticamente** y minimizados; validación por lotes; diseño de pantallas en Figma |
| Fase 4 · Implementación (S2–S4) | 🟢 Programado, sin probar con cámara real | Cámara, MediaPipe, captura de muestras, entrenamiento, clasificador, pipeline en hilo, reconocimiento en vivo, resultados |
| Interfaz | ✅ | Las 5 pantallas del Figma: Reconocimiento, Autómata, Captura, Resultados, Guía |
| Pruebas automáticas | ✅ | 142 pruebas (cámara y MediaPipe simulados) |

**Consecuencia para el plan:** como el AFD ya está listo, el tiempo ganado se va a lo que
de verdad decide el resultado: **recolectar buenos datos y probar con personas**.

**Ruta crítica:** herramienta de captura (S2) → recolección de datos (S2–S3) →
clasificador (S3) → reconocimiento en vivo (S4) → pruebas formales (S5). Si la
captura se retrasa, se retrasa todo lo demás; por eso es lo primero.

---

## 2. Roles

Tres frentes de trabajo; cada uno tiene un responsable, pero todos revisan PRs de los demás.
Asignen los nombres en la primera planeación:

| Frente | Responsable | Cubre |
|---|---|---|
| **A · Visión y tiempo real** | _por asignar_ | cámara, MediaPipe, pipeline en hilo, rendimiento |
| **B · Datos y clasificador** | _por asignar_ | almacenamiento de muestras, entrenamiento, métricas, análisis de resultados |
| **C · Interfaz e integración** | _por asignar_ | pestañas Capturar, Entrenar y Reconocer; modo de pruebas |

**Scrum Master** (rota cada semana, según el documento): S2 → A · S3 → B · S4 → C · S5 → A · S6 → B.
**Product Owner:** la docente. Revisión con ella al cierre de cada sprint.

---

## 3. Sprints

En cada tarea: **[A/B/C]** = frente responsable · 🧑‍🤝‍🧑 = requiere trabajo presencial del equipo
(cámara, participantes); el resto se puede programar y probar sin cámara.
🟢 = ya programado en v0.2; queda verificarlo con la cámara real y cerrar el "Hecho cuando…".

**Notas de v0.2:** la tarea 3.5 (entrenar) quedó dentro de la pantalla **Resultados** (tarjeta
"Modelo"), como en el diseño, en lugar de una pestaña aparte. La 3.6 (letra sobre el video) quedó en
**Reconocimiento en vivo**. Mientras no haya modelo, esa pantalla se puede usar con el teclado
(A–Z simula una seña, Espacio = fin, Esc = reiniciar).

### Sprint 2 (semana 6) — P1, parte 1: captura y landmarks

**Objetivo:** ver la mano con sus 21 puntos en la aplicación y guardar muestras en CSV.

| # | Tarea | Frente | Hecho cuando… |
|---|---|---|---|
| 2.1 🟢 | `vision/camara.py`: abrir cámara con OpenCV, espejo, resolución, error claro si no hay cámara | A | Prueba con fuente simulada pasa; abre la cámara real 🧑‍🤝‍🧑 |
| 2.2 🟢 | `vision/detector_manos.py`: MediaPipe `HandLandmarker` en modo video; comando `python -m lsc descargar-modelo` | A | Devuelve 21 puntos y lateralidad en vivo 🧑‍🤝‍🧑 |
| 2.3 🟢 | Hilo de cámara (QThread) que envía fotograma + landmarks a la interfaz; contador de FPS | A | La ventana no se congela; ≥ 20 FPS en el PC del equipo 🧑‍🤝‍🧑 |
| 2.4 🟢 | `datos/muestras.py`: guardar vector normalizado + metadatos en CSV, conteo por letra, exportar | B | Pruebas con pytest pasan; nunca guarda imágenes |
| 2.5 🟢 | Pestaña **Capturar muestras**: código de participante, casilla de consentimiento, letra objetivo, iluminación, fondo, mano dominante; botón "grabar ráfaga" (1 muestra cada 3 fotogramas, ~40 muestras); avance por letra frente a la meta | C | Se capturan las 24 letras de una persona en < 15 min 🧑‍🤝‍🧑 |
| 2.6 | `docs/PROTOCOLO_CAPTURA.md` + formato de consentimiento (Ley 1581) | Todos | Aprobado por la docente |
| 2.7 | Confirmar letras dinámicas en `vocabulario.json` y descripciones de la guía | Todos | `python -m lsc palabras` sin errores |

**Entregable:** demo de captura en vivo + CSV con las letras de al menos 1 participante.

### Sprint 3 (semana 7) — P1, parte 2: dataset y clasificador

**Objetivo:** un modelo entrenado con métricas honestas (probado con personas que no entrenaron).

| # | Tarea | Frente | Hecho cuando… |
|---|---|---|---|
| 3.1 | **Recolección**: 6 participantes × 2 iluminaciones × ~40 muestras por letra. Reservar 1–2 participantes solo para prueba | Todos 🧑‍🤝‍🧑 | ≥ 200 muestras por letra para entrenar |
| 3.2 🟢 | `clasificacion/entrenamiento.py`: escalado + SVM y Random Forest; validación **separando por participante**; guardar modelo con joblib (clases, fecha, versión de normalización) | B | Comando `python -m lsc entrenar` genera el modelo y un reporte |
| 3.3 🟢 | `evaluacion/metricas.py`: exactitud, precisión, recall, F1 por letra; matriz de confusión (Matplotlib) | B | Reporte en `data/` con tabla e imagen |
| 3.4 🟢 | `clasificacion/clasificador.py`: cargar el modelo y predecir letra + confianza; medir tiempo por predicción | B | < 5 ms por predicción |
| 3.5 🟢 | Pestaña **Entrenar**: elegir CSV, elegir modelo, entrenar en segundo plano, ver métricas y matriz de confusión | C | Entrenamiento desde la interfaz sin congelarla |
| 3.6 🟢 | Letra predicha sobre el video en la pestaña Capturar (prueba rápida, todavía sin AFD) | A | Se ve la letra y su confianza en vivo 🧑‍🤝‍🧑 |
| 3.7 | Cuaderno Jupyter/Colab con el análisis (comparación de modelos, letras confundidas) | B | En `notebooks/` |

**Entregable P1:** métricas por letra con participantes no vistos + demo de letra en vivo.
**Decisión al cierre:** con la matriz de confusión, **elegir las palabras finales** evitando
las letras que más se confunden.

### Sprint 4 (semana 8) — P2: reconocimiento de palabras en tiempo real

**Objetivo:** deletrear una palabra frente a la cámara y ver cómo el AFD la acepta o rechaza.

| # | Tarea | Frente | Hecho cuando… |
|---|---|---|---|
| 4.1 🟢 | `pipeline.py`: cámara → MediaPipe → normalización → clasificador → motor, en un hilo; tiempo medido por etapa | A | ≥ 20 FPS y < 50 ms por fotograma 🧑‍🤝‍🧑 |
| 4.2 🟢 | Mejora del fin de palabra: solo la **ausencia real de mano** cuenta hacia `#` (la duda del clasificador no); tecla espacio = `#`; botón Reiniciar | B | Pruebas con pytest pasan |
| 4.3 🟢 | Pestaña **Reconocer**: video con puntos, letra y confianza, barra de estabilidad, barra de fin, palabra que se forma, diagrama del AFD con el estado actual, resultado, historial exportable | C | Las 6 palabras se aceptan en vivo; una inválida se rechaza 🧑‍🤝‍🧑 |
| 4.4 | Calibrar `umbral_confianza`, `fotogramas` y `fotogramas_fin` con el equipo | Todos 🧑‍🤝‍🧑 | Valores elegidos y justificados en el documento |
| 4.5 | Fijar las palabras definitivas en `palabras.json` | Todos | Validación del AFD 100 % |

**Entregable P2:** prototipo de extremo a extremo (demo a la docente).

### Sprint 5 (semana 9) — P3: pruebas formales y refinamiento

**Objetivo:** cifras para el informe, por letra y por palabra.

| # | Tarea | Frente | Hecho cuando… |
|---|---|---|---|
| 5.1 | **Modo de pruebas** en la pestaña Reconocer: elegir la palabra que se va a deletrear; se registra automáticamente esperado vs. obtenido, tiempo y condiciones | C | Genera un CSV de resultados por sesión |
| 5.2 | Protocolo de pruebas: cada participante deletrea cada palabra 3 veces + 3 secuencias inválidas, en 2 iluminaciones (incluir participantes no vistos) | Todos 🧑‍🤝‍🧑 | Sesiones completas |
| 5.3 | Análisis: métricas por letra, tasa de palabras aceptadas, falsos rechazos y falsos aceptados, tiempo por palabra; comparar con la estimación pⁿ | B | Tablas y gráficas para el informe |
| 5.4 | Medición de rendimiento (FPS y latencia) en el PC de las pruebas | A | Tabla de rendimiento |
| 5.5 | Corrección de errores encontrados y versión P3 (etiqueta `v0.3`) | Todos | Sin errores abiertos críticos |
| 5.6 | *(Opcional, solo si sobra tiempo)* clasificación guiada por el AFD: elegir la letra más probable solo entre las que tienen transición válida; evaluarla por separado | B | Comparación con y sin la ayuda |

**Entregable P3:** informe de resultados.

### Sprint 6 (semana 10) — cierre

| # | Tarea | Frente | Hecho cuando… |
|---|---|---|---|
| 6.1 | Ejecutable para Windows con PyInstaller (o instrucciones de instalación probadas en un PC limpio) | A | Abre en un computador sin Python 🧑‍🤝‍🧑 |
| 6.2 | Manual de usuario corto (cómo deletrear, cómo cambiar palabras) y README final | C | En `docs/` |
| 6.3 | Documento final: implementación, resultados, limitaciones, trabajo futuro (letras dinámicas, señas léxicas) | Todos | Entregado |
| 6.4 | Guion de la demo y ensayo | Todos 🧑‍🤝‍🧑 | Demo de < 10 min ensayada |
| 6.5 | Etiqueta `v1.0` en GitHub | Todos | Publicada |

**Guion de demo sugerido:** Guía de señas → Autómata (quíntupla, árbol vs. minimizado,
traza de una cadena) → Validar AFD → Reconocer en vivo: 2 palabras aceptadas y 1 rechazada →
resultados de las pruebas.

---

## 4. Cómo trabajamos en GitHub

- **Milestones** = sprints (S2 … S6). **Issues** = las tareas de este plan (el número 2.1, 2.2… va en el título).
- **Tablero** en GitHub Projects: Por hacer → En curso → En revisión → Hecho.
- **Etiquetas:** `vision`, `datos`, `clasificador`, `interfaz`, `afd`, `pruebas`, `documento`.
- **Ramas:** una por issue, p. ej. `2.1-camara`. Nadie sube directo a `main`.
- **Pull Request** hacia `main` con `Closes #N` en la descripción; lo revisa otro integrante.
- **Etiquetas de versión:** `v0.1` (P1, fin de S3), `v0.2` (P2, fin de S4), `v0.3` (P3, fin de S5), `v1.0` (cierre).

**Definición de "hecho"** para cualquier tarea:
1. El código está en `main` por medio de un PR revisado.
2. `pytest` pasa.
3. No se guardan imágenes ni datos personales.
4. Si cambió el comportamiento, se actualizó la documentación (`README.md` o `docs/`).

**Ceremonias:** planeación el primer día del sprint (≤ 30 min, elegir issues), una revisión
corta a mitad de semana, y revisión con la docente al cierre.

---

## 5. Riesgos

| Riesgo | Señal temprana | Qué hacer |
|---|---|---|
| Pocos participantes | Al final de S2 no hay voluntarios confirmados | Buscar compañeros de curso desde ya; con 4 personas también se puede, reportándolo |
| Letras que se confunden (M/N, R/T, K/V/W…) | Matriz de confusión de S3 | No usarlas en las palabras; reportarlas como limitación |
| La exactitud baja mucho con personas nuevas | Diferencia grande entre validación normal y por participante | Más participantes y variaciones de distancia y ángulo en la captura |
| Luz y fondo | Más fallos de detección en una condición | Registrar la condición; recomendarla en el manual |
| FPS bajos en algún portátil | < 20 FPS en S2 | Bajar la resolución a 480p o procesar uno de cada dos fotogramas |
| Incompatibilidad de MediaPipe con la versión de Python | Falla `pip install` en S2 | Usar Python 3.10–3.12 en todos los equipos; fijar la versión en `requirements.txt` |
| Cierres de palabra falsos (`#`) por pérdida de la mano | En S4, palabras cortadas antes de tiempo | Tarea 4.2 y calibrar `fotogramas_fin` |

---

## 6. Lo que se puede programar a distancia y lo que necesita al equipo

**Se programa y prueba sin cámara** (yo puedo adelantarlo o revisarlo): almacenamiento de
muestras, entrenamiento, métricas, carga del modelo, mejora del `#`, modo de pruebas, análisis,
y la estructura de todas las pestañas.

**Necesita al equipo en persona:** abrir la cámara real, medir FPS, capturar datos,
calibrar los parámetros, las pruebas con participantes y la demo. Para avanzar rápido:
cuando algo falle con la cámara, copien el mensaje de error completo o hagan una captura
de pantalla.
