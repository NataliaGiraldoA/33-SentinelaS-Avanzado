# Los seis módulos de SentinelaS

Código de producción. El código está repartido por responsabilidad —`src/` mueve
datos y sirve, `models/` decide, `config/` los configura— y este documento cubre
los seis módulos vivan donde vivan. Para la ficha técnica del proyecto (estructura
del repo, docs/, Docker) ver el [README.md](../README.md) de la raíz.

Sistema de alerta temprana de brotes epidémicos por municipio, con datos reales de
[datos.gov.co](https://www.datos.gov.co). Los seis módulos, completos.

> Para cada municipio × enfermedad transmisible, estima la probabilidad de que los
> casos **superen el canal endémico** en las próximas 4 semanas, la cruza con la
> capacidad de respuesta del territorio, y prioriza dónde intervenir.

## Correr

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt

python -m src.run_pipeline --todo    # M1 -> M2 -> M3 -> M4 (todo el análisis, ~5 min)
python -m src.verificar              # ¿funciona todo? (~6s)
python -m src.api                    # M6: tablero -> http://localhost:5000
```

## Verificar

```bash
python -m src.verificar
```

19 comprobaciones en ~7 segundos: dependencias, `.env`, conexión al portal, datos
generados, **regresiones**, coherencia del modelo, una **llamada real** al chat y los
endpoints del tablero. Sale con código ≠ 0 si algo falla, así que sirve en CI.

Cinco de las comprobaciones son **regresiones**: bugs reales que ya ocurrieron una vez
y que la prueba existe para que no vuelvan **en silencio**. Todos se veían
perfectamente bien cuando fallaban:

| comprobación | el bug que atrapa |
|---|---|
| Los ceros implícitos se rellenaron | el 87% del panel no existía |
| Cali existe y tiene camas | Cali salía con **0 camas** (el REPS mete los Distritos en la columna de departamento) |
| CALI ≠ CALIMA | preguntar por "Cali" devolvía **Calima**: 11 camas en vez de 5.876 |
| Sin fantasmas de Zika/Chik | alertas ROJAS de enfermedades con 4 años en cero |
| El JSON de la API es válido | el `NaN` de pandas **no es JSON**: pasaba los tests de Python y reventaba el navegador |
| **NO inventa datos que no tiene** | le pregunta por Medellín (fuera del alcance) y verifica que **no se invente una cifra** |

Esa última es la que de verdad importa.

Para el chat (M5), las llaves van en el **`.env`** de la raíz (que no va a git).
Copia la plantilla y rellénala:

```powershell
Copy-Item .env.ejemplo .env    # y pega tu llave dentro
```

Y **prueba el ID del modelo antes de pelearte con un 404**:

```powershell
python -m models.llm_rag.citizen_agent --modelos   # los que TU llave puede usar
python -m models.llm_rag.citizen_agent             # chat por consola
```

`--modelos` los **llama de verdad**, no solo los lista — y hace falta: `models.list()`
devuelve modelos que la API luego rechaza (`gemini-2.5-flash` aparece en la lista y
está **vetado para llaves nuevas**). Un listado que no se puede usar es peor que
ninguno: te manda a depurar tu código cuando el problema es la cuenta.

Otros comandos: `--describe` (verifica los datasets del portal), `--eventos`
(eventos reales vs. los de `config/`), `--comparar` (mide el modelo contra
Prophet y contra reglas tontas), `--solo-m2` (reusa el panel ya descargado).

---

## Los seis módulos

| # | Qué hace | Salida |
|---|---|---|
| **1** Ingesta | Descarga y limpia 5 fuentes del portal. Normaliza contra DIVIPOLA. | `panel_semanal.csv`, `municipios.csv` |
| **2** Riesgo | Clasificador autorregresivo: ¿habrá brote en 4 semanas? | `riesgo_por_territorio.csv` |
| **3** Capacidad | Índice compuesto de capacidad de respuesta sanitaria. | `capacidad_por_municipio.csv` |
| **4** Estrategia | Cruza riesgo × capacidad → brecha crítica + recomendaciones. | `prioridades.csv` |
| **5** Conversacional | Preguntas en lenguaje natural, respondidas **con evidencia**. | — |
| **6** Tablero | Mapa, tendencias, alertas y chat. | `http://localhost:5000` |

---

## Módulo 2 — el corazón. **No es Prophet, y eso está medido**

`--comparar` enfrenta cinco predictores sobre **las mismas series, los mismos
orígenes y el mismo umbral** (461 predicciones, tasa base 17,4%):

| predictor | AUC | Brier | |
|---|---|---|---|
| **modelo_ar** | **0.940** | **0.061** | el motor actual |
| persistencia | 0.827 | 0.087 | *una regla de tres líneas* |
| **prophet** | **0.748** | 0.238 | ⚠️ **pierde contra la regla de tres líneas** |
| climatología | 0.665 | 0.147 | solo sabe la época del año |
| azar | 0.528 | 0.304 | |

**Prophet, el motor original, tenía un AUC peor que preguntar "¿venía alto las
últimas 4 semanas?".** No era falta de ajuste sino de arquitectura: Prophet
descompone la serie en tendencia + estacionalidad + ruido y **no tiene término
autorregresivo** — no puede usar "la semana pasada hubo 40 casos" para decir nada
sobre la que viene. Y a 4 semanas, esa autocorrelación *es* la señal.

**Lo que un modelo aporta es su distancia al mejor baseline, no su distancia al
azar.** Prophet sigue en el repo (`models/predictive/baselines.py`) como evidencia de por
qué el diseño es el que es.

**Validación temporal** — sobre 23.467 semanas que el modelo nunca vio:

| métrica | valor | |
|---|---|---|
| **AUC** | **0.954** | 0.5 = azar |
| Brier | **0.0280** | tasa base constante: 0.0589 |
| Precisión en ROJO | 65.8% | de las alertas rojas, cuántas fueron brote |
| Cobertura en ROJO | 70.8% | de los brotes reales, cuántos se alertaron |

Calibración de fábrica, sin parches (el planteo supervisado optimiza log-loss):
predicho 15-30% → real 20.1%; predicho 30-50% → real 40.8%; predicho >50% → real 80.8%.

---

## Las cinco correcciones que sostienen todo

**1. Los ceros implícitos.** El dataset no tiene una sola fila con `conteo = 0`:
una semana sin casos simplemente no aparece. En el Valle, **el 87% del panel no
existía**. Entrenar solo con las filas presentes es entrenar sin ver nunca un cero:
el modelo cree que el nivel normal de dengue es el nivel de las semanas *en que
hubo* dengue. Es la corrección más importante — sin ella nada de lo demás significa
nada. (`src/data_pipeline/sources/sivigila.py`)

**2. Los fantasmas.** Chikungunya (2015) y Zika (2016) fueron epidemias de
introducción única: entraron, explotaron y desaparecieron. Prophet alertaba en ROJO
(0.99) de un brote de chikungunya en Yumbo — **cero casos en cuatro años** — porque
proyectaba la estacionalidad de aquel pico para siempre. El modelo AR **no necesita
filtro**: ve los rezagos y le da 0.005 al mismo caso. Que un modelo no necesite
parches para no decir disparates es la señal de que la arquitectura sirve.

**3. Cali no existía.** El REPS mete a los **Distritos en la columna de
departamento** (`departamento: "Cali"`, no "Valle del Cauca"), y DIVIPOLA llama a
Cali "SANTIAGO DE CALI". Resultado: Cali y Buenaventura —más de la mitad de la
población del departamento— aparecían **sin una sola cama de hospital**. No lanzaba
excepción: devolvía NaN. (`src/common/divipola.py` → tabla `ALIAS`)

**4. CALI ≠ CALIMA.** En el chat, buscar municipios por subcadena hacía que
preguntar por *"Cali"* devolviera **CALIMA**: 11 camas en vez de 5.876. La respuesta
se leía perfectamente bien. Se resuelve por token completo, y ante empate no se
adivina. (`models/llm_rag/citizen_agent.py`)

**5. Sin fuga de información.** Tres reglas en todo el código: los rasgos de la
semana `t` se calculan solo con datos ≤ `t`; el canal endémico de un año se calcula
solo con los años anteriores; el corte entrenamiento/prueba es **temporal**, nunca
aleatorio. Una fuga sutil se coló una vez (`escala` como promedio de la serie
completa, futuro incluido) y aparecía entre los tres rasgos más importantes del
modelo. Está documentada en `models/predictive/rasgos.py` donde se corrigió.

---

## Módulo 3 — es un ÍNDICE, no un modelo

El Módulo 2 se valida: los brotes ocurrieron o no, y se mide si el modelo los vio
venir. **Aquí no hay nada de eso.** Nadie publica "qué tan bien respondió Zarzal al
brote de 2019", así que no existe verdad de campo contra la cual medir.

Lo honesto es un índice compuesto con **pesos explícitos y discutibles**
(`config.PESOS_CAPACIDAD`). Un índice presentado como modelo es un fraude
estadístico; un índice presentado como índice es una herramienta útil. La diferencia
está solo en cómo se cuenta.

El score es **relativo al departamento**: "capacidad 0.0" significa *"el peor del
Valle"*, no *"no tiene nada"*. Sirve para **priorizar**, no para certificar.

## Módulo 4 — la decisión que no es técnica

`brecha = riesgo × (1 − capacidad)` prioriza al municipio más desamparado sin
importar cuánta gente viva ahí. Con esa métrica **Candelaria (96.000 hab) sale antes
que Cali (2,3 millones)**. ¿Está bien? Depende de qué se optimice, y eso **no lo
decide un modelo**:

- **equidad** (que nadie quede sin respuesta por vivir lejos) → `brecha`
- **impacto** (minimizar el total de afectados) → `poblacion_expuesta`

Las dos son legítimas y son incompatibles. El sistema **calcula las dos y muestra
las dos**. Mostrar solo una sin decir cuál es tomar una decisión política y
disfrazarla de resultado técnico.

## Módulo 5 — el modelo no sabe nada

La tentación obvia es meterle los CSV al prompt. Es un error caro: un modelo con
datos en el contexto **interpola**, y una cifra inventada y plausible en salud
pública es peor que un error visible, porque nadie la detecta.

Aquí el modelo **no tiene los datos**: tiene *herramientas* para consultarlos. Cada
número de cada respuesta salió de un CSV vía pandas. Si la herramienta no encuentra
el dato, devuelve "no hay datos" y el modelo lo dice. Y cada respuesta viene con la
**traza de qué se consultó** — el tablero la muestra, para que se pueda auditar.

**Funciona con Gemini o con Claude, indistintamente.** Las herramientas
(`models/llm_rag/herramientas.py`) son **funciones planas de Python**: los dos SDK
derivan el esquema de la firma y el docstring, así que las mismas cinco funciones
sirven para ambos. Lo único específico del proveedor son ~40 líneas por cada uno
en `models/llm_rag/citizen_agent.py`.

No es purismo de arquitectura: la parte valiosa —que el modelo no pueda inventar
cifras— no tiene nada que ver con quién sea el vendedor, y un sistema de salud
pública no debería morirse porque una empresa suba los precios o retire un modelo.

```
GEMINI_API_KEY     -> Gemini  (llamada automática a funciones)
ANTHROPIC_API_KEY  -> Claude  (tool runner)
PROVEEDOR_LLM      -> decide si tienes las dos
```

### Dos trampas de Gemini que costaron encontrar

**1. `from __future__ import annotations` rompe la llamada a funciones.** Ese import
convierte todas las anotaciones en cadenas (PEP 563), así que `municipio: str` pasa a
ser el literal `"str"`. El SDK valida los argumentos con `isinstance(valor, anotacion)`
y revienta con *"isinstance() arg 2 must be a type"*. **Y Gemini se traga la
excepción**: se la devuelve al modelo como `{'error': ...}` y el modelo responde muy
educadamente *"tengo dificultades técnicas para acceder a los datos"*. Ningún stack
trace, ninguna traza en consola — solo un chat que se disculpa.

La pista que lo delató: `listar_opciones()` —la única sin parámetros— funcionaba, y
todas las demás fallaban. **Por eso `herramientas.py` no lleva ese import**, y hay un
comentario grande diciéndolo. La generación del *esquema* sí funciona con el future
import (usa `get_type_hints`, que resuelve las cadenas), así que ninguna prueba
estática lo atrapa.

**2. `models.list()` miente.** Lista modelos que la API luego rechaza con 404
(*"no longer available to new users"*). Sondeo real con una llave nueva (2026-07-12):

| modelo | |
|---|---|
| `gemini-3.1-flash-lite` | ✅ ~3s — **el configurado** |
| `gemini-3-flash-preview` | ✅ pero tardó 130s |
| `gemini-flash-latest` | ⚠️ 503, saturado |
| `gemini-2.5-flash` / `-lite` | ❌ vetados para llaves nuevas |
| `gemini-*-pro`, `gemini-2.0-*` | ❌ 429, sin cuota gratuita |

Por eso `--modelos` **los prueba**, no los lista. Y el chat reintenta con espera
exponencial ante 503/429 (transitorios), pero **no** ante 404/400 — esperar no arregla
un modelo que no existe, solo hace que el usuario espere más para leer el mismo error.

## Módulo 6 — el color nunca va solo

El semáforo verde/amarillo/rojo es **el caso clásico de fallo daltónico**. No se
ojeó, se computó con el validador de paleta:

- **CVD: PASS** — ΔE 16.9 en protanopia (umbral: 12). El trío es seguro.
- **Contraste: WARN** — el amarillo da **1.79:1** sobre fondo claro. Casi invisible.

Por eso cada nivel viaja siempre como **color + forma (▲ ● ▪) + etiqueta de texto**.
Quien no distingue los colores, y quien lo imprima en blanco y negro, lee el tablero
igual.

---

## Límites — leer antes de presentar esto

**Los datos terminan en 2022.** El portal republica el dataset (última actualización:
mayo de 2026) pero su contenido no pasa de la semana 52 de 2022, y no existe en
datos.gov.co una serie municipal semanal nacional más reciente.

O sea que el sistema **no predice el brote de la semana que viene**: pronostica las
4 semanas siguientes al último dato (enero de 2023). Presentarlo como predicción en
tiempo real sería falso, y es lo primero que preguntaría un jurado que sepa del tema.

Lo que sí se sostiene, y es fuerte: *"validado sobre 16 años, detecta el 71% de los
brotes con 4 semanas de anticipación, con 66% de precisión y probabilidades
calibradas. Conectado a la fuente en vivo del INS, corre igual."* **La demo es la
validación, no el pronóstico.**

Otros límites:
- **Solo Valle del Cauca** (`SCOPE_DEPARTAMENTOS = ["76"]`). El modelo AR escala
  bien (no reajusta un modelo por serie, como Prophet), pero la ingesta crece.
- **Cali y Buenaventura no tienen cobertura de vacunación**: son Distritos y
  reportan fuera del PAI departamental. No se les imputa la mediana — se les
  redistribuye el peso y se marca `datos_incompletos`.
- El % sin asegurar viene **negativo** en 7 municipios (El Dovio: −36,8%): la fuente
  registra más afiliados que población porque la gente se afilia donde trabaja. Se
  recorta a [0,100].
- La distancia al hospital es **en línea recta**, no por carretera. Hacia la
  cordillera y el Pacífico subestima — a Buenaventura no se llega en línea recta.
- El canal endémico usa todo el histórico, años epidémicos incluidos. La OPS
  recomienda excluirlos para que un brote pasado no ensanche el canal y esconda el
  siguiente.

---

## Los datasets (verificados contra la API)

| id | qué es | |
|---|---|---|
| `4hyg-wa9d` | Vigilancia en Salud Pública — **2007-2022, 2,4M filas, 77 eventos, 1.212 municipios** | ✅ la columna vertebral |
| `gdxc-w37w` | DIVIPOLA: 1.122 municipios + lat/lon | ✅ |
| `23gb-dhmd` | Afiliación SGSSS — Valle. La **única** fuente de población municipal del portal | ✅ |
| `s2ru-bqt6` | IPS: camas, consultorios, ambulancias (nacional) | ✅ |
| `uw8e-gzpp` | Cobertura PAI — Valle · mensual | ✅ |
| `nxt2-39c3` | **IRCA** (calidad del agua) — 2007-2024. Vía de transmisión de Hepatitis A, Tifoidea y Leptospirosis | ✅ |
| `pf3v-uy2i` | *(era el "sivigila" de la config original)* | ❌ HTTP 403 |
| `sr28-d5km` | morbilidad | ❌ 38 filas, sin municipio |
| `t493-dnv7` | vacunación NO PAI | ❌ no tabular |
| `hrtv-zqp9` | *(era "estaciones IDEAM")* | ❌ es un inventario administrativo |

**Cuatro de los siete IDs de la config original no servían.** Quedan documentados en
`config.DATASETS_DESCARTADOS` para no volver a caer.

---

## Archivos

El código se reparte en tres raíces: **`src/` mueve datos y sirve**, **`models/`
decide**, **`config/` los configura**. Los seis módulos quedan repartidos así:

```
config/                          CONFIGURACIÓN (una sola fuente por valor)
├── __init__.py                  lee los YAML, resuelve rutas, datasets y llaves
├── base_config.yaml             alcance, portal, LLM   (se leen EN RUNTIME)
├── model_hyperparams.yaml       umbrales del M2 y pesos del M3
└── security_policy.json         qué puede tocar el LLM (declarativa)

src/                             MUEVE DATOS Y SIRVE
├── api.py                       MÓDULO 6 (servidor Flask + catálogo JinjaX)
├── tablero_vista.py             MÓDULO 6: modelo del panel de detalle (M3+M4)
├── run_pipeline.py              orquestador M1->M2->M3->M4
├── train.py                     M2: descarga, valida y GUARDA el modelo
├── inference.py                 M2: CARGA el modelo guardado y predice (no reentrena)
├── common/{socrata_client,divipola}.py
├── data_pipeline/               MÓDULO 1
│   ├── ingest.py                -> panel_semanal.csv + municipios.csv
│   ├── transform.py             la definición de "brote" (canal endémico)
│   └── sources/{sivigila,afiliacion,ips,vacunacion,agua}.py
└── frontend/                    MÓDULO 6 — renderizado en Flask con JinjaX
    ├── components/*.jinja        Layout · Landing · Dashboard · MunicipioDetalle · …
    └── static/                   estilo.css · app.js · tokens.css · landing.css · landing.js

models/                          DECIDE (código de modelado + artefactos)
├── predictive/                  MÓDULO 2
│   ├── rasgos.py                los rasgos: lo único que el modelo ve (aquí se corrigió la fuga)
│   ├── modelo_ar.py             EL MOTOR: el estimador (HistGradientBoosting)
│   ├── modulo2_prediccion.py    valida, entrena, guarda, predice
│   ├── baselines.py             Prophet + reglas tontas: la evidencia
│   ├── metricas.py              AUC, Brier, calibración
│   └── modelo_ar.joblib + .json el modelo entrenado + su ficha (generados)
├── llm_rag/                     MÓDULO 5
│   ├── citizen_agent.py         el agente (tool runner Gemini/Claude)
│   └── herramientas.py          las 5 funciones que consultan los CSV
└── simulation/                  MÓDULOS 3 y 4
    ├── modulo3_capacidad.py     el índice de capacidad
    └── modulo4_estrategia.py    brecha + recomendaciones detalladas
```

**Salidas** en `data/processed/` (raíz del repo). El modelo entrenado va en
`models/predictive/` (lo escribe `train`, lo lee `inference`). `panel_semanal.csv`
trae `lat`/`lon`: el mapa no necesita otra fuente.
