"""Pruebas unitarias de models/predictive/metricas.py (AUC y Brier)."""
from __future__ import annotations

import numpy as np

from models.predictive.metricas import auc, brier


def test_auc_separacion_perfecta():
    y = np.array([0, 0, 0, 1, 1, 1])
    s = np.array([0.1, 0.2, 0.3, 0.7, 0.8, 0.9])
    assert auc(y, s) == 1.0


def test_auc_separacion_invertida():
    y = np.array([0, 0, 0, 1, 1, 1])
    s = np.array([0.9, 0.8, 0.7, 0.3, 0.2, 0.1])
    assert auc(y, s) == 0.0


def test_auc_sin_clase_positiva_es_nan():
    y = np.zeros(5)
    s = np.array([0.1, 0.2, 0.3, 0.4, 0.5])
    assert np.isnan(auc(y, s))


def test_brier_prediccion_perfecta_es_cero():
    y = np.array([0, 1, 1, 0])
    p = np.array([0.0, 1.0, 1.0, 0.0])
    assert brier(y, p) == 0.0


def test_brier_penaliza_confianza_equivocada():
    y = np.array([0, 1])
    seguro_mal = brier(y, np.array([1.0, 0.0]))   # 100% seguro, y se equivoca los dos
    incierto = brier(y, np.array([0.5, 0.5]))     # no compromete nada
    assert seguro_mal > incierto
