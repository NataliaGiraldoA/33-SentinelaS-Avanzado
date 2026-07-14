from __future__ import annotations

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from models.predictive.rasgos import RASGOS


def entrenar(train: pd.DataFrame) -> HistGradientBoostingClassifier:
    m = HistGradientBoostingClassifier(
        max_iter=300, learning_rate=0.05, max_depth=4,
        l2_regularization=1.0, random_state=7,
    )
    m.fit(train[RASGOS], train["objetivo"])
    return m
