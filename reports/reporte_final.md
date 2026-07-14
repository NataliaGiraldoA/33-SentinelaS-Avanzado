# Reporte final — SentinelaS

> Versión Markdown (fuente de verdad, editable). Para la entrega, exportar a
> PDF (p. ej. `pandoc reports/reporte_final.md -o reports/reporte_final.pdf`)
> junto con las figuras generadas en `reports/figures/`.

## Resumen ejecutivo

SentinelaS estima, para cada municipio del Valle del Cauca y cada una de 17
enfermedades transmisibles, la probabilidad de que los casos superen el canal
endémico en las próximas 4 semanas, cruza ese riesgo con la capacidad de
respuesta sanitaria del territorio, y prioriza dónde intervenir primero. Todo
sobre datos reales de datos.gov.co.

## Resultados de validación (16 años, 23.467 semanas fuera de muestra)

| métrica | valor |
|---|---|
| AUC | 0.954 |
| Brier | 0.0280 (tasa base constante: 0.0589) |
| Precisión en ROJO | 65.8% |
| Cobertura en ROJO | 70.8% |

El motor actual (clasificador autorregresivo) supera a Prophet —el motor
original— por un margen amplio (AUC 0.940 vs. 0.748 en la comparación directa
sobre 461 predicciones), y Prophet a su vez pierde contra una regla de
persistencia de tres líneas. El detalle completo, con la metodología de
comparación, está en [docs/validación_guide.md](../docs/validación_guide.md).

## Hallazgo de política pública: equidad vs. impacto

El Módulo 4 calcula dos rankings de priorización — por brecha (equidad
territorial) y por población expuesta (impacto poblacional) — y **no elige
uno por el usuario**. Con el criterio de equidad, Candelaria (96.000
habitantes) prioriza antes que Cali (2,3 millones); con impacto poblacional es
al revés. Cuál usar es una decisión de política de salud pública, y el sistema
la deja explícita en vez de esconderla dentro de un solo número.

## Figuras

Ver `reports/figures/` — generadas desde los notebooks en `notebooks/`
(`03_analisis_descriptivo.ipynb`, `04_modelo_predictivo.ipynb` y
`05_reportes_automaticos.ipynb`):

- `distribuciones.png` — distribución del índice de capacidad por municipio
- `correlaciones.png` — correlación entre los componentes del índice de capacidad
- `matriz_confusion.png` — matriz de confusión del Módulo 2 en el corte ROJO

## Límites que un jurado debería conocer

Los datos públicos disponibles no pasan de la semana 52 de 2022 (el portal
republica el dataset pero no agrega semanas nuevas). El sistema pronostica 4
semanas desde el último dato disponible, no desde el presente. Ver
[docs/conclusiones.md](../docs/conclusiones.md) para el detalle completo de
límites y próximos pasos.
