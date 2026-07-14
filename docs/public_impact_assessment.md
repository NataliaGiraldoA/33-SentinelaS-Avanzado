# Evaluación de impacto público, ética y sesgos

## A quién afecta este sistema

Directamente, a funcionarios de salud pública que usarían el tablero para
decidir dónde reforzar diagnóstico, capacidad hospitalaria o campañas de
vacunación. Indirectamente, a la población de los municipios que quedan mejor
o peor priorizados según qué ranking se use (equidad o impacto — ver abajo).

## Decisiones que dejamos que no tome el sistema

El Módulo 4 calcula dos formas de ordenar los municipios: por `brecha`
(prioriza al más desamparado, sin importar cuánta gente vive ahí) y por
`poblacion_expuesta` (prioriza minimizar el total de gente afectada). El
sistema muestra las dos en vez de elegir una, porque nos pareció que elegir
una sola sería tomar una decisión de política pública y presentarla como si
fuera un resultado técnico. Con la métrica de equidad, Candelaria (96.000
hab.) queda antes que Cali (2,3 millones); con la de impacto es al revés.

## El Módulo 3 (capacidad) es un índice, no algo medido objetivamente

Los pesos que usamos (`config.PESOS_CAPACIDAD`) son una decisión nuestra, no
un resultado que se pueda validar contra la realidad — no existe un dato de
"qué tan bien respondió este municipio a un brote pasado" contra el cual
comparar. Los dejamos visibles en el código, en vez de escondidos, para que
cualquiera los pueda revisar y discutir si no está de acuerdo.

## Sesgos en los datos que encontramos

- Cali y Buenaventura no tienen datos de cobertura de vacunación porque, al
  ser Distritos, reportan aparte del resto del departamento. No les
  inventamos un valor (como la mediana del departamento): redistribuimos el
  peso de ese componente entre los demás y lo marcamos como
  `datos_incompletos=True`, visible en el CSV y en el tablero.
- En 7 municipios el porcentaje de gente sin seguro médico salía negativo,
  porque la fuente cuenta afiliados por lugar de trabajo, no de residencia.
  Lo recortamos a un rango de 0 a 100 en vez de dejarlo pasar así.
- El sistema solo cubre Valle del Cauca — no debería presentarse como si
  cubriera todo el país.
- Los datos no pasan de 2022. Presentar esto como una predicción en tiempo
  real sería engañoso (más detalle en [conclusiones.md](conclusiones.md)).

## Accesibilidad del tablero (Módulo 6)

El semáforo verde/amarillo/rojo es justo el tipo de cosa que un daltónico no
puede distinguir bien. Lo revisamos con un verificador de paleta pensado para
daltonismo: los tres colores pasan la prueba de distinguibilidad, pero el
amarillo tiene poco contraste sobre fondo claro (casi invisible). Por eso cada
nivel siempre se muestra con color + una forma (▲ ● ▪) + la palabra en texto,
para que se entienda igual aunque no se distingan los colores o se imprima en
blanco y negro.

## Módulo 5 — por qué el chat no recibe los datos crudos

Lo más fácil hubiera sido meter los CSV directamente en el mensaje que recibe
el modelo de lenguaje. No lo hicimos porque un modelo con datos en el
contexto puede "completar" cifras que no le dieron, y una cifra de salud
pública inventada pero creíble es más peligrosa que un error obvio, porque
nadie la nota. En vez de eso, el chat solo tiene funciones para consultar los
CSV: si el dato no existe, la función responde que no hay datos y el modelo
lo dice tal cual. Además, cada respuesta muestra qué se consultó, para que se
pueda revisar de dónde salió cada número.

## Manejo de los datos

En `config/security_policy.json` dejamos anotadas las reglas que seguimos
para el manejo de datos. Los datasets que usamos vienen agregados por
municipio y semana; ninguno trae información que identifique a una persona.
