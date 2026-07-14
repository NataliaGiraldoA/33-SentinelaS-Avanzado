"""
Fuente: cobertura de afiliación al SGSSS (23gb-dhmd) — Valle del Cauca.

Salida (una fila por municipio):
    cod_municipio | poblacion | pct_subsidiado | pct_sin_asegurar

Este dataset resuelve el denominador del Módulo 3: la POBLACIÓN. Sin ella no
hay "camas por habitante" — 200 camas en Cali no son lo mismo que 200 en
Alcalá. No hay en datos.gov.co una proyección de población municipal a nivel
nacional; este es el mejor sustituto, y cubre los 42 municipios del Valle.

También trae dos variables que son señal, no solo denominador:
  · pct_subsidiado    — proxy de pobreza (régimen subsidiado = quien no puede pagar).
  · pct_sin_asegurar  — gente fuera del sistema: capacidad que existe pero no
                        se puede usar.
"""
from __future__ import annotations
import pandas as pd

import config


def cargar(cli) -> pd.DataFrame:
    df = cli.fetch(config.DATASETS["afiliacion"])

    df["periodo"] = pd.to_numeric(df["periodo"], errors="coerce")
    # El dataset trae 2018-2023: nos quedamos con el año más reciente de cada
    # municipio (la capacidad se mide hoy, no en promedio histórico).
    df = df.sort_values("periodo").groupby("codigo", as_index=False).last()

    num = lambda c: pd.to_numeric(df[c], errors="coerce")
    out = pd.DataFrame({
        "cod_municipio": df["codigo"].astype(str).str.zfill(5),
        "poblacion": num("estimacion_y_proyeccion_de_cobertura"),
        "pct_subsidiado": num("porcentaje_regimen_subsidiado"),
        "pct_sin_asegurar": num("porcentaje_poblacion_sin_asegurar"),
        "ano_afiliacion": df["periodo"].astype("Int64"),
    })
    return out[out["poblacion"] > 0].reset_index(drop=True)
