import pytest

from lsc.automata.afd import AFD, AFDError, Resultado, SimboloInvalido
from lsc.config import ruta_proyecto


@pytest.fixture
def afd() -> AFD:
    return AFD.desde_json(ruta_proyecto("config/afd.json"))


def definicion_minima(**cambios):
    d = {
        "estados": ["q0", "q1", "qR"],
        "alfabeto": ["A", "∅"],
        "estado_inicial": "q0",
        "estados_aceptacion": ["q1"],
        "estado_rechazo": "qR",
        "transiciones": {"q0": {"A": "q1"}},
    }
    d.update(cambios)
    return d


# --- Definición formal ----------------------------------------------------- #
def test_quintupla_del_diseno(afd):
    assert afd.estados == ["q0", "q1", "q2", "q3", "q4", "q5", "qR"]
    assert afd.alfabeto == ["A", "E", "I", "O", "U", "∅"]
    assert afd.estado_inicial == "q0"
    assert afd.estados_aceptacion == {"q5"}


def test_delta_es_total_y_determinista(afd):
    for q in afd.estados:
        assert set(afd.transiciones[q]) == set(afd.alfabeto)
        for a in afd.alfabeto:
            assert afd.transiciones[q][a] in afd.estados


def test_vacio_conserva_estado(afd):
    for q in afd.estados:
        assert afd.transiciones[q]["∅"] == q


def test_rechazo_es_sumidero(afd):
    assert all(afd.transiciones["qR"][a] == "qR" for a in afd.alfabeto)


# --- Evaluación de cadenas ------------------------------------------------- #
@pytest.mark.parametrize(
    "cadena, aceptada, final",
    [
        ("A E I O U", True, "q5"),
        ("AEIOU", True, "q5"),
        ("A, E, I, O, U", True, "q5"),
        ("A -> E -> I -> O -> U", True, "q5"),
        ("∅ A ∅ E I ∅ O U ∅", True, "q5"),
        ("_ A _ E I O U", True, "q5"),
        ("A_EIOU", True, "q5"),
        ("A∅EIOU", True, "q5"),
        ("", False, "q0"),
        ("A E I", False, "q3"),
        ("A I", False, "qR"),
        ("A A E I O U", False, "qR"),
        ("A E I O U A", False, "qR"),
    ],
)
def test_evaluar(afd, cadena, aceptada, final):
    ev = afd.evaluar(cadena)
    assert ev.aceptada is aceptada
    assert ev.estado_final == final


def test_traza_paso_a_paso(afd):
    ev = afd.evaluar("A ∅ E")
    assert [str(p) for p in ev.traza] == ["δ(q0, A) = q1", "δ(q1, ∅) = q1", "δ(q1, E) = q2"]


def test_simbolo_fuera_del_alfabeto(afd):
    ev = afd.evaluar("A X E")
    assert not ev.aceptada
    assert "X" in ev.motivo and "Σ" in ev.motivo
    assert len(ev.traza) == 1


def test_evaluar_no_altera_estado_en_vivo(afd):
    afd.procesar("A")
    afd.evaluar("A E I O U")
    assert afd.estado_actual == "q1"


# --- Uso en vivo ----------------------------------------------------------- #
def test_procesar_en_vivo(afd):
    assert afd.resultado is Resultado.EN_PROGRESO
    for s in "AEIO":
        afd.procesar(s)
        assert afd.resultado is Resultado.EN_PROGRESO
    paso = afd.procesar("U")
    assert (paso.origen, paso.destino) == ("q4", "q5")
    assert afd.resultado is Resultado.ACEPTADA
    afd.procesar("A")
    assert afd.resultado is Resultado.RECHAZADA
    afd.reiniciar()
    assert afd.estado_actual == "q0"


def test_procesar_simbolo_invalido(afd):
    with pytest.raises(SimboloInvalido):
        afd.procesar("Z")


# --- Validación de definiciones incorrectas -------------------------------- #
@pytest.mark.parametrize(
    "cambios, mensaje",
    [
        ({"estado_inicial": "qX"}, "estado inicial"),
        ({"estados_aceptacion": ["qX"]}, "F contiene"),
        ({"alfabeto": ["A"]}, "símbolo vacío"),
        ({"estado_rechazo": "qX"}, "rechazo"),
        ({"estado_rechazo": "q1"}, "no puede ser de aceptación"),
        ({"transiciones": {"qX": {"A": "q1"}}}, "estado desconocido"),
        ({"transiciones": {"q0": {"B": "q1"}}}, "fuera de Σ"),
        ({"transiciones": {"q0": {"A": "qX"}}}, "estado desconocido"),
        ({"completar_con_rechazo": False}, "no es total"),
    ],
)
def test_definiciones_invalidas(cambios, mensaje):
    with pytest.raises(AFDError, match=mensaje):
        AFD.desde_dict(definicion_minima(**cambios))


def test_falta_clave_obligatoria():
    d = definicion_minima()
    del d["estados"]
    with pytest.raises(AFDError, match="estados"):
        AFD.desde_dict(d)


# --- Representaciones (RF11) ----------------------------------------------- #
def test_tabla_y_quintupla(afd):
    encabezados, filas = afd.tabla_transiciones()
    assert encabezados == ["δ", "A", "E", "I", "O", "U", "∅"]
    assert filas[0][0] == "→q0"
    assert filas[5][0] == "*q5"
    assert filas[0][1] == "q1"
    assert "F  = {q5}" in afd.quintupla()
    assert "→q0" in afd.tabla_texto()


def test_dot(afd):
    dot = afd.a_dot()
    assert '"q5" [shape=doublecircle]' in dot
    assert '"q0" -> "q1" [label="A"]' in dot
    assert "qR" not in dot
    assert "qR" in afd.a_dot(ocultar_rechazo=False)
