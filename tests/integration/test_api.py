"""
Pruebas de integración del Módulo 6 (Flask) contra los CSV reales en
data/processed/. Se saltan si el pipeline no se ha corrido todavía —
correr primero:  python -m src.run_pipeline --todo
"""
from __future__ import annotations

import os

import pytest

import config

FALTAN_DATOS = not os.path.exists(config.OUT_RIESGO)
pytestmark = pytest.mark.skipif(
    FALTAN_DATOS, reason="corre `python -m src.run_pipeline --todo` antes de estas pruebas"
)


@pytest.fixture()
def client():
    from src.api import app
    app.config["TESTING"] = True
    return app.test_client()


def test_landing_responde_200(client):
    assert client.get("/").status_code == 200


def test_tablero_responde_200(client):
    assert client.get("/tablero").status_code == 200


def test_api_resumen_trae_los_conteos(client):
    r = client.get("/api/resumen")
    assert r.status_code == 200
    body = r.get_json()
    assert set(body) >= {"municipios", "series", "rojo", "amarillo", "verde", "chat_activo"}


def test_api_mapa_es_json_valido_sin_nan(client):
    r = client.get("/api/mapa")
    assert r.status_code == 200
    body = r.get_json()
    assert isinstance(body, list) and len(body) > 0
    # Regresión: el NaN de pandas no es JSON válido — debe llegar como null, no fallar.
    assert all("nivel" in fila for fila in body)


def test_api_serie_sin_parametros_es_400(client):
    r = client.get("/api/serie")
    assert r.status_code == 400


def test_api_municipio_inexistente_es_404(client):
    r = client.get("/api/municipio/00000")
    assert r.status_code == 404
