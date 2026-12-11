# Detector de anomalías

Generado por `python -m vigia.run_anomaly`. NASA C-MAPSS contiene datos simulados.

## En pocas palabras

El detector compara los sensores con los de motores al principio de su vida. Avisa cuando ve un cambio que se mantiene: un pico aislado, o dos seguidos, no bastan por sí solos si el resto de ciclos está por debajo del umbral. No calcula cuánto queda hasta el fallo ni identifica una pieza rota.

Una primera versión con media móvil se descartó: un solo pico podía elevar cinco medias seguidas y confirmar una alerta que parecía sostenida. El defecto se detectó después de ver la validación; se cambió a mediana para resistir uno o dos picos, sin probar variantes para elegir la que diera mejores cifras. Por tanto, estos resultados revisados no son una evaluación nueva e independiente.

## Método y separación de motores

Se usa solo load_train de FD001 y FD004; el test oficial queda sin usar. Validación por motor con unit_kfold(n_splits=5, seed=42). Dentro de cada fold se reserva al azar el 25 % de motores (redondeo hacia arriba, semilla 42) para fijar el umbral; el resto sirve para aprender el estado sano. Ningún motor está a la vez en ajuste, calibración o validación dentro de un fold.

Los ciclos 1–30 se suponen sanos. Solo esos ciclos de ajuste determinan sensores, medias y desviaciones por régimen y covarianza. Se reutiliza la normalización por régimen de FeatureBuilder, sin sus medias ni pendientes temporales. Los sensores constantes se omiten; un régimen desconocido produce un error.

Mahalanobis al cuadrado mide cuánto se aparta el conjunto de sensores del estado sano, teniendo en cuenta que algunos se mueven juntos. Se conserva una regularización del 10 % para que la comparación sea estable. Frente a PCA, no descarta direcciones en las que podría aparecer un cambio.

La puntuación para alertar es la mediana de las cinco puntuaciones crudas más recientes del mismo motor, incluido el ciclo actual. Se esperan cinco ciclos consecutivos completos: los primeros cuatro tienen score no disponible (NaN), no cuentan para una racha ni para calibrar. Tras un hueco se vuelve a esperar. La primera alerta posible es en el ciclo 9. Así, ni uno ni dos picos iniciales pueden confirmar por sí solos un aviso.

El umbral es el percentil 99 (interpolación lineal) de las medianas disponibles en los ciclos 1–30 de calibración. La alerta exige 5 ciclos consecutivos estrictamente por encima; un hueco rompe la racha. Se fecha al confirmar y queda activada. Se mantienen los demás parámetros de la primera versión. La mediana y la espera inicial se fijaron por la propiedad de resistencia a picos, antes de esta ejecución.

## Resultados

Se agrupan todas las predicciones de validación. La RUL no se recorta y se usa solo para evaluar. Antelación = RUL en la primera confirmación, entre motores avisados (incluye margen cero). Antes del fallo exige margen > 0. El porcentaje con margen < 20 usa como denominador los avisados; el de avisos muy tempranos (RUL > 125), todos los motores. La última columna cuenta ciclos, no alertas sostenidas, en los primeros 30 ciclos de validación: el denominador incluye los cuatro ciclos iniciales sin puntuación, que no superan el umbral. P10 y P90 delimitan el 80 % central de los márgenes de aviso.

| Conjunto | Motores | Sin aviso | Antes del fallo % | Mediana | P10 | P90 | Mínimo | Margen <20 % | Muy tempranos % (n) | Sanos sobre umbral % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| FD001 | 100 | 1 | 99.00 | 41.00 | 8.80 | 76.00 | 1.00 | 34.34 | 1.00 (1) | 0.37 |
| FD004 | 249 | 0 | 100.00 | 59.00 | 21.80 | 129.20 | 9.00 | 4.82 | 11.24 (28) | 1.20 |
| FD004: s15 sube | 148 | 0 | 100.00 | 43.50 | 20.00 | 83.30 | 9.00 | 8.11 | 2.70 (4) | 0.00 |
| FD004: s15 baja | 101 | 0 | 100.00 | 86.00 | 44.00 | 206.00 | 26.00 | 0.00 | 23.76 (24) | 2.97 |

Los grupos de FD004 son descriptivos: signo del cambio de s15 entre inicio y final según end_of_life_shift. Usan la vida completa solo después de predecir; no son etiquetas verificadas de piezas y nunca entran en ajuste ni calibración.

## Comprobación frente a picos

Para cada primera alerta confirmada en el ciclo t, se toman las nueve puntuaciones crudas desde t−8 hasta t, incluido t. Son las que alimentan las cinco medianas que confirman el aviso. Se sustituye solo el mayor pico por la mediana de esa ventana (en empates, el primero) y se recalculan puntuaciones y alertas con el mismo umbral.

Se cuentan los avisos que ya no están confirmados en su fecha original y, por separado, los motores que quedan sin aviso hasta el final. El primer recuento incluye avisos retrasados. Es una comprobación posterior de sensibilidad, no un paso del detector ni una forma de elegir parámetros.

| Conjunto | Avisos comprobados | No se confirman en la fecha original | Sin aviso hasta el final |
|---|---:|---:|---:|
| FD001 | 99 | 0 | 0 |
| FD004 | 249 | 0 | 0 |

## Ejemplos elegidos por regla

Se ordenan los motores avisados por antelación y después por número de motor; se toma la mediana inferior. Sin avisos se usaría el motor de menor número.

FD001: 1 motores sin aviso; 0 avisos en el ciclo del fallo. Motor mostrado: 52.

![Puntuación y alerta de FD001](img/anomaly_FD001.png)

FD004: 0 motores sin aviso; 0 avisos en el ciclo del fallo. Motor mostrado: 228.

![Puntuación y alerta de FD004](img/anomaly_FD004.png)

## Aportes por sensor y límites

contributions(X) devuelve por ciclo z_j · (Pz)_j, con z centrado y P la precisión regularizada, sin suavizar. Su suma es raw_score, la puntuación cruda del ciclo. No suma score: esa columna es la mediana temporal usada para alertar. Puede haber aportes negativos por las correlaciones: para colorear se recomienda una escala con colores distintos para valores positivos y negativos. Los sensores omitidos aportan cero. Para calcular score hay que proporcionar la historia desde el ciclo 1; los aportes crudos solo necesitan el ciclo actual. No se guarda estado entre llamadas.

Los aportes indican sensores desviados, no diagnostican la pieza rota. Los primeros 30 ciclos son una suposición de salud, no una etiqueta comprobada. Un aviso con RUL > 125 es una posible falsa alarma, no una prueba: todos estos motores terminan fallando y faltan controles que permanezcan sanos. El cuantil no garantiza una tasa de falsas alarmas por motor; la dependencia temporal y el suavizado influyen en las rachas. Este detector no estima RUL. Los resultados de una simulación no establecen su utilidad en una instalación.

El JSON guarda umbrales, reparto de motores y métricas por fold. Los parquet guardan unit, cycle, rul, fold, raw_score, score y alert; alert es el estado persistente desde la primera confirmación.
