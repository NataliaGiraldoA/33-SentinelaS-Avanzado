"""
MÓDULO 1 — INGESTA
==================
Para lo que necesita el Módulo 2, la ingesta tiene un solo trabajo: producir el
PANEL SEMANAL COMPLETO de casos.

    cod_municipio | municipio | departamento | evento | fecha_semana | casos

"Completo" es la palabra importante: con las semanas en cero reconstruidas
(ver el comentario largo en sources/sivigila.py). Un panel con huecos no es un
panel, es una trampa.

Las fuentes de vacunación / IPS / ambiental alimentan el Módulo 3 (capacidad),
no el 2, y siguen sin implementar contra datos reales.

    python -m src.data_pipeline.ingest    # M1 suelto (lo usa el cron de CI)
"""
from __future__ import annotations
import os
import pandas as pd

import config
from src.common.socrata_client import SocrataClient
from src.common.divipola import Divipola
from src.data_pipeline.sources import sivigila, afiliacion, ips, vacunacion, agua


def describir_fuentes() -> None:
    """Imprime las columnas reales de cada dataset — para verificar config."""
    cli = SocrataClient()
    for nombre, ds in config.DATASETS.items():
        try:
            n = cli.contar(ds)
            print(f"\n[{nombre}] {ds} — {n:,} filas")
            print(f"   {cli.columnas(ds)}")
        except Exception as e:  # noqa: BLE001
            print(f"\n[{nombre}] {ds} — ERROR: {e}")
    if config.DATASETS_DESCARTADOS:
        print("\nDescartados (no usar):")
        for ds, motivo in config.DATASETS_DESCARTADOS.items():
            print(f"   {ds}: {motivo}")


def listar_eventos() -> None:
    """Los eventos que realmente existen en el portal, con su volumen.

    Sirve para verificar que los nombres de config.EVENTOS_TRANSMISIBLES estén
    escritos EXACTAMENTE igual: un nombre mal escrito no da error, da 0 filas.
    """
    cli = SocrataClient()
    c = config.COLS_VIGILANCIA
    df = cli.fetch(
        config.DATASETS["vigilancia"],
        select=f"{c['evento']}, sum({c['casos']}) as casos, "
               f"count(distinct {c['cod_mun']}) as municipios",
        group=c["evento"],
    )
    df["casos"] = pd.to_numeric(df["casos"])
    df = df.sort_values("casos", ascending=False)

    elegidos = set(config.EVENTOS_TRANSMISIBLES)
    reales = set(df[c["evento"]])
    print(f"{'EVENTO':<56}{'CASOS':>11}{'MUNIS':>7}  EN CONFIG")
    print("-" * 84)
    for _, r in df.iterrows():
        marca = "  <-- sí" if r[c["evento"]] in elegidos else ""
        print(f"{r[c['evento']][:54]:<56}{int(r['casos']):>11,}{r['municipios']:>7}{marca}")

    fantasma = elegidos - reales
    if fantasma:
        print(f"\n!! ESTOS EVENTOS DE config.py NO EXISTEN EN EL PORTAL: {sorted(fantasma)}")
        print("   Corrige el nombre o quítalos, o el pipeline los ignorará en silencio.")


def run() -> pd.DataFrame:
    print("== MÓDULO 1: INGESTA (datos.gov.co) ==")
    cli = SocrataClient()

    divi = Divipola(cli.fetch(config.DATASETS["divipola"]))
    print(f"  DIVIPOLA: {len(divi.ref)} municipios de referencia")

    ambito = (", ".join(config.SCOPE_DEPARTAMENTOS)
              if config.SCOPE_DEPARTAMENTOS else "NACIONAL")
    print(f"  Descargando vigilancia — depto(s): {ambito} · "
          f"{len(config.EVENTOS_TRANSMISIBLES)} eventos transmisibles...")
    panel, diag = sivigila.cargar(cli)

    print(f"  Filas observadas (semanas con casos)   : {diag['filas_observadas']:,}")
    print(f"  Filas tras reconstruir las semanas en 0: {diag['filas_tras_rellenar']:,}")
    print(f"  Última semana del dataset              : {diag['fin_global'].date()}")
    if diag["municipios_con_reporte_interrumpido"]:
        print(f"  !! {diag['municipios_con_reporte_interrumpido']} municipio(s) dejaron de "
              f"reportar antes del final: no se les inventaron ceros.")

    panel = divi.enriquecer(panel)

    # Códigos que no existen en DIVIPOLA — típicamente el marcador "<depto>000"
    # (p.ej. 76000 = Valle sin municipio especificar). Sin nombre ni
    # coordenadas, dejarlos crearía un municipio fantasma en el mapa.
    huerfanas = panel["municipio"].isna()
    if huerfanas.any():
        codigos = sorted(panel.loc[huerfanas, "cod_municipio"].unique())
        casos = panel.loc[huerfanas, "casos"].sum()
        print(f"  !! {huerfanas.sum():,} filas con código fuera de DIVIPOLA "
              f"({', '.join(codigos)}) — {casos:,.0f} casos sin municipio: descartadas")
        panel = panel[~huerfanas]

    orden = ["cod_municipio", "municipio", "departamento", "lat", "lon",
             "evento", "fecha_semana", "casos"]
    panel = (panel[orden]
             .sort_values(["cod_municipio", "evento", "fecha_semana"])
             .reset_index(drop=True))

    os.makedirs(config.DIR_DATOS, exist_ok=True)
    panel.to_csv(config.OUT_PANEL, index=False, encoding="utf-8")
    n_series = panel.groupby(["cod_municipio", "evento"], sort=False).ngroups
    print(f"  -> {config.OUT_PANEL}")
    print(f"     {len(panel):,} filas · {panel['cod_municipio'].nunique()} municipios · "
          f"{panel['evento'].nunique()} eventos · {n_series} series")
    return panel


def run_municipios() -> pd.DataFrame:
    """El otro artefacto del Módulo 1: una fila por municipio. Alimenta al Módulo 3.

    Cada fuente se une por `cod_municipio` con LEFT JOIN, así un municipio
    ausente de una fuente no desaparece del dataset: queda con NaN en esa
    columna, visible en vez de escondido — un municipio sin ninguna IPS
    registrada es justo el hallazgo de capacidad que importa mostrar.
    """
    print("== MÓDULO 1: DATASET POR MUNICIPIO ==")
    cli = SocrataClient()
    divi = Divipola(cli.fetch(config.DATASETS["divipola"]))

    base = divi.ref[["cod_municipio", "municipio", "departamento", "lat", "lon"]].copy()
    if config.SCOPE_DEPARTAMENTOS:
        prefijos = tuple(str(d).zfill(2) for d in config.SCOPE_DEPARTAMENTOS)
        base = base[base["cod_municipio"].str.startswith(prefijos)]
    print(f"  Base: {len(base)} municipios en el alcance")

    fuentes = [
        ("afiliación (población)", lambda: afiliacion.cargar(cli)),
        ("IPS (capacidad instalada)", lambda: ips.cargar(cli, divi)),
        ("vacunación PAI", lambda: vacunacion.cargar(cli)),
        ("calidad del agua (IRCA)", lambda: agua.cargar(cli)),
    ]
    muni = base
    for nombre, cargar in fuentes:
        try:
            df = cargar()
            muni = muni.merge(df, on="cod_municipio", how="left")
            nuevas = [c for c in df.columns if c != "cod_municipio"]
            faltan = int(muni[nuevas[0]].isna().sum()) if nuevas else 0
            print(f"  {nombre:<28} {len(df):>3} municipios"
                  + (f"  !! {faltan} sin dato" if faltan else "  (completo)"))
        except Exception as e:  # noqa: BLE001
            # Degradación elegante: si una fuente cae, el resto del sistema sigue.
            print(f"  {nombre:<28} ERROR: {e}")

    muni = muni.sort_values("cod_municipio").reset_index(drop=True)
    os.makedirs(config.DIR_DATOS, exist_ok=True)
    muni.to_csv(config.OUT_MUNICIPIOS, index=False, encoding="utf-8")
    print(f"  -> {config.OUT_MUNICIPIOS}  ({len(muni)} municipios · "
          f"{muni.shape[1]} columnas)")
    return muni


if __name__ == "__main__":
    run()
    print()
    run_municipios()
