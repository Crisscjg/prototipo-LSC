import pytest

from lsc.automata.afd import AFD, Resultado
from lsc.config import ruta_proyecto
from lsc.estabilizador import Estabilizador
from lsc.motor import MotorReconocimiento

N = 5  # fotogramas de estabilización en las pruebas


@pytest.fixture
def motor() -> MotorReconocimiento:
    afd = AFD.desde_json(ruta_proyecto("config/afd.json"))
    return MotorReconocimiento(afd, Estabilizador(N), umbral_confianza=0.7, reinicio_automatico_seg=3.0)


class Reloj:
    def __init__(self):
        self.t = 0.0

    def __call__(self, dt=1 / 30):
        self.t += dt
        return self.t


def sostener(motor, etiqueta, n=N, confianza=0.9, reloj=None):
    reloj = reloj or Reloj()
    return [motor.procesar(etiqueta, confianza, t=reloj()) for _ in range(n)]


def test_secuencia_completa_aceptada(motor):
    for s in "AEIOU":
        sostener(motor, s)
    assert motor.afd.resultado is Resultado.ACEPTADA
    assert [e.simbolo for e in motor.historial.entradas] == list("AEIOU")
    assert motor.historial.entradas[-1].destino == "q5"


def test_baja_confianza_se_trata_como_vacio(motor):
    resultados = sostener(motor, "A", n=20, confianza=0.4)
    assert all(r.etiqueta == "∅" for r in resultados)
    assert motor.afd.estado_actual == "q0"
    assert len(motor.historial) == 0


def test_sin_mano_conserva_estado(motor):
    sostener(motor, "A")
    sostener(motor, None, n=20)
    assert motor.afd.estado_actual == "q1"
    assert [e.simbolo for e in motor.historial.entradas] == ["A", "∅"]


def test_etiqueta_fuera_de_sigma_es_vacio(motor):
    r = sostener(motor, "Z", n=10)
    assert r[-1].etiqueta == "∅"
    assert motor.afd.estado_actual == "q0"


def test_sena_fuera_de_orden_rechaza(motor):
    sostener(motor, "A")
    sostener(motor, "O")
    assert motor.afd.resultado is Resultado.RECHAZADA


def test_paso_solo_en_el_fotograma_confirmado(motor):
    r = sostener(motor, "A")
    assert [x.paso is not None for x in r] == [False] * (N - 1) + [True]
    assert r[-1].simbolo_emitido == "A"


def test_reinicio_automatico(motor):
    reloj = Reloj()
    for s in "AEIOU":
        sostener(motor, s, reloj=reloj)
    assert motor.afd.resultado is Resultado.ACEPTADA
    # Sigue sosteniendo U: antes de 3 s no reinicia; después sí, sin reenviar U.
    r = sostener(motor, "U", n=30, reloj=reloj)  # 1 s
    assert not any(x.reiniciado for x in r)
    r = sostener(motor, "U", n=90, reloj=reloj)  # 3 s más
    assert any(x.reiniciado for x in r)
    assert motor.afd.estado_actual == "q0"
    # Luego puede empezar de nuevo.
    sostener(motor, "A", reloj=reloj)
    assert motor.afd.estado_actual == "q1"


def test_vacio_distinto_entre_componentes():
    afd = AFD.desde_json(ruta_proyecto("config/afd.json"))
    with pytest.raises(ValueError):
        MotorReconocimiento(afd, Estabilizador(5, simbolo_vacio="NADA"))


def test_palabra_completa_con_fin():
    from lsc.fabrica import construir_sistema

    motor = construir_sistema().crear_motor()
    reloj = Reloj()
    for letra in "CASA":
        sostener(motor, letra, n=20, reloj=reloj)
    r = sostener(motor, None, n=50, reloj=reloj)[-1]
    assert r.resultado is Resultado.ACEPTADA
    assert r.palabra == "CASA"
    assert [e.simbolo for e in motor.historial.entradas] == ["C", "A", "S", "A", "∅", "#"]
    # reinicio automático: la palabra se limpia
    r = sostener(motor, None, n=120, reloj=reloj)[-1]
    assert motor.afd.estado_actual == motor.afd.estado_inicial
    assert r.palabra == ""


def test_palabra_fuera_del_diccionario_rechazada():
    from lsc.fabrica import construir_sistema

    motor = construir_sistema().crear_motor()
    for letra in "CAPA":
        sostener(motor, letra, n=20)
    assert motor.afd.resultado is Resultado.RECHAZADA
    assert motor.palabra == "CAPA"


def test_fin_no_coincide_entre_componentes():
    from lsc.fabrica import construir_sistema

    afd = construir_sistema().afd
    with pytest.raises(ValueError, match="fin"):
        MotorReconocimiento(afd, Estabilizador(5))


def test_exportar_historial(motor, tmp_path):
    sostener(motor, "A")
    ruta = motor.historial.exportar_csv(tmp_path / "h.csv")
    contenido = ruta.read_text(encoding="utf-8").splitlines()
    assert contenido[0] == "hora,simbolo,origen,destino,resultado,confianza"
    assert ",A,q0,q1,en progreso,0.9" in contenido[1]


def test_forzar_fin_y_simbolos_esperados():
    from lsc.fabrica import construir_sistema

    motor = construir_sistema().crear_motor()
    assert set(motor.simbolos_esperados()) == {"C", "M", "D", "P", "L"}
    assert motor.forzar_fin() is None  # sin letras no hay fin
    for letra in "PATO":
        sostener(motor, letra, n=20)
    assert motor.simbolos_esperados() == ["#"]
    paso = motor.forzar_fin()
    assert paso is not None and motor.afd.resultado is Resultado.ACEPTADA
    assert motor.historial.entradas[-1].simbolo == "#"


def test_baja_confianza_con_mano_no_cierra_palabra():
    from lsc.fabrica import construir_sistema

    motor = construir_sistema().crear_motor()
    for letra in "CASA":
        sostener(motor, letra, n=20)
    sostener(motor, "C", n=200, confianza=0.2)  # mano visible, clasificador dudando
    assert motor.afd.resultado is Resultado.EN_PROGRESO
    sostener(motor, None, n=50)
    assert motor.afd.resultado is Resultado.ACEPTADA
