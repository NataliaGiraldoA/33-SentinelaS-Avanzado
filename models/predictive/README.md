# models/predictive/ — Módulo 2, el modelo de riesgo de brote

Todo el código del predictivo, y el modelo entrenado que produce:

```
rasgos.py               los rasgos: lo único que el modelo ve de una serie
modelo_ar.py            el estimador (HistGradientBoostingClassifier, sklearn)
modulo2_prediccion.py   valida, entrena, GUARDA y predice
baselines.py            Prophet + reglas tontas — la evidencia de por qué no Prophet
metricas.py             AUC, Brier, calibración
modelo_ar.joblib        el modelo entrenado           ← generado, no va a git
modelo_ar.json          su ficha (fecha de corte, rasgos, AUC, versión sklearn)
```

## El artefacto

`python -m src.train` entrena, valida temporalmente y **escribe**
`modelo_ar.joblib` aquí, con `modelo_ar.json` al lado como ficha. `python -m
src.inference` **lee** ese artefacto y predice sin reentrenar.

Antes no se serializaba: cada predicción reentrenaba, y no había forma de decir
qué modelo produjo un CSV. Ahora entrenar es un acto explícito que deja un
artefacto fechado.

Los dos archivos son **generados** y no van a git (`.gitignore`): el `.joblib`
no se puede revisar en un diff, y no se lee con una versión mayor de scikit-learn
distinta a la que lo escribió (por eso la ficha registra `sklearn`). Se
reconstruyen en segundos con `src.train`.
