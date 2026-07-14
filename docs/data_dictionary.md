# Diccionario de datos

Los cinco CSV que produce el pipeline (M1-M4), en `data/processed/`. Ninguno se
sube a git (se reconstruyen con `python -m src.run_pipeline --todo`); este
documento es la referencia de qué columna significa qué.

## `panel_semanal.csv` (Módulo 1) — la serie base

Una fila = un municipio × evento × semana epidemiológica. Incluye los ceros
implícitos reconstruidos (ver [conclusiones.md](conclusiones.md)).

| columna | tipo | significado |
|---|---|---|
| `cod_municipio` | str (DIVIPOLA) | código de municipio, 5 dígitos |
| `municipio`, `departamento` | str | nombre normalizado contra DIVIPOLA |
| `lat`, `lon` | float | coordenadas del municipio (de DIVIPOLA) |
| `evento` | str | uno de los 17 eventos transmisibles vigilados |
| `fecha_semana` | date | lunes de la semana epidemiológica |
| `casos` | float | conteo de casos esa semana (0 si no hubo) |

## `municipios.csv` (Módulo 1) — atributos por municipio

Una fila = un municipio. Base para el Módulo 3.

| columna | significado |
|---|---|
| `poblacion` | población del municipio (única fuente municipal del portal: afiliación SGSSS) |
| `pct_subsidiado` / `pct_sin_asegurar` | % en régimen subsidiado / % sin aseguramiento en salud (recortado a [0,100], ver límites) |
| `ambulancias`, `camas`, `consultorios` | capacidad instalada absoluta (REPS) |
| `ips_total`, `ips_publicas` | número de instituciones prestadoras de salud |
| `cobertura_pai` | % cobertura de vacunación del Plan Ampliado de Inmunización |
| `irca`, `irca_rural` | Índice de Riesgo de la Calidad del Agua (urbano / rural) |
| `nivel_riesgo_agua` | categoría del IRCA ("Sin riesgo", "Riesgo medio", ...) |

## `riesgo_por_territorio.csv` (Módulo 2) — la predicción

Una fila = un municipio × evento con riesgo evaluado en la ventana de
predicción vigente.

| columna | significado |
|---|---|
| `riesgo` | probabilidad (0-1) de que los casos superen el canal endémico en la ventana |
| `nivel` | semáforo: `VERDE` (<0.15) · `AMARILLO` (0.15-0.30) · `ROJO` (≥0.30) — cortes anclados a la tasa base observada (~12%), no arbitrarios |
| `ventana` | rango de fechas (4 semanas) que cubre la predicción |
| `casos_ultima_semana`, `casos_ultimas_4sem` | casos recientes observados |
| `umbral_endemico` | el canal endémico vigente para esa semana epidemiológica |
| `media_historica` | promedio histórico de casos para esa serie |
| `n_semanas_hist`, `casos_totales_hist` | tamaño del historial usado para calcular el canal |

## `capacidad_por_municipio.csv` (Módulo 3) — el índice compuesto

Una fila = un municipio. `capacidad` es relativo al departamento: un 0.0
significa "el peor del Valle", no "sin capacidad alguna". Los pesos están en
`config.PESOS_CAPACIDAD`.

| columna | significado |
|---|---|
| `capacidad` | índice compuesto 0-1 (pesos: camas 25%, consultorios 15%, ambulancias 10%, cobertura PAI 20%, asegurados 15%, accesibilidad 15%) |
| `nivel_capacidad` | `BAJA` / `MEDIA` / `ALTA` |
| `datos_incompletos` | marca municipios con alguna fuente faltante (ej. Cali/Buenaventura sin PAI departamental) |
| `*_10k` | la métrica absoluta normalizada por 10.000 habitantes |
| `km_a_hospital` | distancia en línea recta al hospital de referencia más cercano (≥50 camas, `config.CAMAS_HOSPITAL_REFERENCIA`) |

## `prioridades.csv` (Módulo 4) — la recomendación final

Una fila = un municipio × evento, ordenada por `brecha` descendente.

| columna | significado |
|---|---|
| `prioridad` | posición en el ranking por brecha (equidad) |
| `brecha` | `riesgo × (1 − capacidad)` — prioriza territorios desamparados, sin importar población |
| `poblacion_expuesta` | `riesgo × poblacion` — ranking alternativo por impacto poblacional (ver `api_riesgo`/tablero: se muestran ambos) |
| `recomendaciones` | texto generado por reglas explícitas sobre el vector riesgo/capacidad (`estrategia/modulo4_estrategia.py`), separadas por `\|` |

Todas las demás columnas son un join de `riesgo_por_territorio.csv` +
`capacidad_por_municipio.csv` para tener el contexto completo en una sola fila.
