"""Pruebas unitarias de src/data_pipeline/transform.py (la definición de "brote")."""
from __future__ import annotations

import pandas as pd

import config
from src.data_pipeline.transform import canal_endemico, canal_por_ano


def _serie(casos_por_semana: dict[str, float]) -> pd.DataFrame:
    fechas = pd.to_datetime(list(casos_por_semana.keys()))
    return pd.DataFrame({"ds": fechas, "y": list(casos_por_semana.values())})


def test_canal_endemico_es_el_percentil_por_semana():
    # Misma semana ISO (2) en tres años distintos: casos 10, 20, 30 -> p75 entre 20 y 30
    hist = _serie({"2019-01-07": 10, "2020-01-06": 20, "2021-01-11": 30})
    canal = canal_endemico(hist, percentil=0.75)
    semana_2 = canal.loc[2]
    assert 20 <= semana_2 <= 30


def test_canal_endemico_respeta_piso_minimo():
    # Donde lo normal son 0 casos, el canal no puede caer bajo UMBRAL_MINIMO_CASOS,
    # o "1 caso" se pintaría de brote en todo el mapa.
    hist = _serie({"2019-01-07": 0, "2020-01-06": 0})
    canal = canal_endemico(hist, percentil=0.75)
    assert canal.loc[2] >= config.UMBRAL_MINIMO_CASOS


def test_canal_por_ano_no_usa_el_propio_ano():
    # El canal de 2021 no puede depender de casos observados en 2021: sin años
    # previos, ese año queda fuera del diccionario (sin fuga de información).
    hist = _serie({"2021-01-04": 999})
    canales = canal_por_ano(hist, percentil=0.75)
    assert 2021 not in canales
