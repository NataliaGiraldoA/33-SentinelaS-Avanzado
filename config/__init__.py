"""
CONFIGURACIÓN DE SENTINELAS
===========================
Toda la configuración vive en esta carpeta, y hay una sola fuente de verdad para
cada valor:

    base_config.yaml        qué datos, de dónde y con qué alcance
    model_hyperparams.yaml  con qué números (umbrales, pesos, semáforo)
    security_policy.json    qué puede tocar el LLM (declarativa, para quien audite)
    __init__.py             este archivo: LEE los YAML, resuelve rutas y llaves

Antes los YAML eran decorativos —confesaban en un comentario que nadie los leía y
duplicaban a mano los valores que el código tenía por su cuenta—, que es la peor
forma posible de configuración: dos sitios que dicen lo mismo hasta el día en que
dejan de decirlo. Ahora el YAML es el original y Python lo lee.

Lo que NO está en el YAML y sí aquí: los IDs de dataset y sus columnas (no son
perillas que alguien vaya a girar: son la firma de la API de datos.gov.co, y
vienen con el porqué de cada descarte), las llaves (que se leen del entorno y
nunca se escriben en un archivo del repo) y las rutas (que se derivan de la raíz).

    import config
    config.DATASETS["vigilancia"]   ->  "4hyg-wa9d"
    config.SEMAFORO["amarillo"]     ->  0.30   (sale de model_hyperparams.yaml)
"""
from __future__ import annotations
import json
import os

import yaml

# La raíz del repo, en absoluto: así los comandos funcionan sin importar desde
# qué carpeta se corran.   config/__init__.py -> config/ -> raíz
_AQUI = os.path.dirname(os.path.abspath(__file__))
_RAIZ = os.path.dirname(_AQUI)


def _yaml(nombre: str) -> dict:
    with open(os.path.join(_AQUI, nombre), encoding="utf-8") as f:
        return yaml.safe_load(f)


# --- Carga del .env -----------------------------------------------------------
# Las llaves viven en el .env de la raíz (no va a git). `.env.ejemplo` sí va: es
# la plantilla de qué configurar.
#
# Una variable puesta en la terminal gana sobre el .env (override=False), para
# poder probar otra llave sin editar el archivo.
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(_RAIZ, ".env"), override=False)
except ImportError:
    pass   # sin python-dotenv el sistema sigue: solo lee variables de entorno

_BASE = _yaml("base_config.yaml")
_HIPER = _yaml("model_hyperparams.yaml")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
APP_NOMBRE = _BASE["app"]["nombre"]
APP_PUERTO = int(_BASE["app"]["puerto"])

# ---------------------------------------------------------------------------
# Portal Socrata (datos.gov.co)
# ---------------------------------------------------------------------------
SOCRATA_DOMAIN = _BASE["portal_datos"]["dominio"]

# Token opcional. Sin token funciona, pero con límite de peticiones más bajo.
#   PowerShell:  $env:SOCRATA_APP_TOKEN = "xxxx"
SOCRATA_APP_TOKEN = os.getenv("SOCRATA_APP_TOKEN")

# ---------------------------------------------------------------------------
# Datasets — verificados contra la API. No son perillas de configuración: son la
# firma de datos.gov.co, y cambiar uno exige volver a verificarlo con
#     python -m src.run_pipeline --describe
# ---------------------------------------------------------------------------
DATASETS = {
    # --- Módulo 2 (riesgo) ---------------------------------------------------
    # 2.465.826 filas · 2007-2022 · 77 eventos · 1.212 municipios. Ya viene
    # agregado a municipio × evento × año × semana, con código DIVIPOLA.
    "vigilancia":     "4hyg-wa9d",   # Vigilancia en Salud Pública de Colombia
    "divipola":       "gdxc-w37w",   # 1.122 municipios + lat/lon (mapa del M6)

    # --- Módulo 3 (capacidad) ------------------------------------------------
    # 42 municipios del Valle × 2018-2023. Única fuente de POBLACIÓN municipal
    # del portal; también trae régimen subsidiado y % sin asegurar.
    "afiliacion":     "23gb-dhmd",   # Cobertura de afiliación SGSSS — Valle
    "ips_capacidad":  "s2ru-bqt6",   # IPS: camas, consultorios, ambulancias (nacional)
    "vacunacion_pai": "uw8e-gzpp",   # Cobertura PAI — Valle · mensual · por biológico

    # Vía de transmisión de Hepatitis A, Fiebre Tifoidea y Leptospirosis.
    "agua":           "nxt2-39c3",   # Calidad del Agua para Consumo Humano (IRCA)
}

# IDs descartados de una config anterior — cuatro de los siete originales no
# servían. Se dejan documentados para no volver a caer en ellos.
DATASETS_DESCARTADOS = {
    "pf3v-uy2i": "HTTP 403",
    "sr28-d5km": "38 filas, sin municipio",
    "t493-dnv7": "no tabular",
    "hrtv-zqp9": "ID equivocado (no es IDEAM)",
}

# Nombres reales de las columnas de "vigilancia" (4hyg-wa9d).
COLS_VIGILANCIA = {
    "cod_mun":   "cod_mun_o",
    "cod_dpto":  "cod_dpto_o",
    "municipio": "municipio_ocurrencia",
    "depto":     "departamento_ocurrencia",
    "evento":    "nombre_evento",
    "ano":       "ano",
    "semana":    "semana",
    "casos":     "conteo",
}

# Nombres reales de las columnas de DIVIPOLA (gdxc-w37w).
COLS_DIVIPOLA = {
    "cod_mun": "cod_mpio", "municipio": "nom_mpio", "depto": "dpto",
    "lat": "latitud", "lon": "longitud",
}

# ---------------------------------------------------------------------------
# Alcance  (base_config.yaml -> alcance)
# ---------------------------------------------------------------------------
# Códigos DANE de departamento. 76 = Valle del Cauca (42 municipios).
# Lista vacía en el YAML = cobertura nacional (mucho más lento).
SCOPE_DEPARTAMENTOS: list[str] | None = _BASE["alcance"]["departamentos"] or None

# Eventos transmisibles con potencial de brote. El YAML excluye a propósito los
# eventos NO transmisibles del catálogo (violencia, intoxicaciones, cáncer,
# mortalidad materna...): no son "brotes".
EVENTOS_TRANSMISIBLES = list(_BASE["alcance"]["eventos_transmisibles"])

# ---------------------------------------------------------------------------
# Módulo 2 — Predictivo  (model_hyperparams.yaml -> modulo2_predictivo)
# ---------------------------------------------------------------------------
_M2 = _HIPER["modulo2_predictivo"]

HORIZONTE_SEMANAS = int(_M2["horizonte_semanas"])       # ventana a pronosticar
MIN_SEMANAS_HISTORIA = int(_M2["min_semanas_historia"])
MIN_CASOS_TOTAL = int(_M2["min_casos_total"])

# CIRCULACIÓN RECIENTE — un filtro que el motor actual ya no necesita, pero que
# baselines.py sigue usando para que la comparación contra Prophet sea justa:
# Prophet alertaba en ROJO de un chikungunya con cuatro años en cero, porque
# proyectaba para siempre la estacionalidad del pico de 2015. El modelo
# autorregresivo ve los rezagos y aprende solo que cero casos = cero riesgo.
MIN_CASOS_RECIENTES = int(_M2["min_casos_recientes"])
VENTANA_RECIENTE_SEMANAS = int(_M2["ventana_reciente_semanas"])
MUESTRAS_INCERTIDUMBRE = int(_M2["muestras_incertidumbre"])
INTERVALO_PROPHET = float(_M2["intervalo_prophet"])

# Canal endémico: percentil histórico por semana epidemiológica que define el
# umbral de brote. 0.75 = estándar OPS. Súbelo a 0.90 para alarmar menos.
PERCENTIL_ENDEMICO = float(_M2["percentil_endemico"])
MIN_ANOS_CANAL = int(_M2["min_anos_canal"])

# Piso absoluto del umbral: sin él, donde lo normal es 0 casos, "1 caso" ya
# contaría como brote y el mapa se pintaría de rojo por ruido.
UMBRAL_MINIMO_CASOS = int(_M2["umbral_minimo_casos"])

# Semáforo sobre la probabilidad de brote, con los cortes anclados a la tasa base
# observada — un semáforo con cortes arbitrarios pintaría de rojo lo normal.
SEMAFORO = {k: float(v) for k, v in _M2["semaforo"].items()}   # >= amarillo => ROJO

# ---------------------------------------------------------------------------
# Módulo 3 — Capacidad  (model_hyperparams.yaml -> modulo3_capacidad)
# ---------------------------------------------------------------------------
# Los pesos son un JUICIO, no un resultado validado: a diferencia del Módulo 2,
# aquí no hay datos de "qué tan bien respondió este municipio a un brote" contra
# los cuales medirlos. Por eso viven en el YAML, explícitos y discutibles, en vez
# de escondidos en el código.
_M3 = _HIPER["modulo3_capacidad"]

PESOS_CAPACIDAD = {k: float(v) for k, v in _M3["pesos"].items()}
CAMAS_HOSPITAL_REFERENCIA = int(_M3["camas_hospital_referencia"])

# ---------------------------------------------------------------------------
# Módulo 5 — Conversacional
# ---------------------------------------------------------------------------
# Funciona con GEMINI o con CLAUDE. Las herramientas son funciones planas de
# Python; ambos SDK derivan el esquema de la firma, así que cambiar de proveedor
# no toca la lógica.
#
# Nunca escribas la llave en un archivo del repo.
#   PowerShell:  $env:GEMINI_API_KEY = "AIza..."
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Si hay las dos llaves, esto decide. Vacío = usa la que encuentre (Gemini primero).
PROVEEDOR_LLM = os.getenv("PROVEEDOR_LLM") or _BASE["llm"]["proveedor_por_defecto"]

# NO ADIVINES ESTE ID. Los nombres de modelo cambian y una llave no siempre tiene
# acceso a todos. Mira cuáles puede usar la tuya:
#     python -m models.llm_rag.citizen_agent --modelos
# y si el que trae el YAML no aparece en esa lista, cámbialo en el .env.
MODELO_GEMINI = os.getenv("MODELO_GEMINI") or _BASE["llm"]["modelo_gemini"]
MODELO_CLAUDE = os.getenv("MODELO_CLAUDE") or _BASE["llm"]["modelo_claude"]

# ---------------------------------------------------------------------------
# Rutas — todas derivadas de la raíz del repo
# ---------------------------------------------------------------------------
# Los CSV generados viven en data/processed/, no junto al código: así el pipeline
# los reconstruye sin tocar nada bajo src/, y el bind mount de Docker los
# persiste entre rebuilds.
DIR_DATOS      = os.path.join(_RAIZ, "data", "processed")
OUT_PANEL      = os.path.join(DIR_DATOS, "panel_semanal.csv")          # M1 (series)
OUT_MUNICIPIOS = os.path.join(DIR_DATOS, "municipios.csv")             # M1 (por municipio)
OUT_RIESGO     = os.path.join(DIR_DATOS, "riesgo_por_territorio.csv")  # M2
OUT_BACKTEST   = os.path.join(DIR_DATOS, "backtest.csv")               # M2 (validación)
OUT_CAPACIDAD  = os.path.join(DIR_DATOS, "capacidad_por_municipio.csv")  # M3
OUT_PRIORIDADES = os.path.join(DIR_DATOS, "prioridades.csv")           # M4

# El modelo entrenado del M2, serializado JUNTO al código que lo produce
# (models/predictive/). Entrenar (src/train.py) lo ESCRIBE; predecir
# (src/inference.py) lo LEE, en vez de reentrenar en cada corrida — que es lo que
# hacía antes, y hacía imposible saber qué modelo produjo un CSV. El .json de al
# lado es su ficha: hasta qué semana vio datos, con qué rasgos, qué AUC sacó, y
# con qué versión de sklearn se serializó (un .joblib no se lee con una versión
# mayor distinta a la que lo escribió).
DIR_MODELOS     = os.path.join(_RAIZ, "models", "predictive")
OUT_MODELO      = os.path.join(DIR_MODELOS, "modelo_ar.joblib")
OUT_MODELO_META = os.path.join(DIR_MODELOS, "modelo_ar.json")

# La política de acceso del LLM (security_policy.json). Es declarativa: la lee
# quien audita el sistema, no el runtime — quien de verdad impide que el modelo
# toque un dato es que solo tenga herramientas, no los CSV.
POLITICA_SEGURIDAD = os.path.join(_AQUI, "security_policy.json")


def politica_seguridad() -> dict:
    with open(POLITICA_SEGURIDAD, encoding="utf-8") as f:
        return json.load(f)
