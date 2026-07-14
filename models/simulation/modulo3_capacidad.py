
from __future__ import annotations
import os

import numpy as np
import pandas as pd

import config

RADIO_TIERRA_KM = 6371.0


def _haversine(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Distancia en km entre dos puntos (vectorizado)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * RADIO_TIERRA_KM * np.arcsin(np.sqrt(a))


def distancia_a_hospital(muni: pd.DataFrame) -> pd.Series:

    ref = muni[muni["camas"].fillna(0) >= config.CAMAS_HOSPITAL_REFERENCIA]
    if ref.empty:
        return pd.Series(np.nan, index=muni.index)
    d = np.array([
        _haversine(r.lat, r.lon, ref["lat"].to_numpy(), ref["lon"].to_numpy()).min()
        for r in muni.itertuples()
    ])
    return pd.Series(d, index=muni.index)


def _percentil(s: pd.Series, invertir: bool = False) -> pd.Series:
    """Normaliza a 0-1 por rango percentil. NaN se queda NaN (no se inventa)."""
    r = s.rank(pct=True, na_option="keep")
    return (1 - r) if invertir else r


def run(muni: pd.DataFrame | None = None) -> pd.DataFrame:
    if muni is None:
        muni = pd.read_csv(config.OUT_MUNICIPIOS, dtype={"cod_municipio": str},
                           encoding="utf-8")

    print("== MÓDULO 3: CAPACIDAD ==")
    print(f"  {len(muni)} municipios · índice compuesto (NO es un modelo validado)")

    d = muni.copy()
    pob = d["poblacion"].replace(0, np.nan)

    for col in ("camas", "consultorios", "ambulancias"):
        d[f"{col}_10k"] = d[col].fillna(0) / pob * 10_000

    d["km_a_hospital"] = distancia_a_hospital(d)

    fuera = ((d["pct_sin_asegurar"] < 0) | (d["pct_sin_asegurar"] > 100)).sum()
    if fuera:
        print(f"  !! {fuera} municipio(s) con % sin asegurar fuera de [0,100] "
              f"(más afiliados que población) — recortado")
    d["pct_sin_asegurar"] = d["pct_sin_asegurar"].clip(0, 100)
    d["asegurados"] = 100 - d["pct_sin_asegurar"]

    # --- Componentes normalizados (0 = peor del Valle, 1 = mejor) -------------
    comp = pd.DataFrame({
        "camas_10k":        _percentil(d["camas_10k"]),
        "consultorios_10k": _percentil(d["consultorios_10k"]),
        "ambulancias_10k":  _percentil(d["ambulancias_10k"]),
        "cobertura_pai":    _percentil(d["cobertura_pai"]),
        "asegurados":       _percentil(d["asegurados"]),
        "accesibilidad":    _percentil(d["km_a_hospital"], invertir=True),  # más lejos = peor
    })

    # --- Score, renormalizando los pesos donde falte un componente ------------
    # Cali y Buenaventura son Distritos y no tienen `cobertura_pai` (reportan
    # aparte). Imputarles la mediana sería inventar el dato: en vez de eso se
    # redistribuye su peso entre los componentes que sí existen, y se marca
    # `datos_incompletos`.
    pesos = pd.Series(config.PESOS_CAPACIDAD)
    presente = comp.notna()
    peso_total = presente.mul(pesos, axis=1).sum(axis=1)
    d["capacidad"] = (comp.fillna(0).mul(pesos, axis=1).sum(axis=1) / peso_total).round(4)
    d["datos_incompletos"] = (~presente.all(axis=1)).map({True: "sí", False: ""})

    faltan = presente.eq(False).sum()
    for c, n in faltan[faltan > 0].items():
        quienes = d.loc[comp[c].isna(), "municipio"].tolist()
        print(f"  !! '{c}' falta en {n}: {', '.join(quienes)} — peso redistribuido")

    d["nivel_capacidad"] = pd.cut(d["capacidad"], [-0.01, 0.33, 0.66, 1.0],
                                  labels=["BAJA", "MEDIA", "ALTA"])

    cols = ["cod_municipio", "municipio", "departamento", "lat", "lon",
            "capacidad", "nivel_capacidad", "datos_incompletos",
            "poblacion", "camas", "camas_10k", "consultorios", "consultorios_10k",
            "ambulancias", "ambulancias_10k", "ips_total", "ips_publicas",
            "cobertura_pai", "pct_sin_asegurar", "pct_subsidiado",
            "km_a_hospital", "irca", "irca_rural", "nivel_riesgo_agua"]
    cap = d[[c for c in cols if c in d.columns]].sort_values("capacidad").reset_index(drop=True)

    os.makedirs(config.DIR_DATOS, exist_ok=True)
    cap.to_csv(config.OUT_CAPACIDAD, index=False, encoding="utf-8")

    print(f"\n  Capacidad: " + " · ".join(
        f"{n} {c}" for c, n in cap["nivel_capacidad"].value_counts().items()))
    print(f"  -> {config.OUT_CAPACIDAD}")
    print("\n  MENOR capacidad de respuesta (los que hay que mirar primero):")
    print(cap.head(6)[["municipio", "capacidad", "poblacion", "camas_10k",
                       "km_a_hospital", "cobertura_pai"]].to_string(index=False))
    return cap


if __name__ == "__main__":
    run()
