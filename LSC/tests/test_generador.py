import random

import pytest

from lsc.automata.afd import AFD
from lsc.automata.generador import (
    PalabrasError,
    construir_trie,
    generar_afd_palabras,
    minimizar,
    normalizar_palabra,
    preparar_palabras,
)
from lsc.evaluacion.validacion_afd import generar_casos_palabras, validar

ESTATICAS = list("ABCDEFGHIKLMNOPQRSTUVWXY")
DINAMICAS = ["J", "Ñ", "Z", "LL", "RR"]
PALABRAS = ["CASA", "CAMA", "MESA", "GATO", "PATO", "LUNA"]


@pytest.fixture
def gen():
    return generar_afd_palabras(PALABRAS, ESTATICAS, DINAMICAS)


# --- Preparación de palabras ----------------------------------------------- #
@pytest.mark.parametrize(
    "texto, esperado",
    [("casa", "CASA"), (" Árbol ", "ARBOL"), ("canción", "CANCION"), ("niño", "NIÑO"), ("Ñandú", "ÑANDU")],
)
def test_normalizar_palabra(texto, esperado):
    assert normalizar_palabra(texto) == esperado


def test_letras_de_dos_caracteres_cuentan_como_una():
    estaticas = ESTATICAS + ["LL", "RR"]
    assert preparar_palabras(["CALLE", "PERRO"], estaticas) == [["C", "A", "LL", "E"], ["P", "E", "RR", "O"]]


@pytest.mark.parametrize(
    "palabras, fragmento",
    [
        (["CASA", "NIÑO"], "dinámicas"),
        (["CASA", "SOL"], "3 letras"),
        (["CASA", "CABALLO"], "letras"),
        (["CASA", "LOOP"], "repite la letra O"),
        (["CASA", "casa"], "repetida"),
        (["CASA", "C4SA"], "caracteres"),
        ([], "vacía"),
    ],
)
def test_palabras_invalidas(palabras, fragmento):
    with pytest.raises(PalabrasError) as e:
        preparar_palabras(palabras, ESTATICAS, DINAMICAS)
    assert any(fragmento in err for err in e.value.errores)


def test_reporta_todos_los_errores_juntos():
    with pytest.raises(PalabrasError) as e:
        preparar_palabras(["SOL", "NIÑO", "LOOP"], ESTATICAS, DINAMICAS)
    assert len(e.value.errores) >= 3


def test_prefijo_sin_simbolo_de_fin():
    with pytest.raises(PalabrasError, match="prefijo"):
        preparar_palabras(["CASA", "CASAS"], ESTATICAS, requiere_fin=False)
    # Con símbolo de fin sí es válido:
    assert len(preparar_palabras(["CASA", "CASAS"], ESTATICAS, requiere_fin=True)) == 2


# --- Construcción y minimización ------------------------------------------- #
def test_trie_acepta_exactamente_el_diccionario(gen):
    for p in PALABRAS:
        assert gen.trie.evaluar(p + "#").aceptada
        assert not gen.trie.evaluar(p).aceptada


def test_trie_etiquetas_son_prefijos(gen):
    assert gen.trie.etiquetas[gen.trie.estado_inicial] == "ε"
    assert set(gen.trie.etiquetas.values()) >= {"C", "CA", "CAS", "CASA", "CASA#"}


def test_minimizacion_reduce_estados(gen):
    assert gen.resumen["estados_trie"] == 30
    assert gen.resumen["estados_minimo"] == 14
    assert len(gen.minimo.estados_aceptacion) == 1


def test_minimizacion_fusiona_sufijos_comunes(gen):
    etiquetas = set(gen.minimo.etiquetas.values())
    assert "GAT | PAT" in etiquetas
    assert "CAM | CAS | LUN | MES" in etiquetas


def test_minimo_y_trie_son_equivalentes(gen):
    """Ambos AFD deben aceptar exactamente las mismas cadenas."""
    rng = random.Random(42)
    sigma = gen.trie.alfabeto
    cadenas = [list(p) + ["#"] for p in PALABRAS]
    for _ in range(3000):
        base = list(rng.choice(PALABRAS)) + ["#"]
        # mutaciones aleatorias pequeñas para explorar cadenas cercanas al diccionario
        for _ in range(rng.randint(0, 2)):
            i = rng.randrange(len(base) + 1)
            op = rng.choice(["insertar", "borrar", "cambiar"])
            if op == "insertar":
                base.insert(i, rng.choice(sigma))
            elif base and i < len(base):
                if op == "borrar":
                    base.pop(i)
                else:
                    base[i] = rng.choice(sigma)
        cadenas.append(base)
    for c in cadenas:
        assert gen.trie.evaluar(c).aceptada == gen.minimo.evaluar(c).aceptada, c


def test_minimizar_es_idempotente(gen):
    otra = minimizar(gen.minimo)
    assert len(otra.estados) == len(gen.minimo.estados)


def test_minimizar_afd_manual_de_vocales():
    from lsc.config import ruta_proyecto

    afd = AFD.desde_json(ruta_proyecto("config/afd.json"))
    assert len(minimizar(afd).estados) == len(afd.estados)  # ya era mínimo


def test_delta_total_en_minimo(gen):
    for q in gen.minimo.estados:
        assert set(gen.minimo.transiciones[q]) == set(gen.minimo.alfabeto)
        assert gen.minimo.transiciones[q]["∅"] == q


def test_sin_simbolo_de_fin():
    g = generar_afd_palabras(["CASA", "MESA"], ESTATICAS, simbolo_fin=None)
    assert g.minimo.evaluar("CASA").aceptada
    assert "#" not in g.minimo.alfabeto


def test_construir_trie_letras_fuera_de_palabras_van_a_rechazo():
    afd = construir_trie([["C", "A", "S", "A"]], ESTATICAS)
    assert "B" in afd.alfabeto
    assert afd.evaluar("B").estado_final == "qR"


# --- Casos generados (RF16) ------------------------------------------------ #
def test_casos_generados_pasan(gen):
    casos = generar_casos_palabras(gen.palabras, ESTATICAS)
    resumen = validar(gen.minimo, casos)
    assert resumen.fallidos == []
    m = resumen.matriz()
    assert m["VA"] == len(PALABRAS) + 1  # cada palabra + la versión con ∅ intercalados
    assert m["VR"] > m["VA"]


def test_casos_generados_detectan_un_afd_incorrecto(gen):
    """Si el AFD se generara con una palabra de menos, la validación debe fallar."""
    incompleto = generar_afd_palabras(PALABRAS[:-1], ESTATICAS).minimo
    resumen = validar(incompleto, generar_casos_palabras(gen.palabras, ESTATICAS))
    assert resumen.fallidos


# --- Tokenización de cadenas al evaluar ------------------------------------ #
def test_parsear_cadena_con_digrafos():
    g = generar_afd_palabras(["CALLE", "PERRO"], ESTATICAS + ["LL", "RR"])
    assert g.minimo.parsear_cadena("calle#") == ["C", "A", "LL", "E", "#"]
    assert g.minimo.evaluar("P E RR O #").aceptada
    assert g.minimo.evaluar("PERRO#").aceptada
