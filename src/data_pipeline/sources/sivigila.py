"""
Fuente: vigilancia epidemiológica nacional (SIVIGILA), dataset 4hyg-wa9d.

Salida: panel semanal completo, la base temporal del Módulo 2.

    cod_municipio | evento | fecha_semana | casos

EL PUNTO IMPORTANTE: LOS CEROS IMPLÍCITOS. El dataset no tiene ninguna fila con
conteo = 0 — una semana sin casos simplemente no existe como fila. Entrenar
solo con las filas que hay le esconde al modelo la línea base real: cree que
"lo normal" es el nivel de las semanas en que sí hubo casos, y tanto el
pronóstico como el canal endémico (que se calcula sobre el histórico) quedan
sesgados hacia arriba.

La corrección es reconstruir la rejilla semanal completa y poner 0 donde no
hay fila — eso hace `_rellenar_ceros`.
"""
from __future__ import annotations
import pandas as pd

import config

# Cuántas semanas puede quedarse atrás un municipio respecto al final del
# dataset antes de que asumamos que dejó de reportar (y no que tuvo cero casos).
TOLERANCIA_REPORTE_SEMANAS = 8


def _where() -> str:
    """Filtro SoQL: se arma del lado del servidor para no bajar 2,4M de filas."""
    c = config.COLS_VIGILANCIA
    partes = []
    if config.SCOPE_DEPARTAMENTOS:
        deptos = "','".join(str(d).zfill(2) for d in config.SCOPE_DEPARTAMENTOS)
        partes.append(f"{c['cod_dpto']} in ('{deptos}')")
    if config.EVENTOS_TRANSMISIBLES:
        # Las comillas simples se escapan duplicándolas en SoQL.
        eventos = "','".join(e.replace("'", "''") for e in config.EVENTOS_TRANSMISIBLES)
        partes.append(f"{c['evento']} in ('{eventos}')")
    return " AND ".join(partes) if partes else None


def _fecha_semana(ano: pd.Series, semana: pd.Series) -> pd.Series:
    """(año, semana epidemiológica) -> lunes de esa semana.

    Se usa el calendario ISO (%G-W%V-%u). Las semanas fuera de 1..53, o la 53 en
    años ISO que solo tienen 52, quedan como NaT y se descartan.
    """
    s = (ano.astype(str).str.strip() + "-W"
         + semana.astype(int).astype(str).str.zfill(2) + "-1")
    return pd.to_datetime(s, format="%G-W%V-%u", errors="coerce")


def _rellenar_ceros(panel: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Reconstruye la rejilla semanal completa por serie (municipio × evento).

    El final de la rejilla de un municipio es la última semana en que reportó
    CUALQUIER evento — no el final global. Así no le inventamos ceros a un
    municipio que dejó de reportar: eso sería confundir "no hay datos" con
    "no hay enfermos", que es justo el error que queremos evitar.
    """
    fin_global = panel["fecha_semana"].max()
    fin_muni = panel.groupby("cod_municipio")["fecha_semana"].max()
    corte = fin_global - pd.Timedelta(weeks=TOLERANCIA_REPORTE_SEMANAS)

    series, interrumpidos = [], set()
    for (cod, evento), g in panel.groupby(["cod_municipio", "evento"], sort=False):
        fin = fin_muni[cod]
        if fin < corte:
            interrumpidos.add(cod)          # dejó de reportar: no rellenamos hasta hoy
        inicio = g["fecha_semana"].min()    # la serie empieza cuando aparece el evento
        if inicio > fin:
            continue
        rejilla = pd.date_range(inicio, fin, freq="W-MON")
        casos = (g.groupby("fecha_semana")["casos"].sum()
                  .reindex(rejilla, fill_value=0.0))
        series.append(pd.DataFrame({
            "cod_municipio": cod, "evento": evento,
            "fecha_semana": rejilla, "casos": casos.to_numpy(),
        }))

    completo = pd.concat(series, ignore_index=True)
    diag = {
        "fin_global": fin_global,
        "municipios_con_reporte_interrumpido": len(interrumpidos),
        "filas_observadas": len(panel),
        "filas_tras_rellenar": len(completo),
    }
    return completo, diag


def cargar(cli) -> tuple[pd.DataFrame, dict]:
    c = config.COLS_VIGILANCIA
    ds = config.DATASETS["vigilancia"]

    # Agregamos en el servidor: una fila por municipio × evento × año × semana.
    llaves = f"{c['cod_mun']}, {c['evento']}, {c['ano']}, {c['semana']}"
    crudo = cli.fetch(
        ds,
        select=f"{llaves}, sum({c['casos']}) as casos",
        where=_where(),
        group=llaves,
    )
    if crudo.empty:
        raise RuntimeError(
            "La consulta a vigilancia devolvió 0 filas. Revisa SCOPE_DEPARTAMENTOS "
            "(códigos DANE, ej. '76') y que los nombres de EVENTOS_TRANSMISIBLES "
            "coincidan exactamente con los del portal (--eventos los lista)."
        )

    panel = pd.DataFrame({
        "cod_municipio": crudo[c["cod_mun"]].astype(str).str.zfill(5),
        "evento": crudo[c["evento"]].astype(str).str.strip().str.upper(),
        "fecha_semana": _fecha_semana(crudo[c["ano"]], crudo[c["semana"]]),
        "casos": pd.to_numeric(crudo["casos"], errors="coerce").fillna(0.0),
    })
    n_malas = int(panel["fecha_semana"].isna().sum())
    if n_malas:
        print(f"  [sivigila] {n_malas} filas con año/semana inválidos — descartadas")
        panel = panel.dropna(subset=["fecha_semana"])

    return _rellenar_ceros(panel)
