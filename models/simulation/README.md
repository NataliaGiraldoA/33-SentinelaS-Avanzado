# models/simulation/

Sin modelos de simulación todavía. El sistema actual es descriptivo/predictivo
(Módulos 2 y 3), no genera escenarios sociodemográficos hipotéticos (por
ejemplo, "¿qué pasaría si la cobertura de vacunación subiera 10 puntos?").

Un candidato natural para esta carpeta: simular el efecto de mover capacidad
instalada (camas, ambulancias) entre municipios sobre el índice del Módulo 3 y,
en consecuencia, sobre la `brecha` del Módulo 4 — reutilizando
`config.PESOS_CAPACIDAD` y `estrategia/modulo4_estrategia.py` tal cual, sin
tocar su lógica de producción.
