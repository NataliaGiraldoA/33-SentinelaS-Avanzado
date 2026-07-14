"""
Entrenamiento del Módulo 2 — el que ESCRIBE el modelo.

Descarga el panel vigente (Módulo 1), valida temporalmente (nunca al azar: ver
features/rasgos.py) y deja el modelo entrenado en `models/predictive/` junto a
su ficha: hasta qué semana vio datos, con qué rasgos, qué AUC sacó.

Es la mitad cara y ocasional del ciclo. La otra mitad —predecir con ese modelo,
sin reentrenar— es `inference.py`, y es la que corre seguido.

    python -m src.train
    python -m src.train --panel-local    # reentrena sin volver a descargar
"""
from __future__ import annotations
import argparse

import config
from src.data_pipeline import ingest
from models.predictive import modulo2_prediccion


def entrenar(horizonte: int | None = None, descargar: bool = True):
    panel = ingest.run() if descargar else None   # None -> lee data/processed/
    return modulo2_prediccion.run(
        panel, horizonte=horizonte or config.HORIZONTE_SEMANAS, validar=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Entrena y guarda el modelo del M2")
    ap.add_argument("--panel-local", action="store_true",
                    help="Reusa data/processed/panel_semanal.csv en vez de descargar")
    entrenar(descargar=not ap.parse_args().panel_local)
