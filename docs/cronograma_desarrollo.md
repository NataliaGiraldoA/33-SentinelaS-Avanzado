# Cronograma de desarrollo

> Fecha de inicio del proyecto: **10 de junio de 2026**.

## Fases

| # | Fase | Inicio | Fin | Qué se hizo |
|---|---|---|---|---|
| 0 | Planteamiento del problema | 2026-06-10 | 2026-06-16 | Definimos qué queríamos resolver y revisamos qué datos había disponibles en datos.gov.co. De los datasets que pensábamos usar al principio, varios no servían (algunos no cargaban, otros no tenían la columna de municipio), así que tocó buscar reemplazos. |
| 1 | Ingesta de datos (Módulo 1) | 2026-06-17 | 2026-06-23 | Descargamos y limpiamos los datos de vigilancia epidemiológica. El problema más grande acá: el dataset no registra las semanas sin casos, entonces tocó reconstruirlas a mano para que el modelo no aprendiera mal. |
| 2 | Modelo de riesgo (Módulo 2) | 2026-06-24 | 2026-07-01 | La parte más larga del proyecto. Probamos varias formas de predecir brotes (incluyendo Prophet, que era la idea inicial) y terminamos cambiando de enfoque porque un modelo más simple funcionaba mejor. Esto significó rehacer el entrenamiento y volver a validar todo. |
| 3 | Capacidad y priorización (Módulos 3 y 4) | 2026-07-02 | 2026-07-06 | Armamos un índice de qué tan preparado está cada municipio (camas, ambulancias, vacunación, etc.) y lo cruzamos con el riesgo para armar el ranking de a dónde intervenir primero. |
| 4 | Chat (Módulo 5) | 2026-07-07 | 2026-07-09 | El asistente que responde preguntas sobre los datos. Cuidamos que no inventara cifras: solo puede contestar con lo que encuentra en los archivos. |
| 5 | Tablero web (Módulo 6) | 2026-07-10 | 2026-07-11 | La página con el mapa, las gráficas y el chat integrado. |
| 6 | Pruebas y Docker | 2026-07-12 | 2026-07-12 | Escribimos las comprobaciones automáticas del sistema y dejamos todo empaquetado en Docker para que se pueda correr sin instalar nada a mano. |
| 7 | Orden del repositorio | 2026-07-13 | 2026-07-13 | Reorganizamos las carpetas del proyecto (documentación, pruebas, notebooks, etc.) siguiendo la estructura pedida. |
| 8 | Revisión final | 2026-07-14 | 2026-07-17 | Pendiente: que alguien fuera del equipo revise los resultados y armar la presentación. |

```mermaid
gantt
    dateFormat  YYYY-MM-DD
    title Cronograma de desarrollo — SentinelaS
    section Datos
    Planteamiento del problema              :done, f0, 2026-06-10, 7d
    Ingesta de datos                        :done, f1, 2026-06-17, 7d
    section Modelo
    Modelo de riesgo                        :done, f2, 2026-06-24, 8d
    Capacidad y priorización                :done, f3, 2026-07-02, 5d
    section Producto
    Chat                                    :done, f4, 2026-07-07, 3d
    Tablero web                             :done, f5, 2026-07-10, 2d
    section Entrega
    Pruebas y Docker                        :done, f6, 2026-07-12, 1d
    Orden del repositorio                   :active, f7, 2026-07-13, 1d
    Revisión final                          :f8, 2026-07-14, 4d
```

## Por qué el Módulo 2 tomó el doble de tiempo que los demás

Fue la única parte donde tuvimos que devolvernos. Empezamos con Prophet (una
herramienta hecha para pronosticar series de tiempo), pero al comparar los
resultados contra algo mucho más simple, lo simple ganaba. Cambiar de enfoque,
reentrenar y volver a validar todo tomó más tiempo que construir el resto de
los módulos juntos.

## Qué falta (fase 8, en curso)

- Que alguien que no trabajó en el proyecto revise los resultados y nos diga
  si algo no cuadra.
- Terminar la presentación (`RECURSOS/`, ya están los espacios listos para
  poner los archivos).
- Ajustar lo que salga de esa revisión antes de entregar.
