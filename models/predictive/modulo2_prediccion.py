
from __future__ import annotations
import json
import os
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn

import config
from src.data_pipeline.transform import LLAVES
from models.predictive import rasgos
from models.predictive import metricas, modelo_ar


def _nivel(riesgo: float) -> str:
    if riesgo < config.SEMAFORO["verde"]:
        return "VERDE"
    if riesgo < config.SEMAFORO["amarillo"]:
        return "AMARILLO"
    return "ROJO"



def guardar(modelo, ficha: dict) -> None:
    os.makedirs(config.DIR_MODELOS, exist_ok=True)
    joblib.dump(modelo, config.OUT_MODELO)
    with open(config.OUT_MODELO_META, "w", encoding="utf-8") as f:
        json.dump(ficha, f, ensure_ascii=False, indent=2)
    print(f"  -> {config.OUT_MODELO}")


def cargar():
    if not os.path.exists(config.OUT_MODELO):
        raise FileNotFoundError(
            f"No hay modelo entrenado en {config.OUT_MODELO}.\n"
            "   Corre primero:  python -m src.train")
    with open(config.OUT_MODELO_META, encoding="utf-8") as f:
        ficha = json.load(f)
    return joblib.load(config.OUT_MODELO), ficha


def _publicar(modelo, panel: pd.DataFrame, horizonte: int,
              percentil: float) -> pd.DataFrame:
    """Predice la ventana real con el modelo dado y escribe riesgo_por_territorio.csv."""
    origen = panel["fecha_semana"].max()
    pred = rasgos.construir_prediccion(panel, percentil)
    pred["riesgo"] = np.round(modelo.predict_proba(pred[rasgos.RASGOS])[:, 1], 4)
    pred["nivel"] = pred["riesgo"].map(_nivel)
    pred["ventana"] = (f"{(origen + pd.Timedelta(weeks=1)).date()} .. "
                       f"{(origen + pd.Timedelta(weeks=horizonte)).date()}")

    cols = (LLAVES + ["riesgo", "nivel", "ventana", "casos_ultima_semana",
                      "casos_ultimas_4sem", "umbral_endemico", "media_historica",
                      "n_semanas_hist", "casos_totales_hist"])
    riesgo = (pred[cols].sort_values("riesgo", ascending=False)
              .reset_index(drop=True))

    os.makedirs(config.DIR_DATOS, exist_ok=True)
    riesgo.to_csv(config.OUT_RIESGO, index=False, encoding="utf-8")

    print(f"\n  {len(riesgo)} territorios evaluados")
    print("  Semáforo: " + " · ".join(
        f"{n} {c}" for c, n in riesgo["nivel"].value_counts().items()))
    print(f"  -> {config.OUT_RIESGO}")
    return riesgo


def _panel() -> pd.DataFrame:
    return pd.read_csv(config.OUT_PANEL, parse_dates=["fecha_semana"],
                       dtype={"cod_municipio": str}, encoding="utf-8")


def run(panel: pd.DataFrame | None = None,
        horizonte: int = config.HORIZONTE_SEMANAS,
        percentil: float = config.PERCENTIL_ENDEMICO,
        validar: bool = True) -> pd.DataFrame:
    """Entrena (validando primero), guarda el modelo y predice la ventana real."""
    if panel is None:
        panel = _panel()

    origen = panel["fecha_semana"].max()
    print("== MÓDULO 2: PREDICTIVO ==")
    print("  Motor      : clasificador autorregresivo (ver baselines.py)")
    print(f"  Origen     : {origen.date()}  (última semana con datos)")
    print(f"  Horizonte  : {horizonte} semanas -> hasta "
          f"{(origen + pd.Timedelta(weeks=horizonte)).date()}")
    print(f"  Canal      : percentil {percentil:.0%} por semana epidemiológica\n")

    print("  Construyendo ejemplos (serie × semana)...")
    ej = rasgos.construir_ejemplos(panel, horizonte, percentil)
    n_series = ej.groupby(LLAVES).ngroups
    print(f"  {len(ej):,} ejemplos · {n_series} series · "
          f"tasa base {ej['objetivo'].mean():.1%}")

    auc = None
    if validar:
        corte = origen - pd.Timedelta(weeks=78)   # último año y medio como prueba
        train, test = ej[ej["ds"] < corte], ej[ej["ds"] >= corte]
        print(f"\n  Validación temporal — entrena < {corte.date()} "
              f"({len(train):,}) · evalúa >= {corte.date()} ({len(test):,})")
        m = modelo_ar.entrenar(train)
        p = m.predict_proba(test[rasgos.RASGOS])[:, 1]
        metricas.reporte(test["objetivo"].to_numpy(), p, config.SEMAFORO["amarillo"],
                         "VALIDACIÓN — sobre semanas que el modelo NUNCA vio")
        auc = round(float(metricas.auc(test["objetivo"].to_numpy(), p)), 4)

    print("\n  Reentrenando con toda la historia y prediciendo la ventana real...")
    modelo = modelo_ar.entrenar(ej)
    guardar(modelo, {
        "entrenado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "datos_hasta": str(origen.date()),      # la fecha de corte del entrenamiento
        "horizonte_semanas": horizonte,
        "percentil_endemico": percentil,
        "n_ejemplos": int(len(ej)),
        "n_series": int(n_series),
        "tasa_base": round(float(ej["objetivo"].mean()), 4),
        "auc_validacion": auc,                  # None si se entrenó sin validar
        "rasgos": rasgos.RASGOS,
        "sklearn": sklearn.__version__,         # un .joblib no cruza versiones mayores
    })
    return _publicar(modelo, panel, horizonte, percentil)


def predecir(panel: pd.DataFrame | None = None,
             horizonte: int | None = None,
             percentil: float = config.PERCENTIL_ENDEMICO) -> pd.DataFrame:

    modelo, ficha = cargar()
    panel = _panel() if panel is None else panel
    horizonte = horizonte or ficha.get("horizonte_semanas") or config.HORIZONTE_SEMANAS

    print("== MÓDULO 2: INFERENCIA ==")
    print(f"  Modelo     : {config.OUT_MODELO}")
    print(f"  Entrenado  : {ficha.get('entrenado')} · datos hasta "
          f"{ficha.get('datos_hasta')} · AUC {ficha.get('auc_validacion')}")
    print(f"  Panel      : hasta {panel['fecha_semana'].max().date()}\n")

    if ficha.get("rasgos") and ficha["rasgos"] != rasgos.RASGOS:
        raise RuntimeError(
            "El modelo guardado se entrenó con otros rasgos que los de "
            "features/rasgos.py. Reentrena:  python -m src.train")

    return _publicar(modelo, panel, horizonte, percentil)


if __name__ == "__main__":
    run()
