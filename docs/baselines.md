# Modelos de referencia (baselines)

Documento generado por `python -m vigia.run_baselines`. No editar a mano.

> **Ningún modelo ha visto el test oficial.** Todos los números salen de validación cruzada con los motores de entrenamiento. Del test solo se ha descrito su contenido en [`datos.md`](datos.md) (motores, ciclos y reparto de la RUL); no se ha usado para entrenar, elegir ni evaluar nada. Se reserva para una única evaluación final.

## Para qué sirve esta fase

Antes de usar un modelo complejo hay que saber qué nota sacan los sencillos. Si un modelo posterior no los mejora con claridad, no merece la pena.

- **Constante**: responde siempre la mediana de entrenamiento. Es el suelo.
- **Edad (calendario)**: vida típica (mediana) menos ciclos de uso, con mínimo 0. Es la lógica del mantenimiento preventivo por calendario: no mira sensores.
- **Ridge (sensores)**: regresión lineal regularizada sobre las variables de los sensores. No recibe la edad del motor.

## Resultados

Media ± desviación típica entre 5 folds. En todas las columnas, cuanto más cerca de 0, mejor.

| Subconjunto | Modelo | MAE | RMSE | NASA (media por fila) | Sesgo | MAE medio por motor |
|---|---|---|---|---|---|---|
| FD001 | Constante | 35,9 ± 0,9 | 44,7 ± 1,7 | 1491,7 ± 329,6 | 15,9 ± 4,4 | 36,5 ± 0,9 |
| FD001 | Edad (calendario) | 19,1 ± 4,4 | 30,1 ± 7,4 | 146,2 ± 214,5 | -5,5 ± 8,8 | 18,4 ± 2,9 |
| FD001 | Ridge (sensores) | 12,7 ± 0,5 | 16,2 ± 0,5 | 4,4 ± 0,5 | 0,0 ± 2,6 | 13,1 ± 0,5 |
| FD004 | Constante | 32,3 ± 2,2 | 50,3 ± 3,0 | 9142,3 ± 2584,9 | 29,6 ± 4,4 | 34,6 ± 2,4 |
| FD004 | Edad (calendario) | 27,0 ± 3,0 | 41,7 ± 4,1 | 619,6 ± 206,2 | -8,4 ± 10,2 | 26,0 ± 2,1 |
| FD004 | Ridge (sensores) | 13,2 ± 1,0 | 18,0 ± 0,9 | 11,2 ± 7,2 | -0,9 ± 2,2 | 14,0 ± 1,2 |

- **MAE**: error medio en ciclos. **RMSE**: parecido, pero castiga más los fallos grandes.
- **NASA**: penalización que crece de forma exponencial y más deprisa si se avisa tarde. Unos pocos errores enormes disparan la media, así que sirve para ordenar modelos, no para leerla como ciclos.
- **Sesgo**: predicha menos real. Positivo = avisa tarde (peligroso); negativo = avisa pronto.
- **MAE medio por motor**: cada motor cuenta igual, viva mucho o poco.

## Error según lo cerca que está el fallo

Es la tabla más importante: en una planta lo que cuenta es acertar cuando queda poco. Cada celda es MAE (sesgo), en ciclos, juntando las predicciones de todos los folds.

**FD001**

| RUL real | Filas | Constante | Edad (calendario) | Ridge (sensores) |
|---|---|---|---|---|
| 0-29 | 3.000 | 88,1 (+88,1) | 18,7 (+7,5) | 8,5 (+4,1) |
| 30-59 | 3.000 | 58,1 (+58,1) | 26,2 (-0,1) | 18,0 (+17,4) |
| 60-89 | 3.000 | 28,1 (+28,1) | 29,8 (-5,2) | 15,5 (+14,1) |
| 90-125 | 11.631 | 18,7 (-17,2) | 15,0 (-11,2) | 11,8 (-9,5) |

**FD004**

| RUL real | Filas | Constante | Edad (calendario) | Ridge (sensores) |
|---|---|---|---|---|
| 0-29 | 7.470 | 107,9 (+107,9) | 30,1 (+17,1) | 12,1 (+8,8) |
| 30-59 | 7.470 | 77,9 (+77,9) | 40,3 (+5,2) | 21,4 (+20,2) |
| 60-89 | 7.470 | 47,9 (+47,9) | 43,5 (-6,2) | 16,7 (+12,7) |
| 90-125 | 38.839 | 5,7 (+1,2) | 20,9 (-17,3) | 11,2 (-9,6) |

## Qué se puede concluir

- **FD001**: Ridge deja el MAE en 12,7 ciclos frente a 19,1 del calendario (33 % menos). Cuando quedan menos de 30 ciclos, 8,5 frente a 18,7.
- **FD004**: Ridge deja el MAE en 13,2 ciclos frente a 27,0 del calendario (51 % menos). Cuando quedan menos de 30 ciclos, 12,1 frente a 30,1.
- Los sensores aportan información que la edad sola no da, incluso con un modelo lineal.
- **Ridge avisa tarde cuando el fallo se acerca.** Su sesgo global es casi 0, pero engaña: se queda corto con los motores sanos y se pasa con los gastados. Con 30-59 ciclos reales por delante predice de media 17 ciclos de más en FD001 y 20 ciclos de más en FD004. Para decidir cuándo parar un motor, ese es el error peligroso, y es lo primero que debe mejorar el siguiente modelo.
- En FD004, con el motor sano (90-125), la constante gana a Ridge, porque su mediana es justo 125. No es mérito: falla por completo cuando el motor se gasta.

### Cautelas

- La RUL está **recortada a 125** también al evaluar. Muchas filas valen exactamente 125 (39 % en FD001 y 49 % en FD004), lo que abarata el error global: por eso hay que mirar los tramos. Cuando el motor está sano, el modelo solo dice «queda mucho».
- Estos números **no son comparables con los de los artículos**, que suelen evaluar solo el último ciclo de cada motor del test oficial.
- La desviación entre 5 folds da una idea de la variación, no es un intervalo de confianza: los folds comparten motores de entrenamiento.
- C-MAPSS es una simulación. Nada de esto garantiza el mismo error en motores reales.

## Un motor de ejemplo

Se elige por regla, no a mano: se ordenan los motores por el MAE de Ridge y se toma el del medio. Las predicciones son *out-of-fold*: las hace el modelo que no vio ese motor.

![RUL real y predicha del motor 36 de FD001](img/baselines_FD001.png)

FD001, motor 36: 158 ciclos de vida, MAE de Ridge 13,2.

![RUL real y predicha del motor 233 de FD004](img/baselines_FD004.png)

FD004, motor 233: 289 ciclos de vida, MAE de Ridge 14,0.

## Cómo se evita la fuga de datos

Una fuga es que el modelo use, sin querer, información que no tendría en la realidad.

1. **Se reparte por motores, no por filas.** Un motor está entero en entrenamiento o entero en validación.
2. **Todo se ajusta dentro de cada fold**, solo con sus motores de entrenamiento: medias y desviaciones por régimen, sensores descartados, vida típica y pesos.
3. **Las variables solo miran hacia atrás.** En el ciclo t se usan ciclos <= t.
4. Hay tests que lo comprueban: cambian el futuro de un motor, o los motores de validación, y exigen que no cambie nada de lo que no debe cambiar.

## Variables de los sensores

- **Régimen**: se redondean `op1`-`op3` (ver [`datos.md`](datos.md)) y cada sensor se normaliza con la media y la desviación de su régimen.
- **Sensores descartados**: los que son constantes dentro de todos los regímenes. Los «casi constantes» de `datos.md` se conservan, porque alguno sí se mueve con el desgaste (s16 en FD004, correlación -0,34).
- **Por cada sensor**: valor actual, media y pendiente de los últimos 30 ciclos.
- **Inicio de vida**: la media usa los ciclos que haya; la pendiente vale 0 hasta tener 10. No se descarta ninguna fila.
- La ventana (30) y el `alpha` de Ridge (1) se fijaron de antemano, sin buscar los que dan mejor nota.

## ¿Dos modos de fallo en FD004?

En `datos.md` quedó una duda: en FD004, s15, s20 y s21 no se correlacionan con la RUL y s7 y s12 cambian de signo. Para cada motor de entrenamiento se mide cuánto se mueve cada sensor entre sus primeros 30 ciclos y sus últimos 20 (en desviaciones típicas) y se separan los motores según si s15 sube o baja.

| Subconjunto | Grupo | Motores | s7 | s12 | s15 | s20 | s21 |
|---|---|---|---|---|---|---|---|
| FD001 | s15 sube | 100 | -2,4 | -2,4 | 2,3 | -2,3 | -2,3 |
| FD004 | s15 sube | 148 | -0,5 | -0,5 | 1,3 | -1,2 | -1,2 |
| FD004 | s15 baja | 101 | 3,6 | 3,7 | -2,5 | 1,8 | 1,8 |

**Los datos apoyan la hipótesis.** En FD001 (un modo de fallo) todos los motores se mueven en el mismo sentido. En FD004 hay dos grupos opuestos y ningún motor a medio camino (el que menos, mueve s15 0,9 desviaciones). Al mezclarlos, las correlaciones se cancelan: esos sensores sí informan y no hay que descartarlos. El dataset no dice qué modo tiene cada motor, así que no se puede verificar cuál es el compresor y cuál el ventilador.

Consecuencia: Ridge da un único peso a cada variable y no puede tratar los dos grupos de forma distinta. Un modelo no lineal (árboles) sí podría; se comprobará en la siguiente fase.
