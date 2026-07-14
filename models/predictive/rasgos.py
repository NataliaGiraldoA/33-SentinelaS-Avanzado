
from __future__ import annotations

import numpy as np
import pandas as pd

import config
from src.data_pipeline.transform import LLAVES, canal_por_ano, umbral_en

REZAGOS = [1, 2, 4, 8, 12]

RASGOS = ([f"n{k}" for k in REZAGOS] + [f"r{k}" for k in REZAGOS]
          + ["aceleracion", "vs_umbral", "excede_hoy", "excedio_4sem",
             "sem_sin", "sem_cos", "brote_hist_esta_sem", "escala"])


def _series(panel: pd.DataFrame):
    """Itera (clave, hist) con hist = ds, y — ordenada y filtrada por señal."""
    for clave, g in panel.groupby(LLAVES, sort=False):
        hist = (g[["fecha_semana", "casos"]]
                .rename(columns={"fecha_semana": "ds", "casos": "y"})
                .sort_values("ds").reset_index(drop=True))
        if len(hist) < config.MIN_SEMANAS_HISTORIA:
            continue
        if hist["y"].sum() < config.MIN_CASOS_TOTAL:
            continue
        yield clave, hist


def _preparar(hist: pd.DataFrame, percentil: float):
    """Precalcula, para toda la serie, lo que los rasgos necesitan."""
    canales = canal_por_ano(hist, percentil)
    y = hist["y"].to_numpy()
    ds = hist["ds"]
    umbrales = np.array([umbral_en(canales, f) for f in ds])
    excede = y > umbrales

    escala = np.maximum(pd.Series(y).expanding().mean().to_numpy(), 0.5)

    # Frecuencia histórica de brote en esta semana del año, sin mirar el presente.
    sem = ds.dt.isocalendar().week.astype(int).to_numpy()
    hist_exc = (pd.Series(excede).groupby(sem)
                .transform(lambda s: s.expanding().mean().shift(1)).to_numpy())
    return y, ds, sem, umbrales, excede, escala, hist_exc


def _rasgos_en(t: int, y, sem, umbrales, excede, escala, hist_exc) -> dict:
    """Los rasgos de la semana t. Todo mira hacia atrás, nada hacia adelante."""
    reciente = {f"n{k}": float(y[max(0, t - k + 1): t + 1].mean()) for k in REZAGOS}
    # Aceleración: el nivel de las últimas 4 semanas contra las 4 anteriores.
    # Un brote no es "hay muchos casos", es "están subiendo rápido".
    prev4 = float(y[t - 7: t - 3].mean()) if t >= 8 else reciente["n4"]
    esc = float(escala[t])
    s = int(sem[t])
    return {
        **reciente,

        **{f"r{k}": reciente[f"n{k}"] / esc for k in REZAGOS},
        "aceleracion": (reciente["n4"] + 1) / (prev4 + 1),
        "vs_umbral": (reciente["n4"] + 1) / (umbrales[t] + 1),
        "excede_hoy": float(excede[t]),
        "excedio_4sem": float(excede[max(0, t - 3): t + 1].mean()),
        "sem_sin": np.sin(2 * np.pi * s / 52),
        "sem_cos": np.cos(2 * np.pi * s / 52),
        "brote_hist_esta_sem": float(np.nan_to_num(hist_exc[t])),
        "escala": esc,
    }


def construir_ejemplos(panel: pd.DataFrame, horizonte: int,
                       percentil: float) -> pd.DataFrame:
    """Ejemplos ETIQUETADOS (para entrenar y validar): rasgos en t, verdad en t+1..t+h."""
    filas = []
    for clave, hist in _series(panel):
        y, ds, sem, umbrales, excede, escala, hist_exc = _preparar(hist, percentil)
        arranque = max(52, config.MIN_SEMANAS_HISTORIA // 2)
        for t in range(arranque, len(hist) - horizonte):
            ventana = y[t + 1: t + 1 + horizonte]
            u_fut = umbrales[t + 1: t + 1 + horizonte]
            filas.append({
                **dict(zip(LLAVES, clave)),
                "ds": ds.iloc[t],
                **_rasgos_en(t, y, sem, umbrales, excede, escala, hist_exc),
                "objetivo": float((ventana > u_fut).any()),
            })
    return pd.DataFrame(filas)


def construir_prediccion(panel: pd.DataFrame, percentil: float) -> pd.DataFrame:

    filas = []
    for clave, hist in _series(panel):
        y, ds, sem, umbrales, excede, escala, hist_exc = _preparar(hist, percentil)
        t = len(hist) - 1
        canal_hoy = float(umbrales[t])
        filas.append({
            **dict(zip(LLAVES, clave)),
            "ds": ds.iloc[t],
            **_rasgos_en(t, y, sem, umbrales, excede, escala, hist_exc),
            "casos_ultima_semana": float(y[t]),
            "casos_ultimas_4sem": float(y[t - 3: t + 1].sum()),
            "umbral_endemico": round(canal_hoy, 1),
            "media_historica": round(float(y.mean()), 2),
            "n_semanas_hist": len(hist),
            "casos_totales_hist": int(y.sum()),
        })
    return pd.DataFrame(filas)
