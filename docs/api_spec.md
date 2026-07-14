# API — Módulo 6 (`src/api.py`)

Es un servidor Flask que no calcula nada por su cuenta: solo sirve como JSON
los CSV que ya produjeron los módulos 1-4 (en `data/processed/`), y expone el
chat del Módulo 5. Preferimos que fuera así para no terminar con dos lugares
distintos calculando el riesgo.

Base URL local: `http://localhost:5000`.

## Páginas (HTML, renderizado en servidor con JinjaX)

| método | ruta | qué devuelve |
|---|---|---|
| `GET` | `/` | Landing — puerta de entrada, CTA al tablero |
| `GET` | `/tablero` | El tablero: mapa, prioridades, chat |
| `GET` | `/api/municipio/<cod>` | Fragmento HTML con el detalle de un municipio (M3+M4), para el panel que se expande al hacer clic en el mapa. `404` si `cod` no existe. |

## Endpoints JSON

### `GET /api/mapa`

Un punto por municipio: coordenadas + el semáforo de su amenaza más urgente
(el peor evento, no un promedio de los 17 — promediarlos escondería el brote
que de verdad importa).

```json
[{
  "cod_municipio": "76001", "municipio": "SANTIAGO DE CALI",
  "lat": 3.413686, "lon": -76.52133,
  "poblacion": 2306851, "riesgo": 0.9971, "nivel": "ROJO",
  "evento": "INFECCION RESPIRATORIA AGUDA GRAVE IRAG INUSITADA",
  "capacidad": 0.71, "nivel_capacidad": "ALTA",
  "camas_10k": 25.5, "km_a_hospital": 0.0, "irca": 0.2
}]
```

### `GET /api/riesgo?municipio=<nombre>` (opcional)

Filas de `riesgo_por_territorio.csv`. Sin el parámetro devuelve todas las
series; con él, solo las del municipio (coincidencia exacta de nombre).

### `GET /api/prioridades`

Las 25 filas de mayor `brecha` en `prioridades.csv` — ver
[data_dictionary.md](data_dictionary.md).

### `GET /api/serie?municipio=<nombre>&evento=<nombre>`

Serie semanal (últimas 156 semanas ≈ 3 años) de una combinación
municipio×evento, para la gráfica de tendencia.

```json
{"municipio": "...", "evento": "...", "fechas": ["2020-01-06", ...], "casos": [3, 0, ...]}
```

`400` si faltan `municipio` o `evento`; `404` si la combinación no tiene serie.

### `GET /api/resumen`

Conteo agregado para las tarjetas del tablero: municipios, series totales,
cuántas en cada nivel del semáforo, ventana de predicción vigente, el
municipio con mayor brecha, y si el chat está activo (y con qué proveedor).

### `POST /api/chat`

Body: `{"pregunta": "...", "historial": [...]}` (`historial` opcional, mismo
formato que devuelve la respuesta anterior). `400` si `pregunta` viene vacía.

Respuesta: el texto de `models.llm_rag.citizen_agent.preguntar()`, más la
lista de qué herramientas se consultaron para responder — el tablero la
muestra para que se pueda revisar de dónde salió cada dato.

## Errores

Todos los endpoints de datos devuelven `404` con `{"error": "..."}` cuando el
recurso no existe, y `400` con `{"error": "..."}` cuando falta un parámetro
requerido. Los `NaN` de pandas se convierten a `null` antes de serializar
(`_json()` en `api.py`) — sin esa conversión el JSON generado no es válido y el
navegador falla con *"Unexpected token 'N'"*, aunque un test en Python no lo
detecte (Python sí acepta `NaN` como extensión propia).
