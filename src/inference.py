from __future__ import annotations

import pandas as pd

from models.predictive import modulo2_prediccion


def predecir(horizonte: int | None = None) -> pd.DataFrame:
    return modulo2_prediccion.predecir(horizonte=horizonte)


if __name__ == "__main__":
    predecir()
