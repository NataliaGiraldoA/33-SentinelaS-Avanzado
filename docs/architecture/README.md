# Arquitectura

El sistema tiene seis módulos: cuatro de análisis que corren por lotes
(M1-M4), uno de chat (M5) y el tablero (M6). M1-M4 corren una vez y guardan
su resultado en `data/processed/`. M6 solo lee esos CSV, no recalcula nada. M5
consulta esos mismos CSV a través de funciones, nunca los recibe directamente
en el mensaje que le llega al modelo de lenguaje.

El código se reparte por responsabilidad, no todo bajo `src/`:

- **`src/`** — lo que mueve datos y sirve: el pipeline de ingesta (M1), la API y
  el frontend (M6), y los orquestadores (`run_pipeline`, `train`, `inference`).
- **`models/`** — lo que decide: el predictivo (M2) en `models/predictive/`, el
  agente conversacional (M5) en `models/llm_rag/`, y el índice de capacidad +
  la estrategia (M3, M4) en `models/simulation/`. El modelo entrenado se
  serializa junto a su código, en `models/predictive/`.
- **`config/`** — la configuración: los YAML (que se leen en runtime), los IDs
  de dataset y las rutas.

```mermaid
flowchart LR
    subgraph fuentes["datos.gov.co (Socrata)"]
        A1[Vigilancia SIVIGILA]
        A2[DIVIPOLA]
        A3[Afiliación SGSSS]
        A4[IPS / REPS]
        A5[Vacunación PAI]
        A6[IRCA - agua]
    end

    A1 & A2 --> M1
    A3 & A4 & A5 & A6 --> M1

    M1["M1 · Ingesta\nsrc/data_pipeline/"] -->|panel_semanal.csv\nmunicipios.csv| DATA[(data/processed/)]
    DATA --> M2["M2 · Riesgo\nmodels/predictive/\n(HistGradientBoosting + canal endémico)"]
    DATA --> M3["M3 · Capacidad\nmodels/simulation/\n(índice compuesto)"]
    M2 -->|riesgo_por_territorio.csv| DATA
    M3 -->|capacidad_por_municipio.csv| DATA
    DATA --> M4["M4 · Estrategia\nmodels/simulation/\n(brecha = riesgo × (1−capacidad))"]
    M4 -->|prioridades.csv| DATA

    DATA --> M6["M6 · Tablero\nsrc/api.py + src/frontend/\n(Flask + JinjaX)"]
    M6 <--> M5["M5 · Conversacional\nmodels/llm_rag/\n(Gemini o Claude, tool-use)"]
    DATA -. "solo vía herramientas,\nnunca en el prompt" .-> M5

    M6 --> USUARIO((Usuario))
```

## Por qué el chat (M5) no recibe los datos directamente

Podríamos haberle pasado los CSV directamente en el mensaje. No lo hicimos
porque un modelo de lenguaje con datos en el contexto puede completar cifras
que no le dieron, y en salud pública un número inventado pero creíble es peor
que un error obvio. En vez de eso, M5 recibe funciones (en
`models/llm_rag/herramientas.py`) que consultan los CSV cuando hacen falta:
si el dato no existe, la función lo dice y el modelo lo repite en vez de
adivinar.

## Entrenar vs. predecir (M2)

El modelo del M2 se **entrena** una vez (`python -m src.train`), lo que valida
temporalmente y guarda el artefacto en `models/predictive/modelo_ar.joblib` con
una ficha (`.json`: hasta qué semana vio datos, con qué rasgos, qué AUC).
Después, **predecir** (`python -m src.inference`) carga ese artefacto y lo
aplica al panel vigente, sin reentrenar. Antes los dos hacían lo mismo, y no se
podía saber qué modelo había producido un CSV.

## Cómo se despliega

`deployments/docker/Dockerfile.api` empaqueta M1-M6 con gunicorn (copia `src/`,
`models/` y `config/`). `Dockerfile.inference` es la misma base pero sin Flask,
para correr M1-M4 desde un cron o una tarea de CI/CD
(`.github/workflows/data-update-cron.yml`) sin levantar el servidor web.
`deployments/kubernetes/` es una referencia de cómo escalar M6 si hiciera falta
— M1-M4 no ganan nada con réplicas porque corren una vez y escriben a disco, así
que solo el tablero tiene autoescalado.
