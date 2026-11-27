"""Punto de entrada: ``python -m lsc <comando>``.

    python -m lsc gui                      Abre la aplicación de escritorio (PySide6)
    python -m lsc palabras                 Diccionario y tamaño del AFD (árbol vs. minimizado)
    python -m lsc afd                      Quíntupla y transiciones del AFD activo
    python -m lsc afd "CASA#"              Evalúa una cadena y muestra la traza
    python -m lsc dot                      Diagrama del AFD en formato DOT
    python -m lsc validar                  Casos de prueba (generados desde las palabras)
    python -m lsc simular "C*20 A*20 S*20 A*20 _*50"
                                           Simula fotogramas a través del estabilizador y el AFD
    python -m lsc descargar-modelo         Descarga el modelo de manos de MediaPipe a models/
    python -m lsc muestras                 Resumen del dataset capturado
    python -m lsc entrenar [--algoritmo rf]
                                           Entrena el clasificador y genera el reporte de resultados
"""
from __future__ import annotations

import argparse
import sys

from lsc.automata.afd import AFDError
from lsc.automata.generador import PalabrasError
from lsc.config import ConfigError
from lsc.evaluacion.validacion_afd import cargar_casos, validar
from lsc.fabrica import Sistema, construir_sistema


def _avisos(sistema: Sistema) -> None:
    for aviso in sistema.avisos:
        print(f"[aviso] {aviso}", file=sys.stderr)


def cmd_palabras(args: argparse.Namespace, sistema: Sistema) -> int:
    if sistema.generacion is None:
        print("El AFD está en modo 'manual' (config/afd.json); no hay diccionario.")
        return 0
    g = sistema.generacion
    print("Palabras:", ", ".join(sistema.palabras))
    print(f"Letras estáticas en Σ: {g.resumen['letras_en_sigma']}  ({', '.join(sistema.vocabulario.estaticas)})")
    print(f"Letras dinámicas excluidas: {', '.join(sistema.vocabulario.dinamicas) or 'ninguna'}")
    print(f"Estados del árbol de prefijos: {g.resumen['estados_trie']}")
    print(f"Estados del AFD minimizado:    {g.resumen['estados_minimo']}")
    print("\nEstados del AFD minimizado (prefijos que representa):")
    for q in g.minimo.estados:
        marca = ("→" if q == g.minimo.estado_inicial else " ") + ("*" if q in g.minimo.estados_aceptacion else " ")
        print(f"  {marca}{q:<4} {g.minimo.etiquetas.get(q, '')}")
    return 0


def cmd_afd(args: argparse.Namespace, sistema: Sistema) -> int:
    afd = sistema.afd
    if not args.cadena:
        print(f"{afd.nombre}\n{afd.descripcion}\n")
        print(afd.quintupla(), "\n")
        if args.tabla:
            print("Tabla de transiciones (→ inicial, * aceptación):")
            print(afd.tabla_texto())
        else:
            print(f"Transiciones (sin las que van a {afd.estado_rechazo}; ∅ conserva el estado):")
            for origen, destino, simbolos in afd.aristas(ocultar_vacio=True):
                print(f"  δ({origen}, {', '.join(simbolos)}) = {destino}")
            print("\nUse --tabla para ver la tabla δ completa.")
        return 0
    ev = afd.evaluar(args.cadena)
    print(f"Cadena: {' '.join(ev.cadena) or 'ε'}")
    for i, paso in enumerate(ev.traza, 1):
        print(f"  {i:>2}. {paso}")
    print(f"Resultado: {'ACEPTADA' if ev.aceptada else 'RECHAZADA'} — {ev.motivo}")
    return 0 if ev.aceptada else 1


def cmd_dot(args: argparse.Namespace, sistema: Sistema) -> int:
    print(sistema.afd.a_dot(ocultar_rechazo=not args.con_rechazo))
    return 0


def cmd_validar(args: argparse.Namespace, sistema: Sistema) -> int:
    casos = cargar_casos(args.casos) if args.casos else sistema.casos_validacion()
    resumen = validar(sistema.afd, casos)
    print(resumen.texto())
    return 0 if not resumen.fallidos else 1


def _expandir_fotogramas(texto: str) -> list[str | None]:
    """'A*20 _*5 E*20' → 20 veces 'A', 5 veces sin mano, 20 veces 'E'."""
    fotogramas: list[str | None] = []
    for token in texto.split():
        etiqueta, _, n = token.partition("*")
        repeticiones = int(n) if n else 1
        fotogramas += [None if etiqueta in {"_", "∅"} else etiqueta.upper()] * repeticiones
    return fotogramas


def cmd_simular(args: argparse.Namespace, sistema: Sistema) -> int:
    motor = sistema.crear_motor()
    est = motor.estabilizador
    fotogramas = _expandir_fotogramas(args.fotogramas)
    print(
        f"Estabilizador: {est.fotogramas} fotogramas por letra"
        + (f", {est.fotogramas_fin} con la mano abajo para '{est.simbolo_fin}'" if est.simbolo_fin else "")
        + f" · {len(fotogramas)} fotogramas simulados\n"
    )
    for i, etiqueta in enumerate(fotogramas, 1):
        r = motor.procesar(etiqueta, confianza=args.confianza, t=i / 30)
        if r.paso:
            print(f"fotograma {i:>4}: '{r.simbolo_emitido}' → {r.paso}  [{r.resultado.value}]  palabra: {r.palabra}")
    print(f"\nEstado final: {motor.afd.estado_actual} — {motor.afd.resultado.value.upper()} — palabra: {motor.palabra or '—'}")
    return 0


def cmd_descargar_modelo(args: argparse.Namespace, sistema: Sistema) -> int:
    from lsc.vision.detector_manos import URL_MODELO, descargar_modelo

    destino = sistema.ruta("deteccion", "modelo")
    if destino.exists() and not args.forzar:
        print(f"El modelo ya existe: {destino}  (use --forzar para descargarlo de nuevo)")
        return 0
    print(f"Descargando {URL_MODELO}\n→ {destino}")
    try:
        descargar_modelo(destino)
    except OSError as e:
        print(f"No se pudo descargar: {e}\nDescárguelo manualmente desde la URL y guárdelo en {destino}", file=sys.stderr)
        return 1
    print(f"Listo ({destino.stat().st_size / 1e6:.1f} MB)")
    return 0


def cmd_muestras(args: argparse.Namespace, sistema: Sistema) -> int:
    from lsc.datos.muestras import AlmacenMuestras

    ruta = sistema.ruta("datos", "muestras")
    almacen = AlmacenMuestras(ruta)
    meta = sistema.vocabulario.meta_muestras_por_sena
    print(f"Archivo: {ruta}\nMuestras: {almacen.total} · Participantes: {', '.join(almacen.participantes()) or '—'}\n")
    conteo = almacen.conteo_por_sena()
    for s in sistema.vocabulario.estaticas + [sistema.vocabulario.simbolo_vacio]:
        n = conteo.get(s, 0)
        barra = "█" * min(20, round(20 * n / meta)) if meta else ""
        print(f"  {s:<2} {n:>5} / {meta:<5} {barra}")
    return 0


def cmd_corregir_lateralidad(args: argparse.Namespace, sistema: Sistema) -> int:
    from lsc.datos.muestras import AlmacenMuestras

    ruta = sistema.ruta("datos", "muestras")
    respaldo = ruta.with_name(ruta.stem + "_antes_de_corregir_lateralidad.csv")
    if respaldo.exists() and not args.forzar:
        print(f"Ya se corrigió antes (existe {respaldo.name}). No se hizo nada.\n"
              "Si de verdad quiere aplicarla otra vez: python -m lsc corregir-lateralidad --forzar")
        return 1
    n = AlmacenMuestras(ruta).corregir_lateralidad(respaldo)
    if n == 0:
        print(f"No hay muestras en {ruta}; no hay nada que corregir.")
        return 0
    print(f"Listo: {n} muestras corregidas en {ruta.name}.\nCopia del archivo original: {respaldo.name}\n"
          "Si ya había entrenado, vuelva a entrenar en la pantalla Resultados.")
    return 0


def cmd_entrenar(args: argparse.Namespace, sistema: Sistema) -> int:
    from lsc.clasificacion.entrenamiento import DatosInsuficientes, entrenar_desde_csv

    algoritmo = args.algoritmo or sistema.config["clasificacion"]["algoritmo"]
    try:
        r = entrenar_desde_csv(
            sistema.ruta("datos", "muestras"),
            sistema.ruta("clasificacion", "modelo"),
            sistema.ruta("clasificacion", "reporte"),
            algoritmo,
        )
    except (DatosInsuficientes, FileNotFoundError) as e:
        print(f"No se pudo entrenar: {e}", file=sys.stderr)
        return 1
    m = r["metricas"]
    print(f"{r['algoritmo_nombre']} · {r['n_muestras']} muestras · {len(r['participantes'])} participantes")
    print(f"Validación: {r['metodo_validacion']} ({r['n_prueba']} muestras de prueba)")
    print(f"Exactitud {m['exactitud']:.1%} · Precisión {m['precision_macro']:.1%} · "
          f"Recall {m['recall_macro']:.1%} · F1 {m['f1_macro']:.1%}")
    print(f"Modelo:  {sistema.ruta('clasificacion', 'modelo')}\nReporte: {sistema.ruta('clasificacion', 'reporte')}")
    return 0


def cmd_gui(args: argparse.Namespace, sistema: Sistema | None) -> int:
    try:
        from lsc.gui.app import ejecutar
    except ImportError as e:
        print(f"No se pudo cargar la interfaz ({e}). Instale las dependencias: pip install -r requirements.txt", file=sys.stderr)
        return 2
    return ejecutar()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lsc", description="Prototipo de reconocimiento de señas LSC con AFD")
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("gui", help="Abrir la aplicación de escritorio")
    p.set_defaults(func=cmd_gui, sin_sistema=True)

    p = sub.add_parser("palabras", help="Ver el diccionario y el tamaño del AFD")
    p.set_defaults(func=cmd_palabras)

    p = sub.add_parser("afd", help="Mostrar el AFD o evaluar una cadena")
    p.add_argument("cadena", nargs="?", default=None, help='Ej.: "CASA#" o "C A S A #" (∅ también se escribe _ )')
    p.add_argument("--tabla", action="store_true", help="Mostrar la tabla δ completa")
    p.set_defaults(func=cmd_afd)

    p = sub.add_parser("dot", help="Diagrama del AFD en formato Graphviz DOT")
    p.add_argument("--con-rechazo", action="store_true", help="Incluir el estado de rechazo")
    p.set_defaults(func=cmd_dot)

    p = sub.add_parser("validar", help="Validar el AFD con casos de prueba")
    p.add_argument("--casos", default=None, help="Archivo JSON de casos (por defecto se generan desde las palabras)")
    p.set_defaults(func=cmd_validar)

    p = sub.add_parser("simular", help="Simular fotogramas sin cámara")
    p.add_argument("fotogramas", help='Ej.: "C*20 A*20 S*20 A*20 _*50"  (_ = sin mano)')
    p.add_argument("--confianza", type=float, default=0.9)
    p.set_defaults(func=cmd_simular)

    p = sub.add_parser("descargar-modelo", help="Descargar el modelo de manos de MediaPipe")
    p.add_argument("--forzar", action="store_true")
    p.set_defaults(func=cmd_descargar_modelo)

    p = sub.add_parser("muestras", help="Resumen del dataset capturado")
    p.set_defaults(func=cmd_muestras)

    p = sub.add_parser("corregir-lateralidad",
                       help="Convertir muestras capturadas con la v0.2.1 (mano derecha detectada como izquierda)")
    p.add_argument("--forzar", action="store_true")
    p.set_defaults(func=cmd_corregir_lateralidad)

    p = sub.add_parser("entrenar", help="Entrenar el clasificador con las muestras capturadas")
    p.add_argument("--algoritmo", choices=["svm", "rf"], default=None)
    p.set_defaults(func=cmd_entrenar)

    args = parser.parse_args(argv)
    if getattr(args, "sin_sistema", False):
        return args.func(args, None)
    try:
        sistema = construir_sistema()
    except PalabrasError as e:
        print("Error en config/palabras.json:", *[f"  - {x}" for x in e.errores], sep="\n", file=sys.stderr)
        return 2
    except (ConfigError, AFDError) as e:
        print(f"Error de configuración: {e}", file=sys.stderr)
        return 2
    _avisos(sistema)
    return args.func(args, sistema)


if __name__ == "__main__":
    raise SystemExit(main())
