
from __future__ import annotations
import logging
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import config
from src.data_pipeline.transform import LLAVES, canal_endemico, umbrales_de
from models.predictive import rasgos
from models.predictive import metricas, modelo_ar

logging.getLogger("cmdstanpy").setLevel(logging.ERROR)
logging.getLogger("prophet").setLevel(logging.ERROR)

try:
    from prophet import Prophet
    HAY_PROPHET = True
except Exception:  # noqa: BLE001
    HAY_PROPHET = False

RNG = np.random.default_rng(11)


def _prophet(train: pd.DataFrame, fechas: pd.DatetimeIndex,
             umbral: np.ndarray) -> float:
    m = Prophet(yearly_seasonality=True, weekly_seasonality=False,
                daily_seasonality=False, interval_width=config.INTERVALO_PROPHET,
                uncertainty_samples=config.MUESTRAS_INCERTIDUMBRE)
    m.fit(train)
    futuro = m.make_future_dataframe(periods=len(fechas), freq="W-MON")
    muestras = np.clip(m.predictive_samples(futuro)["yhat"][-len(fechas):], 0, None)
    return float((muestras > umbral[:, None]).any(axis=0).mean())



def _persistencia(train: pd.DataFrame, canal: pd.Series, horizonte: int) -> float:

    ult = train.tail(horizonte)
    u = umbrales_de(canal, pd.DatetimeIndex(ult["ds"])).to_numpy()
    return float((ult["y"].to_numpy() > u).mean())


def _climatologia(train: pd.DataFrame, canal: pd.Series,
                  fechas: pd.DatetimeIndex) -> float:

    u = umbrales_de(canal, fechas).to_numpy()
    semanas = set(fechas.isocalendar().week.astype(int))
    t = train.copy()
    t["sem"] = t["ds"].dt.isocalendar().week.astype(int)
    t["ano"] = t["ds"].dt.year
    ventana = t[t["sem"].isin(semanas)]
    if ventana.empty:
        return 0.0
    return float((ventana.groupby("ano")["y"].max() > float(u.mean())).mean())



def _tarea(args) -> list[dict]:
    clave, hist, origenes, horizonte, percentil = args
    salida = []
    for origen in origenes:
        train = hist[hist["ds"] <= origen]
        fin = origen + pd.Timedelta(weeks=horizonte)
        test = hist[(hist["ds"] > origen) & (hist["ds"] <= fin)]
        if len(train) < config.MIN_SEMANAS_HISTORIA or len(test) < horizonte:
            continue
        if train["y"].sum() < config.MIN_CASOS_TOTAL:
            continue
        if train["y"].tail(config.VENTANA_RECIENTE_SEMANAS).sum() < config.MIN_CASOS_RECIENTES:
            continue


        canal = canal_endemico(train, percentil)
        fechas = pd.date_range(origen, periods=horizonte + 1, freq="W-MON")[1:]
        u = umbrales_de(canal, fechas).to_numpy()

        u_real = umbrales_de(canal, pd.DatetimeIndex(test["ds"])).to_numpy()
        hubo = int((test["y"].to_numpy() > u_real).any())

        fila = {
            **dict(zip(LLAVES, clave)), "ds": origen, "hubo_brote": hubo,
            "persistencia": _persistencia(train, canal, horizonte),
            "climatologia": _climatologia(train, canal, fechas),
            "azar": float(RNG.random()),
        }
        if HAY_PROPHET:
            try:
                fila["prophet"] = _prophet(train, fechas, u)
            except Exception:  # noqa: BLE001
                fila["prophet"] = np.nan
        salida.append(fila)
    return salida


def run(panel: pd.DataFrame | None = None, n_origenes: int = 4,
        horizonte: int = config.HORIZONTE_SEMANAS,
        percentil: float = config.PERCENTIL_ENDEMICO,
        jobs: int | None = None) -> pd.DataFrame:

    if panel is None:
        panel = pd.read_csv(config.OUT_PANEL, parse_dates=["fecha_semana"],
                            dtype={"cod_municipio": str}, encoding="utf-8")

    fin = panel["fecha_semana"].max()
    origenes = sorted(fin - pd.Timedelta(weeks=horizonte + 26 * k)
                      for k in range(n_origenes))

    print("== COMPARACIÓN CONTRA BASELINES (origen móvil) ==")
    print(f"  Orígenes : {', '.join(o.date().isoformat() for o in origenes)}")
    print(f"  Prophet  : {'sí' if HAY_PROPHET else 'NO INSTALADO — se omite'}")

    tareas = [(clave, g[["fecha_semana", "casos"]].rename(
                   columns={"fecha_semana": "ds", "casos": "y"}).sort_values("ds"),
               origenes, horizonte, percentil)
              for clave, g in panel.groupby(LLAVES, sort=False)]
    jobs = jobs if jobs is not None else max(1, (os.cpu_count() or 2) - 1)
    print(f"  Series   : {len(tareas)} · {jobs} proceso(s)")
    print("  (Prophet reajusta un modelo por serie y origen: esto tarda)\n")

    filas: list[dict] = []
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for i, lote in enumerate(pool.map(_tarea, tareas, chunksize=4), 1):
            filas.extend(lote)
            if i % 50 == 0 or i == len(tareas):
                print(f"    {i}/{len(tareas)} series...", flush=True)

    cmp = pd.DataFrame(filas)
    if cmp.empty:
        print("\n  !! Ninguna serie tuvo historia suficiente en los orígenes elegidos.")
        return cmp


    print("\n  Entrenando el modelo AR (solo con datos previos al primer origen)...")
    ej = rasgos.construir_ejemplos(panel, horizonte, percentil)
    corte = min(origenes) - pd.Timedelta(weeks=horizonte)
    m = modelo_ar.entrenar(ej[ej["ds"] < corte])
    ej["modelo_ar"] = m.predict_proba(ej[rasgos.RASGOS])[:, 1]
    cmp = cmp.merge(ej[LLAVES + ["ds", "modelo_ar"]], on=LLAVES + ["ds"], how="left")

    predictores = [c for c in ["modelo_ar", "prophet", "persistencia",
                               "climatologia", "azar"] if c in cmp.columns]
    cmp = cmp.dropna(subset=predictores)
    y = cmp["hubo_brote"].to_numpy()

    print("\n" + "=" * 68)
    print("  MISMAS SERIES · MISMOS ORÍGENES · MISMO UMBRAL")
    print("=" * 68)
    print(f"  {len(cmp)} predicciones · tasa base de brote {y.mean():.1%}")
    print(f"  El modelo AR solo vio datos anteriores a {corte.date()}\n")
    print(f"  {'PREDICTOR':<16}{'AUC':>7}{'BRIER':>9}")
    print("  " + "-" * 62)
    for c in sorted(predictores, key=lambda c: -metricas.auc(y, cmp[c].to_numpy())):
        a = metricas.auc(y, cmp[c].to_numpy())
        b = metricas.brier(y, cmp[c].to_numpy())
        barra = "#" * int((a - 0.5) * 60) if a > 0.5 else ""
        print(f"  {c:<16}{a:>7.3f}{b:>9.4f}   {barra}")

    print("\n  Lectura: lo que un modelo aporta es su distancia al MEJOR baseline,")
    print("  no su distancia al azar. Si no le gana a PERSISTENCIA, no está")
    print("  prediciendo: está reportando que algo ya venía alto.")

    os.makedirs(config.DIR_DATOS, exist_ok=True)
    cmp.to_csv(config.OUT_BACKTEST, index=False, encoding="utf-8")
    print(f"\n  -> {config.OUT_BACKTEST}")
    return cmp


if __name__ == "__main__":
    run()
