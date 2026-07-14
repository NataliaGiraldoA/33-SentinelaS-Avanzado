# Conclusiones — hallazgos, límites, próximos pasos

## Lo que encontramos

1. El modelo que terminamos usando le gana a Prophet por bastante: sobre las
   mismas 461 predicciones, el nuestro saca AUC 0.940 y Prophet 0.748 (incluso
   pierde contra una regla simple de persistencia, que saca 0.827). Prophet no
   usa los casos recientes para predecir, y a 4 semanas de horizonte esos
   casos recientes son justo lo que más importa. Más detalle en
   [validación_guide.md](validación_guide.md).
2. Lo que más cambió los resultados no fue el modelo, sino los datos: el 87%
   del panel del Valle no existía como filas explícitas (semanas sin casos que
   la fuente simplemente no registra). Corregir eso tuvo más impacto que
   cualquier ajuste que le hicimos al modelo.
3. Riesgo y capacidad son cosas distintas, y priorizar por una u otra da
   resultados diferentes: con `brecha = riesgo × (1 − capacidad)`, Candelaria
   (96.000 hab.) queda antes que Cali (2,3 millones); si se prioriza por
   población expuesta es al revés. Por eso mostramos las dos formas de
   ordenar en vez de elegir una.
4. Que el chat no tenga los datos directamente, solo herramientas para
   consultarlos, nos pareció más seguro que ponerle los CSV en el mensaje: así
   evitamos que invente una cifra de salud pública que suene creíble pero sea
   falsa.

## Límites — importante antes de mostrar esto como algo "en vivo"

- Los datos que encontramos no pasan de la semana 52 de 2022 (el portal
  actualizó el dataset en mayo de 2026, pero su contenido sigue sin llegar
  más lejos). El sistema pronostica las 4 semanas siguientes a ese último
  dato, no la semana que viene desde hoy. Lo que sí podemos decir con
  confianza: validado sobre 16 años de datos, el modelo detecta el 71% de los
  brotes con 4 semanas de anticipación y con 66% de precisión — y funcionaría
  igual con datos actuales si el portal los publicara.
- Solo cubrimos Valle del Cauca. El modelo en sí no tendría problema en
  escalar a otros departamentos, pero descargar y procesar más municipios
  toma más tiempo.
- Cali y Buenaventura no tienen datos de cobertura de vacunación porque, al
  ser Distritos, reportan aparte del resto del departamento. En vez de
  inventarles un valor, redistribuimos el peso de ese componente entre los
  demás y lo marcamos como dato incompleto.
- En 7 municipios el porcentaje de gente sin seguro médico salía negativo
  (por ejemplo, El Dovio: −36.8%), porque la fuente cuenta a la gente donde
  trabaja, no donde vive. Lo recortamos a un rango de 0 a 100.
- La distancia al hospital la calculamos en línea recta, no por carretera,
  así que subestima el aislamiento real de municipios como Buenaventura.
- El canal endémico lo calculamos con todo el histórico, incluyendo años con
  epidemias grandes. La OPS recomienda excluir esos años para no inflar el
  umbral de "normal", pero no llegamos a implementarlo.

## Qué nos falta hacer

- Excluir los años con epidemias grandes del cálculo del canal endémico.
- Cambiar la distancia en línea recta por distancia real por carretera.
- Evaluar qué tan caro sería correr esto a nivel nacional en vez de solo
  Valle del Cauca.
- Dejar la re-descarga de datos automatizada
  (`.github/workflows/data-update-cron.yml`) para enterarnos apenas el
  portal publique semanas más recientes.
