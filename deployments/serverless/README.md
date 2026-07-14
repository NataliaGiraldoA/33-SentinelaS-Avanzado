# deployments/serverless/

Sin funciones serverless todavía. El candidato más claro es
`.github/workflows/data-update-cron.yml`: hoy corre en un runner de GitHub
Actions, pero la misma llamada a `src.data_pipeline.ingest` cabe en una función
programada (AWS Lambda + EventBridge, Google Cloud Functions + Scheduler) si el
proyecto necesita reingestas más frecuentes que las que un runner de CI
justifica.

`src.api` (el tablero) **no** es candidato a serverless tal como está: gunicorn
mantiene el catálogo JinjaX cargado en memoria entre peticiones; una función
serverless que arranca en frío por cada request perdería esa ventaja.
