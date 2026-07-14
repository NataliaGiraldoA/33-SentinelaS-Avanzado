# Planteamiento del problema

## ¿Qué pregunta responde el sistema?

Para cada municipio y cada enfermedad transmisible: ¿qué tan probable es que
los casos suban por encima de lo normal para esa época del año (lo que
llamamos el canal endémico) en las próximas 4 semanas? Y si el riesgo es alto,
¿el municipio tiene con qué responder (camas, ambulancias, vacunación)?

## ¿Por qué nos pareció un problema real?

Los sistemas de vigilancia epidemiológica en Colombia (SIVIGILA) publican los
casos que ya pasaron, no anticipan lo que viene. Alguien que tiene que decidir
dónde intervenir necesita saberlo con algunas semanas de anticipación, y eso
depende de dos cosas distintas: qué tan probable es el brote, y qué tan
preparado está el municipio para responder. Un municipio con riesgo alto pero
buen hospital necesita menos ayuda externa que uno con el mismo riesgo y sin
camas ni ambulancias — por eso el sistema mira las dos cosas por separado.

## Qué alcance tiene esta versión

- **Zona geográfica**: solo Valle del Cauca (42 municipios). El sistema se
  podría correr para otros departamentos cambiando una línea de configuración
  (`config.SCOPE_DEPARTAMENTOS`), pero descargar y procesar más municipios
  toma más tiempo, así que empezamos acotado.
- **Tiempo**: los datos públicos que encontramos llegan hasta la semana 52 de
  2022 (el porqué está explicado en [conclusiones.md](conclusiones.md)). El
  sistema pronostica 4 semanas a partir del último dato que hay, no desde hoy.
- **Enfermedades**: 17 enfermedades transmisibles que pueden causar brotes
  (transmitidas por mosquitos, por vía respiratoria, por agua). Dejamos por
  fuera a propósito las que no son transmisibles (violencia, intoxicaciones,
  cáncer, mortalidad materna...), porque esas no tienen sentido de "brote".

## Qué NO hace el sistema

- No reemplaza el criterio de un epidemiólogo ni un diagnóstico clínico: sirve
  para priorizar dónde mirar primero, no para diagnosticar.
- No decide si es mejor priorizar por equidad o por impacto (Módulo 4):
  calcula las dos formas de ordenar los municipios y muestra ambas, porque
  decidir cuál usar nos pareció una decisión que no le corresponde a un modelo.
- No inventa datos que no tiene: si le preguntan al chat (Módulo 5) algo que
  no está en los archivos, el sistema está pensado para que responda que no
  lo sabe, en vez de inventar un número.

Más detalle sobre cómo construimos la solución en
[marco_metodologico.md](marco_metodologico.md), y sobre a quién afecta y qué
sesgos le encontramos en [public_impact_assessment.md](public_impact_assessment.md).
