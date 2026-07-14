"""
Fuente: cobertura de vacunación PAI (uw8e-gzpp) — Valle del Cauca.

Salida (una fila por municipio):
    cod_municipio | cobertura_pai

El dataset es mensual y por biológico (BCG, POLIO, PENTA, TRIPLE VIRAL, VPH...),
con `cobertura_acumulada` en porcentaje. Se toma el último año disponible y, por
municipio, la MEDIANA de la cobertura acumulada de diciembre entre biológicos.

Por qué la mediana y no el promedio: las coberturas del PAI traen valores
absurdos (0% en municipios que sí vacunan, o 300% cuando la meta poblacional
está mal estimada). El promedio se deja arrastrar por esos disparates; la
mediana no.

El dataset ya trae `codigo_municipio` con el DIVIPOLA, así que no hay cruce por
nombre y no hay riesgo de perder filas.
"""
from __future__ import annotations
import pandas as pd

import config


def cargar(cli) -> pd.DataFrame:
    df = cli.fetch(config.DATASETS["vacunacion_pai"])

    df["ano"] = pd.to_numeric(df["a_o"], errors="coerce")
    df = df[df["ano"] == df["ano"].max()]          # el año más reciente

    # La cobertura ACUMULADA de diciembre es la del año completo. Si no hay
    # diciembre (año en curso), se toma el último mes que haya.
    orden_mes = {m: i for i, m in enumerate(
        ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO",
         "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"], 1)}
    df["m"] = df["mes"].astype(str).str.strip().str.upper().map(orden_mes)
    df = df[df["m"] == df["m"].max()]

    df["cob"] = pd.to_numeric(df["cobertura_acumulada"], errors="coerce")
    df = df[(df["cob"] > 0) & (df["cob"] <= 150)]  # descarta ceros y disparates

    out = (df.assign(cod_municipio=df["codigo_municipio"].astype(str).str.zfill(5))
             .groupby("cod_municipio", as_index=False)
             .agg(cobertura_pai=("cob", "median")))
    return out
