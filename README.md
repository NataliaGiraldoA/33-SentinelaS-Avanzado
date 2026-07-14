# SentinelaS

Sistema de alerta temprana de brotes epidémicos por municipio, con datos reales de
[datos.gov.co](https://www.datos.gov.co).

> Para cada municipio y enfermedad transmisible, estima la probabilidad de que
> los casos suban por encima de lo normal en las próximas 4 semanas, la cruza
> con la capacidad de respuesta del territorio, y prioriza dónde intervenir.

## Ficha técnica

| | |
|---|---|
| **Problema** | Ver [docs/planteamiento_problema.md](docs/planteamiento_problema.md) |
| **Metodología** | CRISP-ML — ver [docs/marco_metodologico.md](docs/marco_metodologico.md) |
| **Cronograma de desarrollo** | Ver [docs/cronograma_desarrollo.md](docs/cronograma_desarrollo.md) |
| **Fuentes de datos** | 6 datasets de datos.gov.co — ver [docs/fuentes_datos.md](docs/fuentes_datos.md) |
| **Diccionario de datos** | Ver [docs/data_dictionary.md](docs/data_dictionary.md) |
| **API** | Ver [docs/api_spec.md](docs/api_spec.md) |
| **Impacto y ética** | Ver [docs/public_impact_assessment.md](docs/public_impact_assessment.md) |
| **Guía de validación** | Ver [docs/validación_guide.md](docs/validación_guide.md) |
| **Hallazgos y límites** | Ver [docs/conclusiones.md](docs/conclusiones.md) |
| **Historial de cambios** | Ver [Changelog.md](Changelog.md) |
| **Licencia** | [MIT](LICENSE) |

## Los seis módulos

| # | Qué hace | Salida |
|---|---|---|
| **1** Ingesta | Descarga y limpia 5 fuentes del portal. Normaliza contra DIVIPOLA. | `data/processed/panel_semanal.csv`, `municipios.csv` |
| **2** Riesgo | Clasificador autorregresivo: ¿habrá brote en 4 semanas? | `riesgo_por_territorio.csv` |
| **3** Capacidad | Índice compuesto de capacidad de respuesta sanitaria. | `capacidad_por_municipio.csv` |
| **4** Estrategia | Cruza riesgo × capacidad → brecha crítica + recomendaciones. | `prioridades.csv` |
| **5** Conversacional | Preguntas en lenguaje natural, respondidas con evidencia (el chat no recibe los datos directos, solo consulta herramientas). | — |
| **6** Tablero | Mapa, tendencias, alertas y chat. | `http://localhost:5000` |

**Resultado validado** (16 años, 23.467 semanas fuera de muestra): AUC 0.954,
precisión en ROJO 65.8%, cobertura en ROJO 70.8%. Detalle y calibración en
[docs/validación_guide.md](docs/validación_guide.md).

## Correr

### Con Docker (recomendado)

```powershell
Copy-Item .env.ejemplo .env    # y pega tu llave de Gemini o Claude (opcional)
docker compose up --build      # -> http://localhost:5000
```

Ver [DOCKER.md](DOCKER.md) para el detalle (primer arranque, comandos dentro
del contenedor, decisiones de la imagen).

### Sin Docker

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt

python -m src.run_pipeline --todo    # M1 -> M2 -> M3 -> M4 (todo el análisis, ~5 min)
python -m src.verificar              # ¿funciona todo? (~6s, 17 comprobaciones)
python -m src.api                    # M6: tablero -> http://localhost:5000
```

## Estructura del repositorio

El código se reparte por responsabilidad. `src/` **mueve datos y sirve**;
`models/` **decide**; `config/` los configura a los dos.

```
src/                pipeline de datos, API y frontend — ver src/README.md
  data_pipeline/      M1 · ingesta (ingest, transform, sources/)
  api.py + frontend/  M6 · tablero (Flask + JinjaX)
  train.py inference.py run_pipeline.py   orquestadores
  common/             clientes Socrata y DIVIPOLA
models/             el código de MODELADO, con sus artefactos
  predictive/         M2 · riesgo de brote (rasgos, modelo, baselines) + modelo_ar.joblib
  llm_rag/            M5 · agente conversacional (tool-use sobre los CSV)
  simulation/         M3 + M4 · capacidad y estrategia de priorización
config/             configuración: los YAML (se leen en runtime), IDs, rutas
docs/               documentación técnica (problema, metodología, API, ética, datos)
data/               raw/ processed/ external/ realtime/ — ver docs/data_dictionary.md
notebooks/          exploración y experimentación (EDA, limpieza, modelo, reportes)
reports/            resultados exportados (figuras, reporte final)
tests/              unit/ integration/ bias_tests/
deployments/        Docker, Kubernetes, serverless
.github/workflows/  CI/CD y actualización programada de datos
```

El detalle de cada módulo (con las cinco correcciones de datos que sostienen el
modelo, por qué el Módulo 2 no usa Prophet, y las dos trampas de la API de Gemini
que costó encontrar) está en [src/README.md](src/README.md).
