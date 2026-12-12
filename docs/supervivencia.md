# Red de supervivencia frente a LightGBM

Documento generado por `python -m vigia.run_survival`. No editar a mano.

> **Cifras de validación cruzada.** El test oficial se usó una sola vez, al final ([`examen.md`](examen.md)). Todos los números de aquí salen de validación cruzada con los motores de entrenamiento, con los mismos folds que [`lightgbm.md`](lightgbm.md). Los datos son simulaciones de la NASA (C-MAPSS).

## En pocas palabras

Los modelos anteriores responden con un número: «quedan 40 ciclos». Este responde con un riesgo: «hay un 70 % de probabilidad de que falle en los próximos 30 ciclos». Para decidir cuándo parar una máquina, esa segunda respuesta es más útil.

Es una red neuronal pequeña que mira los últimos 30 ciclos de los sensores. Tres ideas para entenderla:

- **Hazard (riesgo por tramo).** El futuro se divide en tramos de 5 ciclos. Para cada uno la red contesta: «si el motor llega vivo hasta aquí, ¿qué probabilidad hay de que falle en este tramo?». Ejemplo: con un 10 % en el primero y un 20 % en el segundo, la probabilidad de superar los dos es 0,9 x 0,8 = 72 %, y la de fallar en alguno, 28 %. Encadenando tramos sale el riesgo a cualquier plazo.
- **Censura.** A veces no se sabe cuándo falla algo, solo que en cierto momento seguía vivo. Aquí se aplica a los motores a los que les quedan 125 ciclos o más: a la red se le dice «aguanta al menos 125», no «le quedan 125». Es una decisión de diseño: el dataset sí contiene el dato exacto, pero un motor sano no da pistas para distinguir 130 de 250.
- **Calibración.** Un riesgo solo sirve si significa lo que dice. De todas las veces que el modelo dice «70 %», debería fallar el 70 %. Se comprueba contando.

**¿Mejora a LightGBM?**

Se parecen mucho. Ni gana en todo ni se puede decir que sea un modelo más preciso:

| Subconjunto | Pregunta | Diferencia por motor, red menos LightGBM [IC95] | |
|---|---|---|---|
| FD001 | Vida restante, error medio (MAE, ciclos) | -0,45 [-0,89; -0,03] | gana la red |
| FD001 | Vida restante, errores grandes (RMSE, ciclos) | +0,59 [+0,03; +1,15] | gana LightGBM |
| FD001 | Riesgo a 30 ciclos (Brier) | -0,0001 [-0,0017; +0,0014] | sin diferencia concluyente |
| FD001 | Riesgo a 30 ciclos (log-loss) | -0,0001 [-0,0063; +0,0069] | sin diferencia concluyente |
| FD004 | Vida restante, error medio (MAE, ciclos) | -0,51 [-0,73; -0,29] | gana la red |
| FD004 | Vida restante, errores grandes (RMSE, ciclos) | +0,42 [+0,11; +0,74] | gana LightGBM |
| FD004 | Riesgo a 30 ciclos (Brier) | -0,0003 [-0,0013; +0,0007] | sin diferencia concluyente |
| FD004 | Riesgo a 30 ciclos (log-loss) | +0,0007 [-0,0031; +0,0048] | sin diferencia concluyente |

- **Vida restante: falla algo menos de media, pero sus errores grandes son peores.** La ventaja en MAE es de medio ciclo, y en FD001 el intervalo casi toca el 0. En los dos subconjuntos es peor que LightGBM con 60-89 ciclos reales por delante, justo cuando el desgaste empieza a notarse.
- **Parte de esa ventaja puede venir de promediar tres redes.** Por separado, las redes que no mejoran con claridad a LightGBM son 3 de 3 en FD001 y 1 de 3 en FD004.
- **Riesgo a 30 ciclos: sin diferencia concluyente** con un LightGBM entrenado solo para esa pregunta. Los datos no permiten decir que la red acierte más, ni tampoco que sean equivalentes.
- **Lo que sí aporta** es tener todo en un solo modelo coherente: riesgo a cualquier plazo, mediana e intervalo salen de la misma curva y no se contradicen, sin la corrección aparte que necesita LightGBM. Sin contar los motores en el techo, el intervalo cubre el 84 % en FD001 y 84 % en FD004 (LightGBM corregido: 80 % en FD001 y 77 % en FD004). Además, cabe en un archivo pequeño, pensado para ejecutarse en un navegador.

## Vida restante: la mediana frente a LightGBM

Media ± desviación típica entre 5 folds. Cuanto más cerca de 0, mejor.

| Subconjunto | Modelo | MAE | RMSE | NASA (media por fila) | Sesgo | MAE medio por motor |
|---|---|---|---|---|---|---|
| FD001 | LightGBM | 8,6 ± 0,2 | 12,9 ± 0,4 | 3,3 ± 0,9 | 0,2 ± 2,2 | 8,8 ± 0,3 |
| FD001 | Red de supervivencia | 8,0 ± 0,5 | 13,6 ± 1,1 | 4,8 ± 2,2 | 2,1 ± 3,0 | 8,4 ± 0,8 |
| FD004 | LightGBM | 8,2 ± 0,9 | 14,3 ± 1,3 | 10,9 ± 11,9 | 0,6 ± 1,6 | 8,9 ± 1,1 |
| FD004 | Red de supervivencia | 7,7 ± 0,6 | 14,7 ± 1,3 | 12,2 ± 11,7 | 1,2 ± 1,8 | 8,4 ± 0,8 |

Motor a motor, por tramos de RUL real. Diferencia = red menos LightGBM; negativo = la red falla menos. El IC95 sale de sortear motores con repetición 10.000 veces.

| Subconjunto | RUL real | LightGBM | Red | Diferencia [IC95] | Motores en que mejora | |
|---|---|---|---|---|---|---|
| FD001 | Global | 8,8 | 8,4 | -0,5 [-0,9; 0,0] | 62 % | Mejora |
| FD001 | RUL<60 | 6,0 | 5,9 | 0,0 [-0,4; +0,3] | 52 % | Sin diferencia clara |
| FD001 | 0-29 | 2,8 | 2,8 | 0,0 [-0,3; +0,2] | 57 % | Sin diferencia clara |
| FD001 | 30-59 | 9,1 | 9,1 | 0,0 [-0,6; +0,6] | 54 % | Sin diferencia clara |
| FD001 | 60-89 | 16,2 | 18,8 | +2,6 [+1,5; +3,9] | 31 % | Empeora |
| FD001 | 90-125 | 8,0 | 6,5 | -1,5 [-2,1; -1,0] | 69 % | Mejora |
| FD004 | Global | 8,9 | 8,4 | -0,5 [-0,7; -0,3] | 63 % | Mejora |
| FD004 | RUL<60 | 7,4 | 6,9 | -0,5 [-0,8; -0,1] | 57 % | Mejora |
| FD004 | 0-29 | 3,6 | 3,5 | -0,1 [-0,3; +0,1] | 52 % | Sin diferencia clara |
| FD004 | 30-59 | 11,2 | 10,4 | -0,8 [-1,4; -0,2] | 58 % | Mejora |
| FD004 | 60-89 | 19,6 | 20,4 | +0,8 [+0,1; +1,6] | 49 % | Empeora |
| FD004 | 90-125 | 6,8 | 6,0 | -0,8 [-1,1; -0,6] | 61 % | Mejora |

En RMSE, calculado en cada motor, la red sale peor: +0,59 [+0,03; +1,15] ciclos en FD001 y +0,42 [+0,11; +0,74] ciclos en FD004. Esta comparación se añadió después de ver que el RMSE y la puntuación NASA medios no mejoraban con el MAE; no estaba prevista de antemano y no ha cambiado el modelo.

El intervalo no recoge la variación de volver a entrenar con otros motores, ni corrige por mirar varios tramos a la vez.

### ¿Avisa tarde?

Sesgo = predicha menos real. Positivo = el modelo cree que queda más de lo que queda.

| Subconjunto | RUL real | LightGBM | Red | Cambio por motor [IC95] |
|---|---|---|---|---|
| FD001 | 0-29 | +0,8 | +0,1 | -0,8 [-1,2; -0,4] |
| FD001 | 30-59 | +4,3 | +4,1 | -0,2 [-1,1; +0,6] |
| FD001 | 60-89 | +10,9 | +12,8 | +1,8 [+0,4; +3,3] |
| FD001 | 90-125 | -4,1 | -0,8 | +3,6 [+3,0; +4,2] |
| FD004 | 0-29 | +1,4 | +0,6 | -0,8 [-1,1; -0,5] |
| FD004 | 30-59 | +6,2 | +5,1 | -1,1 [-1,7; -0,4] |
| FD004 | 60-89 | +11,3 | +11,0 | -0,3 [-1,1; +0,5] |
| FD004 | 90-125 | -2,8 | -1,4 | +1,8 [+1,5; +2,1] |

Con menos de 60 ciclos reales, los avisos más de 30 ciclos tarde son el 2,0 % de las filas en FD001 (LightGBM, 2,1 %) y el 2,8 % de las filas en FD004 (LightGBM, 4,0 %). El peor aviso tardío de la red es de 75 ciclos en FD001 (LightGBM, 67) y 80 ciclos en FD004 (LightGBM, 85).

## Intervalo P10-P90

Cobertura = porcentaje de filas en que la RUL real cae dentro; lo ideal es en torno al 80 %. «Por debajo» es el fallo peligroso: quedaba menos vida que el P10. El intervalo de LightGBM lleva una corrección aparte (conformal, calculada con motores internos); el de la red sale tal cual de su curva de riesgo.

| Subconjunto | RUL real | Cobertura LightGBM | Cobertura red | Por debajo de P10 (LightGBM / red) | Por encima de P90 (LightGBM / red) | Ancho en ciclos (LightGBM / red) |
|---|---|---|---|---|---|---|
| FD001 | Global | 83 % | 90 % | 8 % / 6 % | 8 % / 4 % | 28 / 27 |
| FD001 | 0-29 | 84 % | 92 % | 10 % / 2 % | 7 % / 6 % | 10 / 12 |
| FD001 | 30-59 | 79 % | 78 % | 12 % / 14 % | 8 % / 9 % | 33 / 28 |
| FD001 | 60-89 | 72 % | 77 % | 24 % / 17 % | 4 % / 6 % | 45 / 46 |
| FD001 | 90-125 | 87 % | 96 % | 3 % / 2 % | 10 % / 2 % | 27 / 27 |
| FD001 | RUL<125 | 80 % | 84 % | 14 % / 10 % | 7 % / 7 % | 31 / 32 |
| FD004 | Global | 83 % | 91 % | 9 % / 6 % | 8 % / 3 % | 25 / 26 |
| FD004 | 0-29 | 84 % | 91 % | 12 % / 5 % | 4 % / 4 % | 20 / 16 |
| FD004 | 30-59 | 81 % | 83 % | 15 % / 11 % | 4 % / 5 % | 41 / 36 |
| FD004 | 60-89 | 67 % | 78 % | 28 % / 15 % | 6 % / 6 % | 46 / 50 |
| FD004 | 90-125 | 86 % | 95 % | 4 % / 3 % | 10 % / 2 % | 19 / 22 |
| FD004 | RUL<125 | 77 % | 84 % | 18 % / 11 % | 5 % / 5 % | 35 / 36 |

La fila más fiable es «RUL<125». En la global cuentan también los motores sanos (39 % de las filas en FD001 y 49 % de las filas en FD004), en los que basta con que el P90 llegue al techo. Ahí la red se pasa del 80 %: su intervalo es algo más ancho de lo necesario. Entre 60 y 89 ciclos se queda algo corto y el fallo peligroso supera el 10 %, aunque menos que con LightGBM.

## Riesgo de fallo en 30 ciclos

El rival es un LightGBM clasificador entrenado **solo** para esta pregunta, con las mismas variables que el LightGBM de RUL, los mismos folds, hiperparámetros elegidos con motores internos y también tres semillas promediadas. Ninguno de los dos se recalibra después.

- **Brier**: media de (probabilidad - lo que pasó)². **Log-loss**: parecida, pero castiga mucho más estar muy seguro y equivocarse. En las dos, menos es mejor.
- **Frecuencia media**: decir siempre el porcentaje global de filas que fallan en el plazo, sin mirar sensores. Es el suelo.

| Subconjunto | Modelo | Brier | Log-loss |
|---|---|---|---|
| FD001 | Frecuencia media (15 %) | 0,1277 | 0,4232 |
| FD001 | LightGBM clasificador | 0,0160 | 0,0529 |
| FD001 | Red de supervivencia | 0,0161 | 0,0545 |
| FD004 | Frecuencia media (13 %) | 0,1101 | 0,3788 |
| FD004 | LightGBM clasificador | 0,0183 | 0,0608 |
| FD004 | Red de supervivencia | 0,0181 | 0,0628 |

Diferencia por motor, red menos clasificador (negativo = la red es mejor):

| Subconjunto | Brier [IC95] | Log-loss [IC95] |
|---|---|---|
| FD001 | -0,0001 [-0,0017; +0,0014]: sin diferencia concluyente | -0,0001 [-0,0063; +0,0069]: sin diferencia concluyente |
| FD004 | -0,0003 [-0,0013; +0,0007]: sin diferencia concluyente | +0,0007 [-0,0031; +0,0048]: sin diferencia concluyente |

### Curva de calibración

![Riesgo dicho frente a fallos observados](img/survival_calibracion.png)

Los datos de la gráfica, con el número de filas de cada tramo:

| Dice | FD001: LightGBM | FD001: red | FD004: LightGBM | FD004: red |
|---|---|---|---|---|
| 0-10 % | 0 % (16.933) | 0 % (16.597) | 0 % (51.493) | 0 % (50.880) |
| 10-20 % | 17 % (236) | 11 % (406) | 20 % (753) | 12 % (1.060) |
| 20-30 % | 34 % (128) | 21 % (247) | 29 % (467) | 24 % (651) |
| 30-40 % | 32 % (108) | 36 % (181) | 38 % (410) | 36 % (546) |
| 40-50 % | 53 % (99) | 52 % (155) | 43 % (379) | 50 % (453) |
| 50-60 % | 50 % (125) | 62 % (136) | 50 % (370) | 56 % (458) |
| 60-70 % | 60 % (122) | 70 % (139) | 67 % (390) | 67 % (466) |
| 70-80 % | 70 % (143) | 79 % (150) | 72 % (514) | 80 % (560) |
| 80-90 % | 79 % (196) | 79 % (202) | 85 % (909) | 87 % (784) |
| 90-100 % | 98 % (2.541) | 99 % (2.418) | 97 % (5.564) | 97 % (5.391) |

Cada celda es el porcentaje que falla de verdad en el plazo. Las filas de un mismo motor se parecen mucho, así que los tramos centrales, con pocas filas, bailan bastante.

## ¿Cuánto depende de la semilla?

Una red arranca con pesos al azar y dos entrenamientos no acaban igual. El modelo publicado promedia 3 redes. Esto es lo que da cada una por separado (la configuración, elegida antes, es la misma):

| Subconjunto | Red | MAE | RMSE | Brier | MAE frente a LightGBM [IC95] |
|---|---|---|---|---|---|
| FD001 | Semilla 42 | 8,21 | 13,88 | 0,0171 | -0,3 [-0,7; +0,2] |
| FD001 | Semilla 43 | 7,96 | 13,62 | 0,0162 | -0,4 [-0,9; +0,1] |
| FD001 | Semilla 44 | 8,31 | 13,94 | 0,0169 | -0,2 [-0,6; +0,3] |
| FD001 | **Promedio de las 3** | 7,98 | 13,55 | 0,0161 | -0,5 [-0,9; 0,0] |
| FD004 | Semilla 42 | 8,09 | 15,20 | 0,0192 | -0,1 [-0,3; +0,2] |
| FD004 | Semilla 43 | 7,78 | 14,87 | 0,0187 | -0,5 [-0,7; -0,3] |
| FD004 | Semilla 44 | 7,90 | 15,00 | 0,0190 | -0,3 [-0,6; 0,0] |
| FD004 | **Promedio de las 3** | 7,71 | 14,72 | 0,0181 | -0,5 [-0,7; -0,3] |

Aquí el MAE y el RMSE se calculan con todas las filas juntas; arriba son la media de los folds. El LightGBM de RUL es un solo modelo, no un promedio: parte de la diferencia frente a él puede venir de promediar redes.

## Un motor de ejemplo

Se elige por regla: el motor de MAE mediano con la red.

![Riesgo de fallo del motor 66 de FD001](img/survival_riesgo_FD001.png)

FD001, motor 66: 202 ciclos de vida. MAE de 7,7 con la red y 9,0 con LightGBM.

![Riesgo de fallo del motor 217 de FD004](img/survival_riesgo_FD004.png)

FD004, motor 217: 200 ciclos de vida. MAE de 8,0 con la red y 9,1 con LightGBM.

## Cómo está hecho

- **Entrada**: los últimos 30 ciclos de cada sensor, normalizados por régimen con los motores de entrenamiento. Al inicio de la vida se rellena por la izquierda y una máscara dice qué ciclos son relleno. La red no recibe la edad del motor, aunque en los primeros 30 ciclos la máscara la deja ver.
- **Red**: convolucional temporal (TCN), cuatro capas causales con saltos de 1, 2, 4 y 8 ciclos. 32 o 64 canales; como mucho unos 54.000 parámetros por red (el modelo final de FD004 tiene 14.649).
- **Salida**: el hazard de 25 tramos (0-5, 6-10, ..., 121-124 ciclos). La pérdida es la verosimilitud de supervivencia discreta: cuánta probabilidad daba la red a lo que ocurrió. Mediana, P10, P90 y riesgos salen de la misma curva, así que no se cruzan. Más allá de 124 ciclos el modelo no dice nada.
- **Qué se elige y cómo**: solo el número de canales y el de épocas (parada temprana), con 4 grupos internos de motores dentro de cada fold. Canales/épocas elegidos: en FD001, 32/53, 32/54, 32/55, 32/63, 32/66; en FD004, 32/42, 32/48, 32/55, 64/26, 64/30. El resto se fijó de antemano. Antes de evaluar solo se miraron las pérdidas internas del primer fold de cada subconjunto, para medir tiempos y comprobar que 80 épocas bastaban. **Tras ver la validación externa no se ha cambiado nada del modelo.**
- **Sin fugas**: hay tests que alteran los motores de validación, o el futuro de un motor, y comprueban que nada cambia.

## Modelo para el navegador (ONNX)

Entrenado con todos los motores de entrenamiento de cada subconjunto, con el mismo procedimiento. Incluye las tres redes y su promedio. El JSON que lo acompaña dice cómo normalizar los sensores.

| Modelo | Tamaño | Configuración | Filas comprobadas | Diferencia máxima con PyTorch |
|---|---|---|---|---|
| [`survival_FD001.onnx`](../reports/models/survival_FD001.onnx) | 204 KB | 32 canales, 65 épocas | 20.631 | Menos de 0,00001 en probabilidad; 0,0000 ciclos en la mediana |
| [`survival_FD004.onnx`](../reports/models/survival_FD004.onnx) | 204 KB | 32 canales, 54 épocas | 61.249 | Menos de 0,00001 en probabilidad; 0,0000 ciclos en la mediana |

Estos modelos **han visto todos los motores de train**: enseñarlos sobre esos motores daría una imagen demasiado buena. Para mostrar resultados hay que usar las predicciones *out-of-fold* (`data/interim/oof_survival_*.parquet`).

## Limitaciones

- El riesgo se refiere a motores como los de la simulación, que siempre acaban fallando. En una planta la mayoría de los equipos se para antes de la avería y habría que recalibrar.
- El fallo de un motor concreto no se puede comprobar como probabilidad: la calibración se cumple, si se cumple, en el conjunto.
- Las filas de un motor no son independientes: cuando el modelo se equivoca con uno, suele hacerlo durante muchos ciclos seguidos.
- Estos números no son comparables con los de los artículos, que suelen evaluar el último ciclo de cada motor del test oficial.
- C-MAPSS es una simulación. Nada de esto garantiza el mismo error en motores reales.
