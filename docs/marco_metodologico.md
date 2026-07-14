# Marco metodológico — CRISP-ML

Seguimos las fases de CRISP-ML(Q), aplicadas a un pipeline de 4 módulos de
análisis (M1 a M4) más una capa de chat (M5) y el tablero (M6).

## 1. Comprensión del problema

Ver [planteamiento_problema.md](planteamiento_problema.md). Como métrica de
éxito usamos el AUC y la calibración del Módulo 2 medidos con validación
temporal (nunca aleatoria), y en particular qué tan bien acierta el nivel
ROJO del semáforo, porque es el que de verdad llevaría a una decisión ("¿le
mandamos apoyo a este municipio o no?").

## 2. Datos (Módulo 1 — `src/data_pipeline/`)

- Usamos 6 datasets de datos.gov.co. Los verificamos contra la API real, no
  solo contra lo que decía la documentación del portal — de 10 datasets que
  pensábamos usar al principio, 4 no servían (ver
  [fuentes_datos.md](fuentes_datos.md)).
- Normalizamos todo contra DIVIPOLA (el código oficial de municipio) para
  poder cruzar vigilancia epidemiológica, capacidad hospitalaria, vacunación
  y calidad del agua por el mismo identificador.
- El ajuste más importante que hicimos: SIVIGILA no publica una fila cuando
  un municipio tuvo 0 casos en una semana, esa semana simplemente no aparece
  en los datos. Si no reconstruíamos esas semanas en cero, el 87% del panel
  real no existía, y el modelo terminaba aprendiendo que "lo normal" era el
  nivel de las semanas en que sí hubo casos.

## 3. Modelado (Módulo 2 — `models/predictive/`)

- El modelo es un `HistGradientBoostingClassifier` de scikit-learn, entrenado
  con variables por serie (municipio + enfermedad): casos recientes, exceso
  sobre el canal endémico, escala de la serie, semana del año.
- El canal endémico es el percentil 75 histórico de casos para esa semana del
  año (así lo recomienda la OPS), calculado solo con años anteriores al que
  se está prediciendo, nunca con datos del futuro.
- No asumimos que este modelo era el mejor: lo comparamos contra Prophet,
  contra una regla simple de persistencia, contra climatología y contra azar,
  sobre las mismas 461 predicciones. Prophet, que era nuestra idea original,
  perdió incluso contra la regla simple (AUC 0.748 contra 0.827) porque no
  usa los casos recientes para predecir. El modelo que terminamos usando
  saca 0.940 en esa misma comparación. El detalle está en
  [validación_guide.md](validación_guide.md).

## 4. Evaluación (validación temporal del Módulo 2)

- Entrenamos con el pasado y evaluamos sobre semanas que el modelo nunca vio
  (23.467 semanas). El corte entre entrenamiento y prueba es por fecha, no
  aleatorio, para que el modelo no "vea" el futuro por accidente. Un error de
  este tipo se nos coló una vez durante el desarrollo y quedó documentado en
  el código para no repetirlo.
- Medimos AUC, Brier score y calibración (si el modelo dice 30% de riesgo,
  ¿realmente ocurre un brote el 30% de las veces?), no solo qué tan bien
  ordena los casos.

## 5. Módulo 3 — Capacidad: es un índice, no un modelo

A diferencia del Módulo 2, acá no hay forma de comprobar si el resultado es
correcto (no existe un registro de "qué tan bien respondió este municipio a
un brote pasado"). Por eso el Módulo 3 no es un modelo entrenado: es un
índice compuesto con pesos que decidimos nosotros y que están a la vista en
`config.PESOS_CAPACIDAD`, para que se puedan revisar y discutir.

## 6. Módulo 4 — Estrategia: una decisión que no es técnica

Calculamos `brecha = riesgo × (1 − capacidad)`, que prioriza a los municipios
más desamparados. También calculamos un segundo orden por `población_expuesta`,
que prioriza según cuánta gente hay en riesgo. Los dos son válidos y no
siempre coinciden, así que el sistema muestra los dos en vez de elegir uno
por su cuenta.

## 7. Chat y tablero (Módulos 5 y 6, `deployments/`)

- El Módulo 5 no le pasa los datos al modelo de lenguaje en el mensaje: le da
  funciones para consultarlos. Así evitamos que invente una cifra que suene
  creíble pero sea falsa. Funciona con Gemini o con Claude.
- El Módulo 6 (Flask + JinjaX) solo muestra los CSV que ya calcularon los
  otros módulos, no recalcula nada al momento de mostrar la página.
- Para correrlo usamos Docker Compose (`deployments/docker/`). También
  dejamos unos manifiestos de Kubernetes (`deployments/kubernetes/`) como
  referencia, por si en algún momento hace falta escalar el tablero.
