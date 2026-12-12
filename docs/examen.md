# Examen final C-MAPSS

En las dos fases de este programa, las predicciones se generaron y guardaron antes de leer las respuestas para puntuar. La mezcla tiene peso fijo 50/50 y no tiene intervalo propio.

Son datos simulados por la NASA. En el test solo cuenta el último ciclo de cada motor. Las cifras no son comparables 1:1 con la CV, que evalúa todos los ciclos y recorta la RUL a 125. Las referencias de CV son medias entre folds, tomadas de reports/survival.json y reports/lgbm.json.

## En pocas palabras

Diferencias por motor frente a LightGBM, con la RUL sin recortar (tabla principal):

- **FD001, Red frente a LightGBM** — error medio: sin diferencia concluyente; errores grandes: gana LightGBM.
- **FD001, Mezcla frente a LightGBM** — error medio: sin diferencia concluyente; errores grandes: sin diferencia concluyente.
- **FD004, Red frente a LightGBM** — error medio: gana LightGBM; errores grandes: sin diferencia concluyente.
- **FD004, Mezcla frente a LightGBM** — error medio: sin diferencia concluyente; errores grandes: sin diferencia concluyente.

Ningún modelo se cambió después de ver estas cifras.

## Tabla principal: RUL sin recortar

| Subconjunto | Motores | Modelo | RMSE | MAE | Sesgo | PHM08 suma | Peor aviso tardío | CV RMSE | CV MAE |
|---|---|---|---|---|---|---|---|---|---|
| FD001 | 100 | Red | 16,02 | 11,81 | 4,55 | 613,11 | 48,00 | 13,56 | 8,00 |
| FD001 | 100 | LightGBM | 13,52 | 10,44 | 2,58 | 267,30 | 33,99 | 12,94 | 8,57 |
| FD001 | 100 | Mezcla | 14,15 | 10,81 | 3,56 | 348,68 | 40,99 | — | — |
| FD004 | 248 | Red | 26,43 | 19,20 | -4,61 | 5.301,54 | 67,84 | 14,72 | 7,75 |
| FD004 | 248 | LightGBM | 25,84 | 17,87 | -6,96 | 4.465,67 | 51,80 | 14,28 | 8,21 |
| FD004 | 248 | Mezcla | 25,82 | 18,27 | -5,79 | 4.376,88 | 52,40 | — | — |

Sesgo = predicción − respuesta. Peor aviso tardío = máximo error positivo (0 si ninguno).

| Subconjunto | Diferencia frente a LightGBM | Error | Media [IC95] |
|---|---|---|---|
| FD001 | Red − LightGBM | absoluto | 1,37 [-0,19; 2,96] |
| FD001 | Red − LightGBM | cuadrático | 73,85 [10,71; 141,54] |
| FD001 | Mezcla − LightGBM | absoluto | 0,37 [-0,46; 1,22] |
| FD001 | Mezcla − LightGBM | cuadrático | 17,53 [-10,75; 47,34] |
| FD004 | Red − LightGBM | absoluto | 1,33 [0,42; 2,28] |
| FD004 | Red − LightGBM | cuadrático | 30,44 [-22,97; 86,76] |
| FD004 | Mezcla − LightGBM | absoluto | 0,40 [-0,07; 0,89] |
| FD004 | Mezcla − LightGBM | cuadrático | -1,30 [-26,62; 25,01] |

IC95 percentil: bootstrap emparejado por motor, 10.000 réplicas, semilla 42. Negativo favorece al primer modelo. No recoge la variación de volver a entrenar ni corrige comparaciones múltiples.

## Tabla secundaria: RUL recortada a 125

| Subconjunto | Motores | Modelo | RMSE | MAE | Sesgo | PHM08 suma | Peor aviso tardío | CV RMSE | CV MAE |
|---|---|---|---|---|---|---|---|---|---|
| FD001 | 100 | Red | 15,47 | 10,74 | 5,62 | 596,69 | 48,00 | 13,56 | 8,00 |
| FD001 | 100 | LightGBM | 12,38 | 9,37 | 3,65 | 240,77 | 33,99 | 12,94 | 8,57 |
| FD001 | 100 | Mezcla | 13,30 | 9,74 | 4,63 | 328,01 | 40,99 | — | — |
| FD004 | 248 | Red | 16,77 | 10,50 | 4,08 | 2.739,10 | 67,84 | 14,72 | 7,75 |
| FD004 | 248 | LightGBM | 14,52 | 9,17 | 1,73 | 1.246,37 | 51,80 | 14,28 | 8,21 |
| FD004 | 248 | Mezcla | 15,15 | 9,57 | 2,90 | 1.550,02 | 52,40 | — | — |

Sesgo = predicción − respuesta. Peor aviso tardío = máximo error positivo (0 si ninguno).

| Subconjunto | Diferencia frente a LightGBM | Error | Media [IC95] |
|---|---|---|---|
| FD001 | Red − LightGBM | absoluto | 1,37 [-0,19; 2,96] |
| FD001 | Red − LightGBM | cuadrático | 86,06 [24,95; 152,57] |
| FD001 | Mezcla − LightGBM | absoluto | 0,37 [-0,46; 1,22] |
| FD001 | Mezcla − LightGBM | cuadrático | 23,64 [-3,07; 52,40] |
| FD004 | Red − LightGBM | absoluto | 1,33 [0,42; 2,28] |
| FD004 | Red − LightGBM | cuadrático | 70,66 [26,77; 120,10] |
| FD004 | Mezcla − LightGBM | absoluto | 0,40 [-0,07; 0,89] |
| FD004 | Mezcla − LightGBM | cuadrático | 18,82 [-1,10; 40,83] |

IC95 percentil: bootstrap emparejado por motor, 10.000 réplicas, semilla 42. Negativo favorece al primer modelo. No recoge la variación de volver a entrenar ni corrige comparaciones múltiples.

## Riesgo a 30 ciclos

Etiqueta: RUL sin recortar ≤ 30.

| Subconjunto | Positivos | Modelo | Brier | Log-loss |
|---|---|---|---|---|
| FD001 | 25 | Red | 0,0238 | 0,0737 |
| FD001 | 25 | LightGBM | 0,0219 | 0,0672 |
| FD004 | 53 | Red | 0,0306 | 0,1010 |
| FD004 | 53 | LightGBM | 0,0320 | 0,1046 |

## Intervalos P10–P90

Los intervalos están limitados a 125 ciclos. Se evalúan contra RUL recortada a 125; el techo puede aumentar la cobertura. No garantizan cobertura para cada motor ni para motores fuera de esta simulación.

| Subconjunto | Modelo | Cobertura (%) | Ancho medio |
|---|---|---|---|
| FD001 | Red | 87,00 | 32,41 |
| FD001 | LightGBM | 87,00 | 29,37 |
| FD004 | Red | 84,68 | 30,22 |
| FD004 | LightGBM | 79,03 | 28,61 |

## Congelación

Código de partida: commit `e8a9793b153ff952affe225b9cf69eea508ed8da`. El programa y las predicciones se guardaron y publicaron juntos en el commit `0f3e55b` antes de puntuar.
Fecha UTC: 2026-12-12T14:03:34.663221+00:00. SHA256:

- `predicciones_FD001.csv`: `4fd492b3e6e2ec3ec374817da7878a465e8eac82e24b18fe9c2c72627e669bfa`
- `test_FD001.txt`: `3cda7109ce17bafb5443f2ac926cfcf88154b941b8c4cf95eb55d1ddd6f52851`
- `predicciones_FD004.csv`: `98a1a6b3891d2bfb7bd5a01e2dea657aad328c8633cff4c5bf9b580a90ab332f`
- `test_FD004.txt`: `1dc675fff0624bac10786927c6715b37d1297657137400d2b1a3138d777a3ba5`

Versiones: numpy 2.5.5, pandas 3.1.2, lightgbm 4.7.0, torch 2.15.0+cpu.

Incidencia del procedimiento: Hasta esta preparación, tests/test_load.py comprobaba el formato de los archivos de respuestas (RUL_FD00x: número de líneas y coherencia con el test). Esas pruebas nunca calcularon métricas de modelos ni intervinieron en entrenamiento o selección. Antes del examen se sustituyeron por archivos sintéticos.
