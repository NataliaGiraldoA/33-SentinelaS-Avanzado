# SentinelaS en Docker

## Requisitos

- Docker Desktop (con Compose v2).
- El `.env` de la raíz con al menos una llave (`GEMINI_API_KEY` o
  `ANTHROPIC_API_KEY`) si quieres el chat del Módulo 5. Sin llave, el tablero
  funciona igual — solo el chat queda inactivo.

```powershell
Copy-Item .env.ejemplo .env    # y pega tu llave dentro
```

## Correr

```powershell
docker compose up --build
```

Y abre <http://localhost:5000>.

**La primera vez tarda ~5 minutos**: el contenedor detecta que no hay datos
generados y corre el pipeline completo (M1→M4) descargando de datos.gov.co.
Los CSV quedan en `./data/processed` de **tu disco** (bind mount), así que los
arranques siguientes son inmediatos — incluso después de un rebuild.

En segundo plano: `docker compose up -d --build` · logs: `docker compose logs -f`
· parar: `docker compose down`.

## Comandos útiles dentro del contenedor

```powershell
# Las 17 comprobaciones (~6 s) — sale con código ≠ 0 si algo falla
docker compose exec sentinelas python -m src.verificar

# Regenerar el análisis desde cero
docker compose exec sentinelas python -m src.run_pipeline --todo

# ¿Qué modelos puede usar TU llave? (los llama de verdad)
docker compose exec sentinelas python -m models.llm_rag.citizen_agent --modelos
```

También puedes regenerar los datos **sin Docker** (los comparte por el bind
mount): `python -m src.run_pipeline --todo` desde la raíz.

## Decisiones de la imagen

| decisión | por qué |
|---|---|
| **Prophet no se instala** | Solo sirve para `--comparar` (baselines); `baselines.py` lo importa en un `try/except`. Compila cmdstan: cientos de MB y muchos minutos de build. Si necesitas `--comparar`, córrelo fuera de Docker. |
| **gunicorn, no `app.run`** | `api.main()` escucha en `127.0.0.1`, inaccesible desde fuera del contenedor. gunicorn importa `src.api:app` y escucha en `0.0.0.0:5000` sin tocar el código. `--timeout 300` porque `/api/chat` reintenta ante 503/429 del LLM. |
| **`anthropic` sí se instala** | En `requirements.txt` está comentado ("instala solo el que uses"), pero la imagen soporta Gemini **o** Claude según la llave del `.env`, sin rebuild. |
| **`.env` fuera de la imagen** | Está en `.dockerignore`; compose lo inyecta como variables de entorno (`env_file`). Una imagen con llaves dentro es una llave filtrada. |
| **datos por bind mount** | `./data/processed:/app/data/processed`. Sobreviven a rebuilds, se pueden inspeccionar desde Windows, y si ya los generaste fuera de Docker se reutilizan tal cual. |
| **`Dockerfile.api` vs `Dockerfile.inference`** | `deployments/docker/Dockerfile.api` sirve el tablero (gunicorn). `Dockerfile.inference` es la misma base sin Flask/gunicorn, para reentrenar o correr el pipeline desde CI/CD sin levantar el servidor web. |
