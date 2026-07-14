# Fuentes de datos

Todos los datasets vienen del portal [datos.gov.co](https://www.datos.gov.co).
Verificamos cada ID contra la API real, no solo contra la descripción del
portal, porque en varios casos no correspondía con lo que había de verdad. La
lista completa está en `config/` (`DATASETS`, en `config/__init__.py`).

## Datasets en uso

| id | dataset | filas / cobertura | uso |
|---|---|---|---|
| `4hyg-wa9d` | Vigilancia en Salud Pública de Colombia (SIVIGILA) | 2.465.826 filas · 2007-2022 · 77 eventos · 1.212 municipios | Módulo 2 — la columna vertebral: casos por municipio × evento × año × semana |
| `gdxc-w37w` | DIVIPOLA (municipios + lat/lon) | 1.122 municipios | Normalización geográfica; el mapa del Módulo 6 |
| `23gb-dhmd` | Cobertura de afiliación SGSSS — Valle | 42 municipios × 2018-2023 | Módulo 3 — única fuente de **población** municipal encontrada en el portal; también régimen subsidiado y % sin asegurar |
| `s2ru-bqt6` | IPS: camas, consultorios, ambulancias (REPS, nacional) | nacional | Módulo 3 — capacidad instalada |
| `uw8e-gzpp` | Cobertura de vacunación PAI — Valle | mensual, por biológico | Módulo 3 — protección inmunológica |
| `nxt2-39c3` | IRCA — Índice de Riesgo de la Calidad del Agua | 2007-2024 · 1.096 municipios | Módulo 3 — vía de transmisión causal de Hepatitis A, Fiebre Tifoidea y Leptospirosis |

## Datasets que probamos y no sirvieron

| id | por qué se descartó |
|---|---|
| `pf3v-uy2i` | HTTP 403 — inaccesible desde la API pese a estar listado como público |
| `sr28-d5km` | 38 filas, sin columna de municipio: inutilizable para análisis territorial |
| `t493-dnv7` | No tabular: la API de consultas no lo puede leer |
| `hrtv-zqp9` | El nombre sugería datos de IDEAM (clima); es en realidad un inventario administrativo de activos de información |

De los 10 IDs que teníamos como candidatos al principio, 4 no sirvieron. Si
vas a cambiar algún ID en `config.py`, primero verifícalo con:

```bash
python -m src.run_pipeline --describe
```

## Actualización

El portal republica estos datasets de vez en cuando, pero como explicamos en
[conclusiones.md](conclusiones.md), la última actualización (mayo de 2026) no
trae datos más nuevos que la semana 52 de 2022. Dejamos un workflow
(`.github/workflows/data-update-cron.yml`) que revisa periódicamente si ya
hay datos más recientes.
