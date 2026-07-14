"""
Orquestador SentinelaS.

Desde la raíz del proyecto:

    python -m src.run_pipeline --describe   # verifica los datasets del portal
    python -m src.run_pipeline --eventos    # eventos reales vs. los de config.py
    python -m src.run_pipeline --todo       # M1 -> M2 -> M3 -> M4 (todo el análisis)
    python -m src.run_pipeline              # M1 + M2 (ingesta + riesgo)
    python -m src.run_pipeline --solo-m2    # reusa el panel descargado (rápido)
    python -m src.run_pipeline --comparar   # el modelo vs Prophet vs reglas tontas

Y luego, para el tablero y el chat:

    python -m src.api                       # M6 -> http://localhost:5000
    python -m models.llm_rag.citizen_agent      # M5 por consola
"""
from __future__ import annotations
import argparse

import pandas as pd

import config
from src.data_pipeline import ingest
from models.predictive import modulo2_prediccion, baselines
from models.simulation import modulo3_capacidad
from models.simulation import modulo4_estrategia


def main() -> None:
    ap = argparse.ArgumentParser(description="SentinelaS — pipeline sobre datos.gov.co")
    ap.add_argument("--describe", action="store_true",
                    help="Columnas y volumen reales de cada dataset")
    ap.add_argument("--eventos", action="store_true",
                    help="Eventos reales del portal vs. los de config.py")
    ap.add_argument("--todo", action="store_true",
                    help="Corre los cuatro módulos de análisis (M1-M4)")
    ap.add_argument("--solo-m2", action="store_true",
                    help="Salta la ingesta y reusa data/panel_semanal.csv")
    ap.add_argument("--comparar", action="store_true",
                    help="Mide el modelo contra Prophet y contra reglas tontas (tarda)")
    ap.add_argument("--sin-validar", action="store_true",
                    help="Salta la validación temporal del M2 (solo predice)")
    ap.add_argument("--horizonte", type=int, default=config.HORIZONTE_SEMANAS)
    ap.add_argument("--jobs", type=int, default=None)
    args = ap.parse_args()

    if args.describe:
        ingest.describir_fuentes()
        return
    if args.eventos:
        ingest.listar_eventos()
        return

    # --- M1: ingesta -------------------------------------------------------
    if args.solo_m2:
        panel = pd.read_csv(config.OUT_PANEL, parse_dates=["fecha_semana"],
                            dtype={"cod_municipio": str}, encoding="utf-8")
        print(f"Panel reusado: {config.OUT_PANEL} ({len(panel):,} filas)\n")
    else:
        panel = ingest.run()
        print()
        if args.todo:
            ingest.run_municipios()
            print()

    if args.comparar:
        baselines.run(panel, horizonte=args.horizonte, jobs=args.jobs)
        print()

    # --- M2: riesgo --------------------------------------------------------
    riesgo = modulo2_prediccion.run(panel, horizonte=args.horizonte,
                                    validar=not args.sin_validar)
    if not riesgo.empty and not args.todo:
        print("\n" + "=" * 92)
        print("  TERRITORIOS PRIORITARIOS — mayor probabilidad de brote")
        print("=" * 92)
        cols = ["municipio", "evento", "riesgo", "nivel", "casos_ultimas_4sem",
                "umbral_endemico", "media_historica"]
        print(riesgo[cols].head(15).to_string(index=False))

    if not args.todo:
        print("\n  (--todo corre además el M3 de capacidad y el M4 de brecha crítica)")
        return

    # --- M3: capacidad · M4: brecha ---------------------------------------
    print()
    capacidad = modulo3_capacidad.run()
    print()
    modulo4_estrategia.run(riesgo, capacidad)

    print("\n" + "=" * 92)
    print("  LISTO. Para el tablero y el chat:")
    print("     python -m src.api      ->  http://localhost:5000")
    print("=" * 92)


if __name__ == "__main__":
    main()
