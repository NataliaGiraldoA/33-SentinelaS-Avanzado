"""
Pruebas de equidad algorítmica del Módulo 4.

El sistema declara dos criterios de priorización legítimos e incompatibles —
equidad territorial (`brecha`) e impacto poblacional (`poblacion_expuesta`) —
y los expone los dos en vez de colapsarlos en un solo ranking silencioso (ver
docs/public_impact_assessment.md). Esta prueba no valida una "métrica de
sesgo" universal: verifica que esa garantía de diseño se mantenga.

Se salta si el pipeline no se ha corrido todavía.
"""
from __future__ import annotations

import os

import pandas as pd
import pytest

import config

FALTAN_DATOS = not os.path.exists(config.OUT_PRIORIDADES)
pytestmark = pytest.mark.skipif(
    FALTAN_DATOS, reason="corre `python -m src.run_pipeline --todo` antes de estas pruebas"
)


@pytest.fixture()
def prioridades() -> pd.DataFrame:
    return pd.read_csv(config.OUT_PRIORIDADES, dtype={"cod_municipio": str})


def test_ambos_criterios_estan_presentes(prioridades):
    assert {"brecha", "poblacion_expuesta"} <= set(prioridades.columns)


def test_los_dos_rankings_pueden_diferir(prioridades):
    """Si siempre coincidieran, mostrar los dos sería teatro, no una garantía real."""
    top_equidad = set(prioridades.sort_values("brecha", ascending=False)
                      .head(10)["cod_municipio"])
    top_impacto = set(prioridades.sort_values("poblacion_expuesta", ascending=False)
                      .head(10)["cod_municipio"])
    assert top_equidad != top_impacto


def test_brecha_no_favorece_sistematicamente_a_los_mas_poblados(prioridades):
    """La brecha por equidad no debe estar dominada por la población: si el
    ranking de equidad coincidiera con el de mayor población, no habría
    diferencia real con optimizar solo impacto."""
    top_brecha = prioridades.sort_values("brecha", ascending=False).head(10)
    top_poblacion = prioridades.sort_values("poblacion", ascending=False).head(10)
    assert set(top_brecha["cod_municipio"]) != set(top_poblacion["cod_municipio"])
