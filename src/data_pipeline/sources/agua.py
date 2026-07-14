"""
Fuente: IRCA — Índice de Riesgo de la Calidad del Agua (nxt2-39c3).

Salida (una fila por municipio):
    cod_municipio | irca | irca_rural | nivel_riesgo_agua

Reemplaza al viejo `ambiental.py`, que apuntaba a un dataset del IDEAM que no
existía (el ID era, en realidad, un inventario de archivos administrativos).

Por qué importa: el agua es la vía de transmisión de tres eventos que este
sistema vigila (HEPATITIS A, FIEBRE TIFOIDEA, LEPTOSPIROSIS). Es una relación
causal, no una correlación decorativa.

Escala del IRCA (Resolución 2115 de 2007):
     0 – 5    sin riesgo
     5 – 14   riesgo bajo
    14 – 35   riesgo medio
    35 – 80   riesgo alto
    80 – 100  inviable sanitariamente

Se guarda el IRCA total y el RURAL por separado: el promedio municipal lo
domina la cabecera urbana, así que un municipio con IRCA urbano 0 y rural 60
se vería "sin riesgo" aunque no lo esté.
"""
from __future__ import annotations
import pandas as pd

import config


def cargar(cli) -> pd.DataFrame:
    where = None
    if config.SCOPE_DEPARTAMENTOS:
        deptos = "','".join(str(d).zfill(2) for d in config.SCOPE_DEPARTAMENTOS)
        where = f"departamentocodigo in ('{deptos}')"
    df = cli.fetch(config.DATASETS["agua"], where=where)

    df["ano"] = pd.to_numeric(df["a_o"], errors="coerce")
    df = df.sort_values("ano").groupby("municipiocodigo", as_index=False).last()

    out = pd.DataFrame({
        "cod_municipio": df["municipiocodigo"].astype(str).str.zfill(5),
        "irca": pd.to_numeric(df["irca"], errors="coerce"),
        "irca_rural": pd.to_numeric(df.get("ircarural"), errors="coerce"),
        "nivel_riesgo_agua": df.get("nivel_de_riesgo").astype(str).str.strip(),
        "ano_irca": df["ano"].astype("Int64"),
    })
    return out.dropna(subset=["irca"]).reset_index(drop=True)
