import pytest

from lsc.estabilizador import Estabilizador


def alimentar(est, etiquetas):
    """Devuelve la lista de símbolos emitidos."""
    return [s for s in (est.actualizar(e) for e in etiquetas) if s is not None]


def test_emite_al_completar_los_fotogramas():
    est = Estabilizador(fotogramas=5)
    emitidos = [est.actualizar("A") for _ in range(5)]
    assert emitidos == [None, None, None, None, "A"]


def test_sostener_la_sena_no_la_repite():
    assert alimentar(Estabilizador(5), ["A"] * 50) == ["A"]


def test_parpadeo_no_emite():
    est = Estabilizador(5)
    assert alimentar(est, ["A", "A", "E", "A", "A", "E", "A"]) == []


def test_parpadeo_durante_sena_sostenida_no_repite():
    est = Estabilizador(3)
    assert alimentar(est, ["A"] * 5 + ["E"] + ["A"] * 5) == ["A"]


def test_cambio_directo_entre_senas():
    assert alimentar(Estabilizador(3), ["A"] * 3 + ["E"] * 3) == ["A", "E"]


def test_repetir_sena_pasando_por_vacio():
    est = Estabilizador(3)
    assert alimentar(est, ["A"] * 3 + [None] * 3 + ["A"] * 3) == ["A", "∅", "A"]


def test_vacio_inicial_no_se_emite():
    assert alimentar(Estabilizador(3), [None] * 10) == []


def test_progreso():
    est = Estabilizador(4)
    assert est.progreso == 0.0
    est.actualizar("A")
    est.actualizar("A")
    assert est.progreso == pytest.approx(0.5)
    est.actualizar("A")
    est.actualizar("A")  # emitido
    assert est.progreso == 0.0


def test_reiniciar_conservando_ultimo():
    est = Estabilizador(3)
    alimentar(est, ["U"] * 3)
    est.reiniciar(conservar_ultimo=True)
    assert alimentar(est, ["U"] * 10) == []
    est.reiniciar()
    assert alimentar(est, ["U"] * 3) == ["U"]


def test_fotogramas_invalidos():
    with pytest.raises(ValueError):
        Estabilizador(0)
    with pytest.raises(ValueError):
        Estabilizador(10, simbolo_fin="#", fotogramas_fin=10)


# --- Fin de palabra -------------------------------------------------------- #
def test_mano_abajo_larga_emite_fin():
    est = Estabilizador(3, simbolo_fin="#", fotogramas_fin=8)
    assert alimentar(est, ["C"] * 3 + ["A"] * 3 + [None] * 20) == ["C", "A", "∅", "#"]


def test_mano_abajo_corta_no_emite_fin():
    est = Estabilizador(3, simbolo_fin="#", fotogramas_fin=8)
    assert alimentar(est, ["C"] * 3 + [None] * 5 + ["A"] * 3) == ["C", "∅", "A"]


def test_fin_solo_si_hubo_letras():
    est = Estabilizador(3, simbolo_fin="#", fotogramas_fin=8)
    assert alimentar(est, [None] * 30) == []
    assert alimentar(est, ["C"] * 3 + [None] * 10 + [None] * 30) == ["C", "∅", "#"]  # un solo fin


def test_progreso_fin():
    est = Estabilizador(2, simbolo_fin="#", fotogramas_fin=4)
    alimentar(est, ["C"] * 2 + [None] * 2)
    assert est.progreso_fin == pytest.approx(0.5)
    est.reiniciar()
    assert est.progreso_fin == 0.0


def test_mano_visible_con_duda_no_cierra_la_palabra():
    """Con la mano en cuadro pero sin letra clara: ∅, pero nunca '#'."""
    est = Estabilizador(3, simbolo_fin="#", fotogramas_fin=8)
    emitidos = alimentar(est, ["C"] * 3)
    emitidos += [s for s in (est.actualizar("∅", mano_presente=True) for _ in range(30)) if s]
    assert emitidos == ["C", "∅"]
    emitidos = [s for s in (est.actualizar(None) for _ in range(8)) if s]
    assert emitidos == ["#"]
