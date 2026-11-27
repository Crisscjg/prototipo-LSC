import json

import pytest

from lsc.automata.afd import AFD
from lsc.config import (
    ConfigError,
    cargar_config_app,
    cargar_vocabulario,
    ruta_proyecto,
    verificar_coherencia,
)
from lsc.evaluacion.validacion_afd import cargar_casos, validar


def test_config_del_proyecto_es_coherente():
    from lsc.fabrica import construir_sistema

    sistema = construir_sistema()
    assert sistema.avisos == []


def test_vocabulario_abecedario():
    vocab = cargar_vocabulario(ruta_proyecto("config/vocabulario.json"))
    assert len(vocab.ids) == 27 and "Ñ" in vocab.ids
    assert vocab.dinamicas == ["G", "J", "Ñ", "Z"]  # según el diseño (Figma); provisional
    assert set(vocab.estaticas).isdisjoint(vocab.dinamicas)
    assert vocab.obtener("O").instrucciones  # la O trae sus pasos
    assert vocab.fuente_url.startswith("https://")


def test_valores_por_defecto(tmp_path):
    ruta = tmp_path / "app.json"
    ruta.write_text(json.dumps({"estabilizador": {"fotogramas": 8}}), encoding="utf-8")
    config = cargar_config_app(ruta)
    assert config["estabilizador"]["fotogramas"] == 8
    assert config["clasificacion"]["umbral_confianza"] == 0.70


@pytest.mark.parametrize(
    "contenido",
    [
        {"clasificacion": {"umbral_confianza": 1.5}},
        {"estabilizador": {"fotogramas": 0}},
        {"afd": {"reinicio_automatico_seg": -1}},
        {"afd": {"modo": "otro"}},
        {"estabilizador": {"fotogramas": 15, "fotogramas_fin": 10}},
    ],
)
def test_config_invalida(tmp_path, contenido):
    ruta = tmp_path / "app.json"
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    with pytest.raises(ConfigError):
        cargar_config_app(ruta)


def test_json_mal_formado(tmp_path):
    ruta = tmp_path / "app.json"
    ruta.write_text("{ no es json", encoding="utf-8")
    with pytest.raises(ConfigError, match="JSON inválido"):
        cargar_config_app(ruta)


def test_coherencia_detecta_diferencias():
    vocab = cargar_vocabulario(ruta_proyecto("config/vocabulario.json"))
    avisos = verificar_coherencia(vocab, {"A", "E", "Ñ", "#", "∅"}, "∅", especiales={"#"})
    assert any("'I'" in a for a in avisos)  # estática que falta en Σ
    assert any("'Ñ'" in a for a in avisos)  # dinámica: ninguna seña estática la produce
    assert not any("'#'" in a for a in avisos)


def test_casos_de_validacion_del_afd():
    afd = AFD.desde_json(ruta_proyecto("config/afd.json"))
    resumen = validar(afd, cargar_casos(ruta_proyecto("config/casos_afd.json")))
    assert resumen.fallidos == []
    assert resumen.matriz()["FA"] == 0 and resumen.matriz()["FR"] == 0
