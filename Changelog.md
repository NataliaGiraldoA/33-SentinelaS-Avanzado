# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/).

## [1.1.0] - 2026-07-13

### Changed
- Reestructuración del repositorio a la plantilla `Avanzado-ia`: `backend/` ->
  `src/`, `frontend/` -> `src/frontend/`, datos generados `backend/data/` ->
  `data/processed/`, `requirements.txt` a la raíz.
- El `Dockerfile` único se dividió en `deployments/docker/Dockerfile.api`
  (tablero, gunicorn) y `Dockerfile.inference` (pipeline sin servidor web).
- `docker-compose.yml` actualizado a las rutas nuevas.

### Added
- `docs/` con la documentación técnica del proyecto (problema, metodología
  CRISP-ML, fuentes de datos, diccionario de datos, especificación de API,
  evaluación de impacto público, guía de validación, conclusiones).
- Código repartido por responsabilidad: `src/` (pipeline de datos, API y
  frontend), `models/` (los tres modelos: `predictive/` M2, `llm_rag/` M5,
  `simulation/` M3+M4) y `config/` (los YAML, que ahora se leen en runtime).
- `src/train.py` escribe el modelo entrenado en `models/predictive/` y
  `src/inference.py` lo carga sin reentrenar (antes ambos reentrenaban).
- `tests/unit`, `tests/integration`, `tests/bias_tests` con pruebas iniciales.
- `notebooks/` con la exploración y el análisis por etapas (EDA, limpieza,
  descriptivo, modelo, reportes).
- `.github/workflows/` (CI/CD y actualización programada de datos),
  `config/` (hiperparámetros y política de seguridad desacoplados del código),
  `deployments/kubernetes/` y `deployments/serverless/`.

## [1.0.0] - 2026-07-13

### Added
- Primera versión funcional: los seis módulos (ingesta, riesgo, capacidad,
  estrategia, conversacional, tablero) sobre datos reales de datos.gov.co.
