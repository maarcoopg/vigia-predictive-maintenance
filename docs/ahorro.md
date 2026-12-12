# Ahorro en mantenimiento

Documento generado por `python -m vigia.run_costs`. No editar a mano.

> Datos SIMULADOS de NASA C-MAPSS. El test oficial no se utiliza.

## Qué se simula

Cada motor funciona desde nuevo hasta su primera retirada o fallo. Un ciclo equivale a un vuelo. El fallo ocurre después del último ciclo L: retirar exactamente en L es seguro. Cada motor paga una sola intervención. El coste de la flota es la suma de costes dividida por la suma de vuelos usados, no la media de costes por vuelo de cada motor.

- Correctivo: usar toda la vida y pagar el fallo.
- Calendario: retirar a la edad N; si el motor no llega, pagar el fallo.
- Predictivo: el primer riesgo a d ciclos que alcanza τ dispara una retirada d vuelos después. Si quedan menos de d vuelos, el aviso llega tarde y se paga el fallo.
- Anomalías: la misma regla de espera, con el primer aviso del detector.
- Oráculo: conoce el futuro, retira en L y paga una intervención planificada. Es una cota inferior.

Escenario por defecto: retirada planificada C_plan = 2.000.000 € y fallo en servicio 2 veces más caro (C_fallo = 4.000.000 €), órdenes de magnitud publicados para un turbofán de pasillo único. Son supuestos ilustrativos, no datos de ninguna aerolínea. El resultado depende sobre todo de r = C_fallo / C_plan: se exploran 27 valores entre 1,5 y 100 para d = 15, 30, 50 vuelos. d es el tiempo necesario para planificar la retirada; 30 vuelos son alrededor de una semana para un avión que vuela 4-6 veces al día.

> **Por qué no se dan euros por vuelo.** Los motores simulados fallan tras unos 200 vuelos; uno real dura más de 10.000. Dividir el coste de una retirada entre la vida simulada daría un coste por vuelo unas 50 veces mayor que el real. Por eso se comparan las estrategias en porcentaje. Aun así, los porcentajes son de esta simulación y no se trasladan tal cual a motores reales: con vidas 50 veces más largas y la misma antelación de 30 vuelos, el aviso sería proporcionalmente mucho más holgado y el reparto de costes, distinto.

## Cómo se eligen las decisiones

Para cada fold y cada ratio se minimiza el coste por vuelo en los motores de los otros folds. Solo entonces se aplica N o τ a los motores del fold reservado. La rejilla fija de N va de 10 a 1000 vuelos en pasos de 5; τ va de 0,0025 a 0,98 (53 valores, más finos por debajo de 0,02). En empate se elige el menor valor. El calendario se ajusta igual para todos los plazos d. Ninguna vida ni resultado del fold reservado participa directamente en esa elección.

Los IC95 usan 10.000 sorteos de motores con repetición, emparejados entre estrategias, con semilla 42. En cada sorteo se recalculan ambos cocientes de sumas y su ahorro porcentual. Son intervalos condicionados a las políticas elegidas: no se vuelven a entrenar modelos ni a seleccionar parámetros dentro del bootstrap.

## Escenario por defecto

Ahorro positivo significa gastar menos. «Coste relativo» es el coste por vuelo con el oráculo = 100. Los vuelos tirados son la vida no utilizada tras una retirada planificada, con cero para los fallos; la media incluye todos los motores.

| Subconjunto | d | Estrategia | Coste relativo | Fallos % | Vuelos tirados medios | Ahorro correctivo % [IC95] | Ahorro calendario % [IC95] |
|---|---:|---|---:|---:|---:|---|---|
| FD001 | 15 | correctivo | 200 | 100,0 | 0,0 | 0,0 [0,0; 0,0] | -34,8 [-42,0; -27,8] |
| FD001 | 15 | oraculo | 100 | 0,0 | 0,0 | 50,0 [50,0; 50,0] | 32,6 [29,0; 36,1] |
| FD001 | 15 | anomalias | 145 | 26,0 | 26,9 | 27,6 [23,3; 31,6] | 2,4 [-5,2; 9,5] |
| FD001 | 15 | calendario | 148 | 8,0 | 56,2 | 25,8 [21,7; 29,6] | 0,0 [0,0; 0,0] |
| FD001 | 15 | predictivo | 103 | 0,0 | 6,8 | 48,3 [48,1; 48,5] | 30,3 [26,6; 34,0] |
| FD001 | 30 | correctivo | 200 | 100,0 | 0,0 | 0,0 [0,0; 0,0] | -34,8 [-42,0; -27,8] |
| FD001 | 30 | oraculo | 100 | 0,0 | 0,0 | 50,0 [50,0; 50,0] | 32,6 [29,0; 36,1] |
| FD001 | 30 | anomalias | 158 | 45,0 | 17,5 | 20,8 [16,4; 25,3] | -6,7 [-15,3; 1,3] |
| FD001 | 30 | calendario | 148 | 8,0 | 56,2 | 25,8 [21,7; 29,6] | 0,0 [0,0; 0,0] |
| FD001 | 30 | predictivo | 111 | 3,0 | 15,0 | 44,5 [42,5; 45,9] | 25,1 [20,0; 29,8] |
| FD001 | 50 | correctivo | 200 | 100,0 | 0,0 | 0,0 [0,0; 0,0] | -34,8 [-42,0; -27,8] |
| FD001 | 50 | oraculo | 100 | 0,0 | 0,0 | 50,0 [50,0; 50,0] | 32,6 [29,0; 36,1] |
| FD001 | 50 | anomalias | 169 | 63,0 | 7,8 | 15,3 [11,2; 19,7] | -14,1 [-23,3; -5,6] |
| FD001 | 50 | calendario | 148 | 8,0 | 56,2 | 25,8 [21,7; 29,6] | 0,0 [0,0; 0,0] |
| FD001 | 50 | predictivo | 122 | 6,0 | 26,3 | 39,2 [36,3; 41,8] | 18,1 [12,6; 23,0] |
| FD004 | 15 | correctivo | 200 | 100,0 | 0,0 | 0,0 [0,0; 0,0] | -18,7 [-23,6; -14,1] |
| FD004 | 15 | oraculo | 100 | 0,0 | 0,0 | 50,0 [50,0; 50,0] | 40,7 [38,2; 43,0] |
| FD004 | 15 | anomalias | 133 | 1,6 | 58,7 | 33,3 [30,6; 35,6] | 20,8 [17,0; 24,4] |
| FD004 | 15 | calendario | 169 | 16,1 | 76,6 | 15,7 [12,3; 19,1] | 0,0 [0,0; 0,0] |
| FD004 | 15 | predictivo | 107 | 1,6 | 11,9 | 46,6 [45,6; 47,5] | 36,6 [33,9; 39,2] |
| FD004 | 30 | correctivo | 200 | 100,0 | 0,0 | 0,0 [0,0; 0,0] | -18,7 [-23,6; -14,1] |
| FD004 | 30 | oraculo | 100 | 0,0 | 0,0 | 50,0 [50,0; 50,0] | 40,7 [38,2; 43,0] |
| FD004 | 30 | anomalias | 147 | 20,1 | 45,3 | 26,4 [23,0; 29,5] | 12,7 [8,1; 16,9] |
| FD004 | 30 | calendario | 169 | 16,1 | 76,6 | 15,7 [12,3; 19,1] | 0,0 [0,0; 0,0] |
| FD004 | 30 | predictivo | 112 | 2,4 | 21,0 | 44,0 [42,8; 45,0] | 33,6 [30,6; 36,3] |
| FD004 | 50 | correctivo | 200 | 100,0 | 0,0 | 0,0 [0,0; 0,0] | -18,7 [-23,6; -14,1] |
| FD004 | 50 | oraculo | 100 | 0,0 | 0,0 | 50,0 [50,0; 50,0] | 40,7 [38,2; 43,0] |
| FD004 | 50 | anomalias | 160 | 39,4 | 31,4 | 20,1 [16,7; 23,4] | 5,2 [-0,3; 10,2] |
| FD004 | 50 | calendario | 169 | 16,1 | 76,6 | 15,7 [12,3; 19,1] | 0,0 [0,0; 0,0] |
| FD004 | 50 | predictivo | 121 | 6,8 | 28,9 | 39,5 [37,5; 41,2] | 28,2 [24,4; 31,6] |

## Comprobación sin fuga indirecta

Al elegir τ con los otros folds se usan predicciones de modelos que sí vieron el fold evaluado al entrenarse: es una fuga indirecta. Para medir cuánto pesa, τ se elige con el otro subconjunto (sus modelos nunca vieron estos motores) y se aplica sin retocar. El calendario no cambia.

| Subconjunto evaluado | d | τ elegido en | τ | Ahorro frente a correctivo %: por folds / cruzado | Ahorro frente a calendario %: por folds / cruzado | Fallos %: por folds / cruzado |
|---|---:|---|---:|---|---|---|
| FD001 | 15 | FD004 | 0,06 | 48,3 / 48,0 | 30,3 / 29,9 | 0,0 / 0,0 |
| FD001 | 30 | FD004 | 0,04 | 44,5 / 45,2 | 25,1 / 26,1 | 3,0 / 1,0 |
| FD001 | 50 | FD004 | 0,12 | 39,2 / 40,5 | 18,1 / 19,9 | 6,0 / 7,0 |
| FD004 | 15 | FD001 | 0,08 | 46,6 / 46,3 | 36,6 / 36,2 | 1,6 / 2,8 |
| FD004 | 30 | FD001 | 0,04 | 44,0 / 44,6 | 33,6 / 34,2 | 2,4 / 0,8 |
| FD004 | 50 | FD001 | 0,12 | 39,5 / 40,0 | 28,2 / 28,8 | 6,8 / 5,6 |

## Parámetros elegidos por fold

| Subconjunto | d | Fold | N | τ |
|---|---:|---:|---:|---:|
| FD001 | 15 | 0 | 150 | 0,08 |
| FD001 | 15 | 1 | 155 | 0,08 |
| FD001 | 15 | 2 | 150 | 0,08 |
| FD001 | 15 | 3 | 150 | 0,08 |
| FD001 | 15 | 4 | 150 | 0,08 |
| FD001 | 30 | 0 | 150 | 0,04 |
| FD001 | 30 | 1 | 155 | 0,04 |
| FD001 | 30 | 2 | 150 | 0,06 |
| FD001 | 30 | 3 | 150 | 0,04 |
| FD001 | 30 | 4 | 150 | 0,08 |
| FD001 | 50 | 0 | 150 | 0,12 |
| FD001 | 50 | 1 | 155 | 0,06 |
| FD001 | 50 | 2 | 150 | 0,12 |
| FD001 | 50 | 3 | 150 | 0,06 |
| FD001 | 50 | 4 | 150 | 0,06 |
| FD004 | 15 | 0 | 175 | 0,06 |
| FD004 | 15 | 1 | 170 | 0,06 |
| FD004 | 15 | 2 | 175 | 0,06 |
| FD004 | 15 | 3 | 160 | 0,06 |
| FD004 | 15 | 4 | 180 | 0,06 |
| FD004 | 30 | 0 | 175 | 0,10 |
| FD004 | 30 | 1 | 170 | 0,04 |
| FD004 | 30 | 2 | 175 | 0,04 |
| FD004 | 30 | 3 | 160 | 0,04 |
| FD004 | 30 | 4 | 180 | 0,04 |
| FD004 | 50 | 0 | 175 | 0,14 |
| FD004 | 50 | 1 | 170 | 0,12 |
| FD004 | 50 | 2 | 175 | 0,12 |
| FD004 | 50 | 3 | 160 | 0,12 |
| FD004 | 50 | 4 | 180 | 0,12 |

## Punto de cruce

Se muestran el primer ratio favorable observado y el inicio del tramo que sigue siendo favorable hasta r = 100. No se interpola: la rejilla y la selección discreta pueden producir cambios de sentido. «Ninguno» significa que no aparece en la rejilla, no que sea imposible fuera de ella. Si el primer punto es 1,5, el cruce podría estar por debajo.

| Subconjunto | d | Referencia | Primer r favorable | Favorable desde r hasta 100 |
|---|---:|---|---:|---:|
| FD001 | 15 | correctivo | 1,50 | 1,50 |
| FD001 | 15 | calendario | 1,50 | 1,50 |
| FD001 | 30 | correctivo | 1,50 | 1,50 |
| FD001 | 30 | calendario | 1,50 | 1,50 |
| FD001 | 50 | correctivo | 1,50 | 1,50 |
| FD001 | 50 | calendario | 1,50 | 1,50 |
| FD004 | 15 | correctivo | 1,50 | 1,50 |
| FD004 | 15 | calendario | 1,50 | 1,50 |
| FD004 | 30 | correctivo | 1,50 | 1,50 |
| FD004 | 30 | calendario | 1,50 | 1,50 |
| FD004 | 50 | correctivo | 1,50 | 1,50 |
| FD004 | 50 | calendario | 1,50 | 1,50 |

![Ahorro FD001](img/ahorro_FD001.png)

![Ahorro FD004](img/ahorro_FD004.png)

## Uso y limitaciones

La exportación web contiene costes por vuelo en unidades de C_plan, fallos, vida desperdiciada y parámetros por fold para cada ratio. La vista puede elegir el r más cercano y multiplicar por C_plan. El escenario por defecto (r = 2) se calcula aparte y no tiene por qué coincidir con una fila de la rejilla.

En C-MAPSS el «fallo» es el final de la simulación (un umbral de degradación), no una rotura con daños. Falsos avisos y avisos tardíos no se cuentan por separado: se reflejan en los vuelos tirados y en la tasa de fallos.

Es una simulación económica de una sola vida por motor, sin recambios sucesivos, disponibilidad de taller, descuento temporal, combustible, ingresos ni costes separados por falsas alarmas. El fallo y la intervención tienen costes constantes hipotéticos. No es una estimación de ahorro operativo garantizado ni una recomendación de seguridad.

Las predicciones ya existentes son fuera de muestra, pero esta selección sobre sus folds no sustituye una validación anidada completa: los modelos que produjeron las predicciones de otros folds se entrenaron con motores del fold reservado (ver la comprobación cruzada). El detector ya se modificó tras observar validación. Los IC no incluyen esa incertidumbre ni la del ajuste de políticas. Todos los motores acaban fallando y no representan una flota operativa completa. El oráculo usa información futura únicamente como referencia ideal.
