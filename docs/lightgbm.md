# LightGBM frente a Ridge

Documento generado por `python -m vigia.run_lgbm`. No editar a mano.

> **Cifras de validación cruzada.** El test oficial se usó una sola vez, al final ([`examen.md`](examen.md)). Todos los números de aquí salen de validación cruzada con los motores de entrenamiento, con los mismos folds que [`baselines.md`](baselines.md). Los datos son simulaciones de la NASA.

## Resumen

- **FD001**: MAE de 8,6 ciclos frente a 12,7 de Ridge. Por motor, la diferencia es -4,2 [-4,8; -3,7] (IC95). Mejora.
- **FD004**: MAE de 8,2 ciclos frente a 13,2 de Ridge. Por motor, la diferencia es -5,1 [-5,5; -4,7] (IC95). Mejora.
- **Aviso tardío con 0-29 ciclos reales por delante**: +0,8 en FD001 (Ridge, +4,1); +1,4 en FD004 (Ridge, +8,8).
- **Aviso tardío con 30-59 ciclos reales por delante**: +4,3 en FD001 (Ridge, +17,4); +6,2 en FD004 (Ridge, +20,2).
- El aviso tardío se reduce, pero **no desaparece**: sigue habiendo un sesgo positivo en todos los tramos por debajo de 90.
- **No gana en todo**: es peor que Ridge en el tramo 60-89 de FD004.
- El intervalo P10-P90 de LightGBM sin corregir se queda corto (cobertura de 63 % en FD001 y 75 % en FD004, cuando debería rondar el 80 %). Calibrado sube a 83 % en FD001 y 83 % en FD004, aunque no por igual en todos los tramos.

## Resultados

Media ± desviación típica entre 5 folds. Cuanto más cerca de 0, mejor.

| Subconjunto | Modelo | MAE | RMSE | NASA (media por fila) | Sesgo | MAE medio por motor |
|---|---|---|---|---|---|---|
| FD001 | Ridge | 12,7 ± 0,5 | 16,2 ± 0,5 | 4,4 ± 0,5 | 0,0 ± 2,6 | 13,1 ± 0,5 |
| FD001 | LightGBM | 8,6 ± 0,2 | 12,9 ± 0,4 | 3,3 ± 0,9 | 0,2 ± 2,2 | 8,8 ± 0,3 |
| FD004 | Ridge | 13,2 ± 1,0 | 18,0 ± 0,9 | 11,2 ± 7,2 | -0,9 ± 2,2 | 14,0 ± 1,2 |
| FD004 | LightGBM | 8,2 ± 0,9 | 14,3 ± 1,3 | 10,9 ± 11,9 | 0,6 ± 1,6 | 8,9 ± 1,1 |

La puntuación NASA mejora mucho menos que el MAE. Crece de forma exponencial y la dominan unos pocos errores grandes: el 1 % de filas con peor nota suma el 30 % en FD001 y 71 % en FD004 del total de LightGBM. Es decir, LightGBM falla menos a menudo, pero cuando falla mucho no falla menos que Ridge (su peor aviso tardío es de 67 ciclos en FD001, frente a 54 y 85 ciclos en FD004, frente a 84).

## Comparación motor a motor

En cada motor se resta el MAE de Ridge al de LightGBM; negativo = LightGBM falla menos. El intervalo del 95 % sale de sortear motores con repetición 10.000 veces. Si no incluye el 0, es difícil atribuir la diferencia al azar de qué motores han tocado.

| Subconjunto | RUL real | Ridge | LightGBM | Diferencia [IC95] | Motores en que mejora | |
|---|---|---|---|---|---|---|
| FD001 | Global | 13,1 | 8,8 | -4,2 [-4,8; -3,7] | 97 % | Mejora |
| FD001 | RUL<60 | 13,2 | 6,0 | -7,3 [-8,2; -6,4] | 97 % | Mejora |
| FD001 | 0-29 | 8,5 | 2,8 | -5,7 [-6,4; -5,0] | 97 % | Mejora |
| FD001 | 30-59 | 18,0 | 9,1 | -8,9 [-10,3; -7,5] | 90 % | Mejora |
| FD001 | 60-89 | 15,5 | 16,2 | +0,7 [-0,8; +2,0] | 37 % | Sin diferencia clara |
| FD001 | 90-125 | 11,5 | 8,0 | -3,6 [-4,4; -2,7] | 85 % | Mejora |
| FD004 | Global | 14,0 | 8,9 | -5,1 [-5,5; -4,7] | 97 % | Mejora |
| FD004 | RUL<60 | 16,7 | 7,4 | -9,3 [-10,2; -8,5] | 94 % | Mejora |
| FD004 | 0-29 | 12,1 | 3,6 | -8,4 [-9,2; -7,7] | 98 % | Mejora |
| FD004 | 30-59 | 21,4 | 11,2 | -10,3 [-11,5; -9,0] | 86 % | Mejora |
| FD004 | 60-89 | 16,7 | 19,6 | +2,8 [+1,8; +3,8] | 31 % | Empeora |
| FD004 | 90-125 | 11,5 | 6,8 | -4,7 [-5,3; -4,1] | 86 % | Mejora |

Cada motor cuenta igual, por eso las cifras globales no coinciden exactamente con el MAE por filas de la tabla anterior. El intervalo recoge la variación entre motores, pero no la de volver a entrenar con otra muestra, así que es algo optimista. Tampoco corrige por mirar varios tramos a la vez.

## ¿Avisa tarde?

Sesgo = predicha menos real. Positivo = el modelo cree que queda más de lo que queda. La última columna es el cambio de sesgo por motor con su IC95.

| Subconjunto | RUL real | Ridge | LightGBM | Cambio [IC95] |
|---|---|---|---|---|
| FD001 | 0-29 | +4,1 | +0,8 | -3,3 [-4,5; -2,1] |
| FD001 | 30-59 | +17,4 | +4,3 | -13,0 [-14,4; -11,7] |
| FD001 | 60-89 | +14,1 | +10,9 | -3,2 [-4,9; -1,5] |
| FD001 | 90-125 | -9,5 | -4,1 | +5,8 [+4,9; +6,8] |
| FD004 | 0-29 | +8,8 | +1,4 | -7,4 [-8,5; -6,3] |
| FD004 | 30-59 | +20,2 | +6,2 | -14,0 [-15,2; -12,9] |
| FD004 | 60-89 | +12,7 | +11,3 | -1,4 [-2,6; -0,2] |
| FD004 | 90-125 | -9,6 | -2,8 | +7,5 [+6,9; +8,2] |

Con menos de 60 ciclos reales, los avisos más de 30 ciclos tarde pasan del 7,0 % al 2,1 % de las filas en FD001 y del 14,8 % al 4,0 % de las filas en FD004.

Parte del sesgo que queda es inevitable al mirarlo por RUL **real**: si el modelo duda, su respuesta se va hacia valores intermedios, y en los motores gastados eso es pasarse. En la práctica solo se conoce la predicción, así que conviene mirarlo también al revés: cuando el modelo **dice** un valor, ¿cuánto se desvía de media?

| Subconjunto | Modelo | Dice 0-29 | Dice 30-59 | Dice 60-89 | Dice 90-125 |
|---|---|---|---|---|---|
| FD001 | Ridge | -0,6 | +11,8 | +7,0 | -4,5 |
| FD001 | LightGBM | -0,3 | -0,3 | -0,3 | +0,3 |
| FD004 | Ridge | 0,0 | +11,8 | +4,1 | -4,3 |
| FD004 | LightGBM | -1,9 | -2,1 | -0,8 | +1,6 |

## Intervalo P10-P90: ¿acierta el 80 %?

Cobertura = porcentaje de filas en que la RUL real cae dentro del intervalo. «Por debajo» es el fallo peligroso: quedaba menos vida que el P10. Lo ideal es 10 % por debajo y 10 % por encima.

**FD001**

| RUL real | Filas | Cobertura sin calibrar | Cobertura calibrada | Por debajo de P10 (sin → con) | Por encima de P90 (sin → con) | Ancho en ciclos (sin → con) |
|---|---|---|---|---|---|---|
| Global | 20.631 | 63 % | 83 % | 18 % → 8 % | 20 % → 8 % | 20 → 28 |
| 0-29 | 3.000 | 58 % | 84 % | 28 % → 10 % | 14 % → 7 % | 7 → 10 |
| 30-59 | 3.000 | 57 % | 79 % | 31 % → 12 % | 12 % → 8 % | 24 → 33 |
| 60-89 | 3.000 | 51 % | 72 % | 41 % → 24 % | 8 % → 4 % | 32 → 45 |
| 90-125 | 11.631 | 68 % | 87 % | 6 % → 3 % | 26 % → 10 % | 19 → 27 |

**FD004**

| RUL real | Filas | Cobertura sin calibrar | Cobertura calibrada | Por debajo de P10 (sin → con) | Por encima de P90 (sin → con) | Ancho en ciclos (sin → con) |
|---|---|---|---|---|---|---|
| Global | 61.249 | 75 % | 83 % | 14 % → 9 % | 11 % → 8 % | 22 → 25 |
| 0-29 | 7.470 | 66 % | 84 % | 26 % → 12 % | 8 % → 4 % | 16 → 20 |
| 30-59 | 7.470 | 64 % | 81 % | 29 % → 15 % | 7 % → 4 % | 34 → 41 |
| 60-89 | 7.470 | 60 % | 67 % | 32 % → 28 % | 7 % → 6 % | 39 → 46 |
| 90-125 | 38.839 | 82 % | 86 % | 5 % → 4 % | 14 % → 10 % | 17 → 19 |

**El punto débil está entre 60 y 89 ciclos reales**: aun calibrado, la cobertura es de 72 % en FD001 y 67 % en FD004, y la RUL real cae por debajo del P10 en el 24 % en FD001 y 28 % en FD004 de las filas, no en el 10 %. Ahí el modelo aún confunde motores que empiezan a gastarse con motores sanos.

**Cuidado con la cobertura global: el recorte a 125 la infla.** Cuando la RUL real es 125, basta con que el P90 llegue al techo para no fallar por arriba, y en un motor sano eso es fácil. Esas filas pesan mucho en la media. Separándolas, la cobertura calibrada queda así:

| Subconjunto | Filas con RUL real = 125 | Cobertura en ellas | Cobertura en el resto |
|---|---|---|---|
| FD001 | 39 % | 89 % | 80 % |
| FD004 | 49 % | 89 % | 77 % |

### Cómo se calibra

Se usa el método conformal (CQR). Los motores de entrenamiento de cada fold se reparten en 4 grupos internos; cada grupo lo predice un modelo que no lo ha visto y se mide cuánto se sale la RUL real por cada lado. Con eso se desplazan P10 y P90, cada uno por su cuenta. Los motores con los que luego se mide la cobertura no intervienen.

La corrección depende de la RUL **predicha** (0-30, 30-60, 60-90 y más de 90), porque la real no se conoce al predecir. Por eso la cobertura se iguala bien en los tramos de RUL predicha y no tanto en los de RUL real:

| Subconjunto | Dice 0-29 | Dice 30-59 | Dice 60-89 | Dice 90-125 |
|---|---|---|---|---|
| FD001 | 81 % | 84 % | 84 % | 84 % |
| FD004 | 83 % | 82 % | 83 % | 83 % |

El precio de calibrar es un intervalo más ancho, sobre todo a media vida. No es una garantía para cada motor: los ciclos de un mismo motor se parecen, y en un motor raro el intervalo puede fallar durante muchos ciclos seguidos.

## Qué sensores pesan más

Para cada predicción, SHAP reparte entre las variables los ciclos que suman o restan. Aquí se juntan las tres variables de cada sensor (valor, media y pendiente) y se hace la media del valor absoluto en motores no vistos.

![Peso de cada sensor en FD001 y FD004](img/lgbm_sensores.png)

- **FD001**: s11 (13 %), s3 (11 %), s4 (11 %), s17 (9 %) y s9 (8 %). Entre los cinco suman el 51 %.
- **FD004**: s11 (23 %), s17 (16 %), s3 (11 %), s9 (10 %) y s14 (9 %). Entre los cinco suman el 69 %.

Esto dice en qué se apoya el modelo, no qué causa la avería. Muchos sensores se mueven a la vez y el modelo puede repartir el peso entre ellos de forma distinta en cada fold (las líneas de la gráfica): el orden exacto no es fiable.

## ¿Acierta igual con los dos modos de fallo de FD004?

En [`baselines.md`](baselines.md) se vio que los motores de FD004 forman dos grupos opuestos según si el sensor s15 sube o baja al final. Ningún modelo recibe ese grupo: solo se usa aquí para analizar. MAE medio por motor:

| RUL real | Modelo | s15 sube (148 motores) | s15 baja (101 motores) | Diferencia [IC95] |
|---|---|---|---|---|
| Global | Ridge | 15,5 | 11,9 | +3,6 [+2,4; +4,8] |
| Global | LightGBM | 10,7 | 6,4 | +4,3 [+3,2; +5,4] |
| RUL<60 | Ridge | 16,3 | 17,4 | -1,2 [-3,4; +1,0] |
| RUL<60 | LightGBM | 8,8 | 5,4 | +3,3 [+2,2; +4,5] |

LightGBM reduce el error en los dos grupos.
Pero **no acierta igual en ambos**: cerca del fallo se equivoca más cuando s15 sube. Frente a Ridge gana 7,5 ciclos en el grupo que sube y 12,0 en el que baja. El error medio de FD004 esconde esa diferencia. El dataset no dice qué modo tiene cada motor, así que no se puede saber a qué avería corresponde.

## Un motor de ejemplo

Se elige por regla: el motor de MAE mediano con LightGBM. Intervalo ya calibrado.

![Intervalo, predicción y RUL real del motor 32 de FD001](img/lgbm_FD001.png)

FD001, motor 32: 191 ciclos de vida. MAE de 8,2 con LightGBM y 13,7 con Ridge.

![Intervalo, predicción y RUL real del motor 107 de FD004](img/lgbm_FD004.png)

FD004, motor 107: 183 ciclos de vida. MAE de 8,3 con LightGBM y 15,5 con Ridge.

## Cómo está hecho

- **Variables**: las mismas que Ridge (valor, media y pendiente de 30 ciclos por sensor, normalizadas por régimen). LightGBM tampoco recibe la edad del motor.
- **Tres modelos**: uno por cuantil (P10, P50 y P90). Si se cruzan, manda P50. Todo se limita a [0, 125].
- **Hiperparámetros**: rejilla pequeña, 7, 15 y 31 hojas por 100, 200, 400 y 800 árboles, elegida con los 4 grupos internos de cada fold por el MAE de P50. El resto se fijó de antemano. Las combinaciones elegidas están en `reports/lgbm.json`.
- El máximo de árboles (800) sale elegido en 2 de 5 folds en FD001 y 4 de 5 folds en FD004. Con más árboles quizá mejoraría algo; no se amplió la rejilla después de ver los resultados.
- **Punto de partida**: LightGBM arranca por defecto desde el cuantil que busca. Con la RUL recortada, el P90 es justo 125 y el modelo se queda bloqueado respondiendo siempre 125. Aquí los tres arrancan desde la media.
- **Sin fugas**: medias por régimen, hiperparámetros y calibración salen solo de los motores de entrenamiento de cada fold. Hay tests que alteran los motores de validación, o el futuro de un motor, y comprueban que nada cambia.
- **Reproducible**: semilla, modo determinista y número de hilos fijos.

## Limitaciones

- Los mismos grupos internos eligen los hiperparámetros y calibran el intervalo. Con una rejilla tan pequeña el efecto debería ser pequeño, y la cobertura publicada se mide fuera.
- Con la RUL recortada a 125, el modelo no distingue entre 125 y 250 ciclos restantes.
- Estos números no son comparables con los de los artículos, que suelen evaluar el último ciclo de cada motor del test oficial.
- C-MAPSS es una simulación. Nada de esto garantiza el mismo error en motores reales.
