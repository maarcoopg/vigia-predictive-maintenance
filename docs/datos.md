# Qué hay en los datos (C-MAPSS)

Documento generado por `python -m vigia.data.profile`. No editar a mano.

Fuente: NASA C-MAPSS (Saxena y Goebel, 2008, NASA Prognostics Center of Excellence), copia de Kaggle `behrad3d/nasa-cmaps`. 
Huella sha256 del zip: `bb97bc5e283c38b869b227fcfda17772148113dd90b4d6fe0277864fd23e6c1a` (verificada).

## En pocas palabras

- Cada fila es **un motor en un ciclo** (un vuelo): 3 ajustes de operación (`op1`-`op3`) y 21 sensores (`s1`-`s21`).
- En **train** cada motor funciona hasta que falla. En **test** la serie se corta antes y `RUL_FD00x.txt` dice cuántos ciclos le quedaban.
- **RUL** (vida útil restante) = ciclos que le quedan al motor. Es lo que queremos predecir.
- En el proyecto usamos **FD001** (fácil: un régimen, un modo de fallo) y **FD004** (difícil: seis regímenes, dos modos de fallo). FD002 y FD003 se perfilan solo como referencia.

## 1. Motores y ciclos por motor

| Subconjunto | Motores train | Motores test | Filas train | Filas test | Ciclos train (mín / mediana / máx) | Ciclos test (mín / mediana / máx) |
|---|---|---|---|---|---|---|
| FD001 | 100 | 100 | 20.631 | 13.096 | 128 / 199 / 362 | 31 / 134 / 303 |
| FD002 | 260 | 259 | 53.759 | 33.991 | 128 / 199 / 378 | 21 / 132 / 367 |
| FD003 | 100 | 100 | 24.720 | 16.596 | 145 / 220 / 525 | 38 / 148 / 475 |
| FD004 | 249 | 248 | 61.249 | 41.214 | 128 / 234 / 543 | 19 / 154 / 486 |

Cómo leerlo: en train, los ciclos de un motor son su **vida completa** (de nuevo a fallo). En test son solo **el trozo observado** antes de cortar, por eso son más cortos.

Comprobación: en los cuatro subconjuntos, el número de líneas de `RUL_FD00x.txt` coincide con el de motores de test: FD001 sí, FD002 sí, FD003 sí, FD004 sí. Ojo: el `readme.txt` oficial dice que FD004 tiene 248 motores de train y 249 de test, pero los archivos tienen 249 y 248 (están intercambiados en el readme). Mandan los archivos.

## 2. Condiciones de operación (regímenes)

Los ajustes `op1` (altitud, en miles de pies), `op2` (número de Mach) y `op3` (empuje, TRA) solo toman unas pocas combinaciones. Redondeando el ruido, cada combinación es un **régimen**:

- **FD001**: 1 régimen (op1 / op2 / op3): `0 / 0.00 / 100` (100,0 %).
- **FD002**: 6 regímenes (op1 / op2 / op3): `0 / 0.00 / 100` (15,0 %), `10 / 0.25 / 100` (15,1 %), `20 / 0.70 / 100` (15,1 %), `25 / 0.62 / 60` (14,9 %), `35 / 0.84 / 100` (15,0 %), `42 / 0.84 / 100` (25,0 %).
- **FD003**: 1 régimen (op1 / op2 / op3): `0 / 0.00 / 100` (100,0 %).
- **FD004**: 6 regímenes (op1 / op2 / op3): `0 / 0.00 / 100` (15,1 %), `10 / 0.25 / 100` (15,1 %), `20 / 0.70 / 100` (14,8 %), `25 / 0.62 / 60` (14,9 %), `35 / 0.84 / 100` (15,0 %), `42 / 0.84 / 100` (25,1 %).

Por qué importa: en FD002/FD004 un sensor cambia mucho más al pasar de un régimen a otro que por el desgaste. Antes de modelar hay que **normalizar cada sensor dentro de su régimen** (restar la media y dividir por la desviación de ese régimen, calculadas solo con train).

## 3. Sensores constantes o casi constantes

Criterio (medido en train): un sensor es *constante* si dentro de cada régimen siempre marca el mismo valor (solo cambia cuando cambia el régimen, no con el desgaste); *casi constante* si dentro de un régimen no pasa de 2 valores distintos. Los demás son *informativos*.

| Subconjunto | Constantes | Casi constantes | Informativos |
|---|---|---|---|
| FD001 | s1, s5, s10, s16, s18, s19 | s6 | 14 sensores |
| FD002 | s1, s5, s18, s19 | s10, s16 | 15 sensores |
| FD003 | s1, s5, s16, s18, s19 | - | 16 sensores |
| FD004 | s1, s5, s18, s19 | s16 | 16 sensores |

Detalle por sensor en FD001 y FD004. *Valores/régimen* = máximo de valores distintos dentro de un régimen. *Corr. RUL* = correlación del sensor (normalizado por régimen) con la RUL recortada a 125: cuanto más lejos de 0, más claramente sigue al desgaste.

| Sensor | FD001 valores/régimen | FD001 corr. RUL | FD004 valores/régimen | FD004 corr. RUL |
|---|---|---|---|---|
| s1 | 1 | - | 1 | - |
| s2 | 310 | -0,68 | 308 | -0,58 |
| s3 | 3012 | -0,66 | 3032 | -0,65 |
| s4 | 4051 | -0,76 | 3844 | -0,72 |
| s5 | 1 | - | 1 | - |
| s6 | 2 | -0,11 | 12 | -0,12 |
| s7 | 513 | 0,73 | 1533 | -0,34 |
| s8 | 53 | -0,62 | 237 | -0,57 |
| s9 | 6403 | -0,46 | 5765 | -0,62 |
| s10 | 1 | - | 6 | -0,36 |
| s11 | 159 | -0,78 | 164 | -0,76 |
| s12 | 427 | 0,75 | 1460 | -0,36 |
| s13 | 56 | -0,62 | 255 | -0,57 |
| s14 | 6078 | -0,37 | 5441 | -0,55 |
| s15 | 1918 | -0,72 | 3266 | 0,02 |
| s16 | 1 | - | 2 | -0,34 |
| s17 | 13 | -0,68 | 13 | -0,67 |
| s18 | 1 | - | 1 | - |
| s19 | 1 | - | 1 | - |
| s20 | 120 | 0,70 | 159 | 0,02 |
| s21 | 4745 | 0,71 | 4684 | 0,03 |

Observación: en FD004 algunos sensores se comportan distinto que en FD001: s15, s20 y s21 casi no se correlacionan con la RUL, y s7 y s12 cambian de signo. Una explicación probable es que FD004 mezcla dos modos de fallo (compresor HPC y ventilador) que mueven esos sensores en sentidos distintos. La fase 1 lo comprueba y los datos lo apoyan (ver [`baselines.md`](baselines.md)): no se descartan.

## 4. RUL verdadera del test

Cuántos ciclos les quedaban a los motores de test cuando se cortó su serie.

| Subconjunto | Motores | Mín | P25 | Mediana | Media | P75 | Máx | RUL ≤ 30 | RUL > 125 |
|---|---|---|---|---|---|---|---|---|---|
| FD001 | 100 | 7 | 33 | 86 | 75,5 | 112 | 145 | 25 (25 %) | 11 (11 %) |
| FD002 | 259 | 6 | 35 | 80 | 81,2 | 121 | 194 | 61 (24 %) | 57 (22 %) |
| FD003 | 100 | 6 | 43 | 78 | 75,3 | 115 | 145 | 20 (20 %) | 15 (15 %) |
| FD004 | 248 | 6 | 36 | 88 | 86,6 | 127 | 195 | 53 (21 %) | 67 (27 %) |

Cómo leerlo: *RUL ≤ 30* son los motores que ya están cerca del fallo (donde una alarma tiene que acertar). *RUL > 125* son motores casi nuevos: ahí es normal **recortar la RUL** a un techo (~125), porque un motor sano no da pistas de cuánto le queda.

## 5. El archivo `x.txt`

`x.txt` tiene 218 números y coinciden uno a uno con las 218 primeras líneas de `RUL_FD002.txt` (que tiene 259). Es una copia recortada que se coló en el zip de Kaggle: no aporta nada y se ignora.
