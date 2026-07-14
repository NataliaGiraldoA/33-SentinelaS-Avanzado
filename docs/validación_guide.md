# Guía de validación

Esta guía es para que alguien fuera del equipo pueda comprobar por su cuenta
que los resultados que reportamos son reales, sin tener que confiar en
nuestra palabra.

## 1. Las 17 comprobaciones automáticas (~6 segundos)

```bash
python -m src.verificar
```

Termina con error si algo falla. Revisa dependencias, el `.env`, la conexión
al portal, que los datos estén generados, cinco casos de regresión (bugs
reales que ya nos pasaron una vez y no queremos que vuelvan), que el modelo
sea coherente, una llamada real al chat y los endpoints del tablero.

| comprobación | qué bug real representa |
|---|---|
| Los ceros implícitos se rellenaron | el 87% del panel no existía |
| Cali existe y tiene camas | Cali salía con 0 camas (el REPS mete Distritos en la columna de departamento) |
| CALI ≠ CALIMA | el chat, buscando por subcadena, devolvía Calima (11 camas) al preguntar por Cali (5.876 camas) |
| Sin fantasmas de Zika/Chikungunya | alertas ROJAS de enfermedades con 4 años en cero casos |
| El JSON de la API es válido | el `NaN` de pandas no es JSON válido: pasa en Python, revienta en el navegador |
| No inventa datos que no tiene | le pregunta por un municipio fuera de alcance y verifica que no se invente una cifra |

## 2. Por qué usamos este modelo y no otro

```bash
python -m src.run_pipeline --comparar
```

Este comando compara 5 formas de predecir sobre las mismas series, los mismos
orígenes y el mismo umbral (461 predicciones, tasa base 17.4%):

| predictor | AUC | Brier |
|---|---|---|
| modelo_ar (el que usamos) | 0.940 | 0.061 |
| persistencia | 0.827 | 0.087 |
| prophet | 0.748 | 0.238 |
| climatología | 0.665 | 0.147 |
| azar | 0.528 | 0.304 |

No es una afirmación nuestra: corriendo ese comando cualquiera puede
reproducir esta misma tabla.

## 3. La validación temporal completa

Se recalcula al correr el Módulo 2 (`--todo` o `--solo-m2`, sin `--sin-validar`)
sobre 23.467 semanas que el modelo nunca vio en entrenamiento:

| métrica | valor | referencia |
|---|---|---|
| AUC | 0.954 | 0.5 = azar |
| Brier | 0.0280 | tasa base constante: 0.0589 |
| Precisión en ROJO | 65.8% | de las alertas rojas, cuántas fueron brote real |
| Cobertura en ROJO | 70.8% | de los brotes reales, cuántos se alertaron |

Calibración, sin ningún ajuste posterior: cuando el modelo predijo 15-30% de
riesgo, en la realidad ocurrió brote el 20.1% de las veces; predicho 30-50% →
real 40.8%; predicho más de 50% → real 80.8%. Se puede reproducir esta tabla
completa corriendo el pipeline con `--todo`.

## 4. Verificar las fuentes de datos

```bash
python -m src.run_pipeline --describe   # columnas y volumen reales de cada dataset
python -m src.run_pipeline --eventos    # eventos reales del portal vs. los de config.py
```

Corre ambos antes de confiar en cualquier ID de `config.DATASETS` — el portal
cambia, y un ID que servía puede dejar de estar disponible.

## 5. Qué NO se puede validar todavía

- El Módulo 3 (capacidad) es un índice con pesos declarados, no un modelo: no
  hay verdad de campo contra la cual medirlo (ver
  [public_impact_assessment.md](public_impact_assessment.md)).
- No hay datos posteriores a 2022 para validar contra un brote reciente y real
  del Valle del Cauca — ver [conclusiones.md](conclusiones.md).

## 6. Reproducir todo desde cero

```bash
git clone <este repo>
cp .env.ejemplo .env        # opcional, solo para el chat del Módulo 5
docker compose up --build   # ~5 min la primera vez -> http://localhost:5000
docker compose exec sentinelas python -m src.verificar
```
