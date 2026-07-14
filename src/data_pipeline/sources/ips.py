"""
Fuente: IPS y capacidad instalada (s2ru-bqt6) — REPS, corte nov-2022.

Salida (una fila por municipio):
    cod_municipio | camas | consultorios | ambulancias | ips_publicas | ips_total

El dataset viene en formato largo: una fila por (sede, grupo de capacidad), con
`nom_grupo_capacidad` en {CAMAS, CONSULTORIOS, CAMILLAS, SALAS, AMBULANCIAS,
UNIDAD MOVIL, SILLAS} y la cantidad en `num_cantidad_capacidad_instalada`. Se pivota
a una fila por municipio.

OJO CON EL CRUCE: esta fuente no trae código DIVIPOLA, solo el nombre del
municipio en texto — hay que resolverlo (`divi.anexar_codigo`), y ese tipo de
cruce por nombre es donde se pierden filas en silencio. Por eso
`anexar_codigo` avisa cuántas no cruzaron.
"""
from __future__ import annotations
import pandas as pd

import config

# Los grupos que de verdad importan para responder a un brote. CAMILLAS, SALAS y
# SILLAS existen en el dataset pero no aportan a la pregunta "¿este municipio puede
# atender una epidemia?", así que no se cargan.
GRUPOS = {"CAMAS": "camas", "CONSULTORIOS": "consultorios", "AMBULANCIAS": "ambulancias"}


def cargar(cli, divi) -> pd.DataFrame:
    # No se filtra por departamento del lado del servidor. El REPS mete los
    # DISTRITOS en la columna de departamento (Cali dice departamento="Cali",
    # no "Valle del Cauca"), así que un `where` por nombre de departamento
    # dejaría fuera a Cali y Buenaventura sin avisar. Se baja todo (41k filas,
    # liviano), se resuelve el nombre contra DIVIPOLA, y se recorta por código.
    df = cli.fetch(config.DATASETS["ips_capacidad"])
    df = divi.anexar_codigo(df, "municipio", "departamento").dropna(subset=["cod_municipio"])
    if config.SCOPE_DEPARTAMENTOS:
        prefijos = tuple(str(d).zfill(2) for d in config.SCOPE_DEPARTAMENTOS)
        df = df[df["cod_municipio"].str.startswith(prefijos)]
    df["grupo"] = df["nom_grupo_capacidad"].astype(str).str.strip().str.upper()
    df["cantidad"] = pd.to_numeric(
        df["num_cantidad_capacidad_instalada"], errors="coerce").fillna(0)

    cap = (df[df["grupo"].isin(GRUPOS)]
           .pivot_table(index="cod_municipio", columns="grupo", values="cantidad",
                        aggfunc="sum", fill_value=0)
           .rename(columns=GRUPOS).reset_index())
    for col in GRUPOS.values():
        if col not in cap.columns:
            cap[col] = 0

    # Conteo de sedes: una sede pública en el municipio es distinto de cero sedes.
    sedes = (df.assign(publica=df["naturaleza"].astype(str).str.upper().str.startswith("P"))
               .groupby("cod_municipio")
               .agg(ips_total=("c_digo_sede", "nunique"),
                    ips_publicas=("publica", "sum"))
               .reset_index())

    return cap.merge(sedes, on="cod_municipio", how="outer").fillna(0)
