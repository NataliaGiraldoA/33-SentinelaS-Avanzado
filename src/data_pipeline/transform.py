"""
TRANSFORMACIÓN — el canal endémico, o la definición de "brote"
=============================================================
Hay brote cuando los casos superan lo normal para esa época del año. El canal
endémico es ese "normal": el percentil histórico de casos de la misma semana
epidemiológica en años anteriores (estándar OPS). Evita que la temporada alta
de dengue, que llega todos los años, se confunda con un brote real.

Es la única transformación del panel crudo (`ingest.py`) que no es un rasgo del
modelo sino la ETIQUETA contra la que todo se mide, y por eso vive aquí y no en
models/predictive/: los rasgos (rasgos.py), el modelo (modelo_ar.py), los
baselines y la validación la usan los cuatro, y deben usar exactamente la misma
definición para que compararlos signifique algo.
"""
from __future__ import annotations

import pandas as pd

import config

# El grano del sistema: una serie = un municipio × una enfermedad.
LLAVES = ["cod_municipio", "municipio", "departamento", "evento"]


def canal_endemico(hist: pd.DataFrame, percentil: float) -> pd.Series:
    """Umbral por semana epidemiológica, a partir del histórico dado.

    `hist` debe traer `ds` (lunes de la semana) e `y` (casos). Quien llama debe
    pasar solo el pasado: esta función no valida eso y calculará un umbral con
    datos del futuro si se los dan.
    """
    h = hist.copy()
    h["sem"] = h["ds"].dt.isocalendar().week.astype(int)
    return (h.groupby("sem")["y"].quantile(percentil)
             .clip(lower=config.UMBRAL_MINIMO_CASOS))


def canal_por_ano(hist: pd.DataFrame, percentil: float) -> dict[int, pd.Series]:
    """El canal de cada año, calculado SOLO con los años anteriores.

    Sirve para etiquetar la historia entera sin fuga: el umbral con el que se
    juzga 2022 no sabe nada de 2022.
    """
    h = hist.copy()
    h["ano"] = h["ds"].dt.year
    h["sem"] = h["ds"].dt.isocalendar().week.astype(int)
    canales = {}
    for ano in sorted(h["ano"].unique()):
        previo = h[h["ano"] < ano]
        if previo.empty:
            continue
        canales[ano] = (previo.groupby("sem")["y"].quantile(percentil)
                              .clip(lower=config.UMBRAL_MINIMO_CASOS))
    return canales


def umbral_en(canales: dict[int, pd.Series], fecha: pd.Timestamp) -> float:
    c = canales.get(fecha.year)
    if c is None or c.empty:
        return float(config.UMBRAL_MINIMO_CASOS)
    return float(c.get(int(fecha.isocalendar().week), c.median()))


def umbrales_de(canal: pd.Series, fechas: pd.DatetimeIndex) -> pd.Series:
    sem = fechas.isocalendar().week.astype(int)
    return pd.Series([float(canal.get(s, canal.median())) for s in sem],
                     index=fechas)
