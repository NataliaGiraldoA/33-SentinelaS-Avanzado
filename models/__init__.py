"""
models/ — el código de MODELADO de SentinelaS, más sus artefactos.

    predictive/   Módulo 2: el clasificador de riesgo de brote (rasgos, modelo,
                  baselines, métricas) y el modelo entrenado (.joblib + ficha).
    llm_rag/      Módulo 5: el agente conversacional (tool-use sobre los CSV).
    simulation/   Módulos 3 y 4: el índice de capacidad y la estrategia de
                  priorización (brecha = riesgo × (1 − capacidad)).

El pipeline de datos (M1), la API y el frontend (M6) NO están aquí: viven en
`src/`, que es lo que orquesta a estos modelos. La regla es "src/ mueve datos y
sirve; models/ decide". La configuración de todos ellos está en `config/`.
"""
