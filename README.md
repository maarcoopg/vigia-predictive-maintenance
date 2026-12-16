# vigia

**Mantenimiento predictivo con datos de sensores en replay.**

**[Ver la web](https://vigia-motores.netlify.app)**

[![Panel de Vigía con un turbofán en 3D](docs/img/web.jpg)](https://vigia-motores.netlify.app)

vigia estima cuántos ciclos le quedan a un motor turbofán antes de fallar (RUL, *Remaining Useful Life*), con qué margen de error y qué sensores se apartan de lo normal. Una web lo enseña como una sala de control que reproduce, ciclo a ciclo, datos **simulados por la NASA**.

- **Riesgo de fallo:** red neuronal temporal de supervivencia. De una sola curva salen la vida restante, el intervalo y la probabilidad de fallo a 15, 30 y 50 ciclos.
- **Anomalías:** un detector aparte avisa cuando los sensores se alejan del estado sano de forma sostenida.
- **Evaluación sin trampas:** validación por motores completos, comparación con modelos más simples y resultados publicados aunque la red no gane en todo.

Detalle en [`docs/`](docs/): [datos](docs/datos.md), [modelos de referencia](docs/baselines.md), [LightGBM](docs/lightgbm.md), [anomalías](docs/anomalias.md), [red de supervivencia](docs/supervivencia.md), [ahorro](docs/ahorro.md) y [examen final](docs/examen.md).

- **Ahorro:** simulación de cinco estrategias de mantenimiento con costes ilustrativos. Con un fallo dos veces más caro que una retirada planificada y 30 vuelos para organizarla, el predictivo gasta un 44 % menos que volar hasta el fallo y un 25-34 % menos que retirar por calendario ([detalle](docs/ahorro.md)).

- **Examen final (test oficial, una sola vez):** las predicciones se congelaron y publicaron antes de leer las respuestas. LightGBM queda por delante: RMSE de 12,4 ciclos en FD001 y 14,5 en FD004 (RUL recortada a 125), frente a 15,5 y 16,8 de la red. La red no confirma en el test la ventaja de error medio que tenía en validación cruzada. Se publica tal cual ([detalle](docs/examen.md)).

## Resultados hasta ahora

Error medio (MAE) al predecir los ciclos que le quedan a cada motor, con la RUL recortada a 125. Validación cruzada de 5 folds **por motor**, media ± desviación entre folds. Estas cifras son de validación; el test oficial se usó una sola vez, al final ([examen](docs/examen.md)).

| Modelo | FD001 | FD004 |
|---|---|---|
| Constante (mediana) | 35,9 ± 0,9 | 32,3 ± 2,2 |
| Edad (mantenimiento por calendario) | 19,1 ± 4,4 | 27,0 ± 3,0 |
| Ridge sobre sensores | 12,7 ± 0,5 | 13,2 ± 1,0 |
| LightGBM sobre sensores | 8,6 ± 0,2 | 8,2 ± 0,9 |
| Red de supervivencia (mediana) | 8,0 ± 0,5 | 7,7 ± 0,6 |

Comparado motor a motor, LightGBM falla 4,2 ciclos menos que Ridge en FD001 (IC95: 3,7 a 4,8) y 5,1 menos en FD004 (4,7 a 5,5). Ridge avisa tarde cuando el fallo se acerca: con 30-59 ciclos reales por delante predice de media 17 (FD001) y 20 (FD004) ciclos de más. Con LightGBM son 4 y 6.

LightGBM da además un intervalo P10-P90, pensado para contener la RUL real el 80 % de las veces. Tras calibrarlo acierta el 83 %, pero el recorte a 125 infla esa cifra: sin contar las filas en el techo es el 80 % en FD001 y el 77 % en FD004.

Limitaciones principales de LightGBM:

- Con 60-89 ciclos reales por delante, LightGBM no mejora a Ridge (en FD004 es peor), sigue avisando unos 11 ciclos tarde y su intervalo se queda corto.
- En FD004 no acierta igual con los dos modos de fallo.
- Los errores más grandes no se reducen: la puntuación NASA de FD004 apenas cambia (10,9 frente a 11,2).

![RUL real y predicha de un motor de FD004, con el intervalo de LightGBM](docs/img/lgbm_FD004.png)

El motor de la gráfica se elige por regla (el de error mediano) y los modelos no lo vieron al entrenar.

### Red de supervivencia: riesgo de fallo

Una red neuronal temporal pequeña (convoluciones causales, tres copias de unos 15.000 parámetros, unos 44.000 en total) que no responde «quedan 40 ciclos», sino «hay un 70 % de probabilidad de fallo en los próximos 30». De la misma curva salen el riesgo a cualquier plazo de hasta 124 ciclos, la mediana y el intervalo P10-P90. Los motores a los que les quedan 125 ciclos o más se tratan como censurados: «aguanta al menos 125».

Motor a motor frente a LightGBM, con los mismos folds:

- **Vida restante: resultado mixto.** Su error medio es medio ciclo menor (IC95: 0,03 a 0,89 en FD001; 0,29 a 0,73 en FD004), pero sus errores grandes son peores: RMSE por motor 0,59 y 0,42 ciclos mayor. También falla más con 60-89 ciclos reales por delante. Parte de la ventaja puede venir de que promedia tres redes.
- **Riesgo a 30 ciclos: sin diferencia concluyente** con un LightGBM clasificador entrenado solo para esa pregunta (Brier 0,016 y 0,016 en FD001; 0,018 y 0,018 en FD004).
- **Intervalo**: sin corrección posterior cubre el 84 % de las filas por debajo del techo, algo más del 80 % buscado. Con 60-89 ciclos reales baja al 77-78 %.

Lo que aporta no es más precisión, sino un único modelo de riesgo coherente y fácil de llevar a un panel: se exporta a ONNX (unos 200 KB, en [`reports/models/`](reports/models/)). Esos archivos se entrenaron con todos los motores de train, así que no sirven para medir el error sobre ellos.

![Riesgo de fallo de un motor de FD004 a 15, 30 y 50 ciclos](docs/img/survival_riesgo_FD004.png)

### Detector de anomalías

Compara los sensores con los de motores al principio de su vida y avisa si el cambio se mantiene varios ciclos. No estima cuánto queda ni qué pieza falla.

| | FD001 | FD004 |
|---|---|---|
| Motores avisados antes del fallo | 99 de 100 | 249 de 249 |
| Antelación mediana (ciclos) | 41 | 59 |
| Avisos con menos de 20 ciclos de margen | 34 % | 5 % |
| Avisos muy tempranos (más de 125 ciclos antes) | 1 % | 11 % |

Limitaciones: supone que los 30 primeros ciclos son sanos, y como todos los motores simulados acaban fallando no se puede medir bien la tasa de falsas alarmas. El método se corrigió una vez tras ver la validación (detalle en [`docs/anomalias.md`](docs/anomalias.md)), así que estas cifras no son una evaluación independiente.

## Datos

Se usa **NASA C-MAPSS** (subconjuntos FD001 y FD004): motores simulados que funcionan desde nuevos hasta fallar, con 3 ajustes de operación y 21 sensores por ciclo.

El crudo **no se incluye en este repositorio ni se redistribuye**. Para reproducir el proyecto:

1. Descarga el zip de Kaggle: <https://www.kaggle.com/datasets/behrad3d/nasa-cmaps> (requiere iniciar sesión; la descarga directa del repositorio de NASA no está disponible actualmente).
2. Guárdalo como `data/raw/nasa-cmaps.zip`.
3. Descomprímelo en `data/raw/` para que quede `data/raw/CMaps/train_FD001.txt`, etc.
4. Comprueba que es el mismo archivo (sha256 `bb97bc5e283c38b869b227fcfda17772148113dd90b4d6fe0277864fd23e6c1a`):

   ```bash
   python -c "from vigia.data.load import verify_zip; verify_zip()"
   ```

## Instalación y uso

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (en Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
pip install -e .

python -m vigia.data.profile    # regenera docs/datos.md
python -m vigia.run_baselines   # regenera docs/baselines.md y sus gráficas
python -m vigia.run_lgbm        # regenera docs/lightgbm.md y sus gráficas (varios minutos)
python -m vigia.run_anomaly     # regenera docs/anomalias.md y sus gráficas
python -m vigia.run_costs       # regenera docs/ahorro.md (después de run_survival y run_anomaly)
python -m vigia.run_test predecir  # congela el test; después, una sola vez: python -m vigia.run_test puntuar (--solo-informe regenera el informe)
pytest                          # tests
```

La red de supervivencia necesita dependencias aparte (PyTorch, ONNX). Basta la versión CPU; sin ellas, sus tests se saltan y lo demás funciona igual:

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e .[survival]      # probado con torch 2.15, onnx 1.23 y onnxruntime 1.32

python -m vigia.run_survival    # regenera docs/supervivencia.md y los ONNX (alrededor de 1 hora en CPU; después de run_lgbm)
```

La web (React, TypeScript y Three.js, Node 22) lee los JSON de `web/public/data/`:

```bash
python -m vigia.export_web      # regenera esos JSON (después de run_lgbm, run_anomaly y run_survival)
cd web
npm ci
npm run dev
npm test                        # textos y páginas de la versión en inglés
```

En inglés está en las mismas rutas con el prefijo `/en` ([versión en inglés](https://vigia-motores.netlify.app/en)). Los textos de los dos idiomas están en `web/src/i18n/`.

Enseña 12 motores elegidos por una regla fija según el error del modelo, para incluir también los que predice peor. Todas las predicciones son de validación: el modelo no vio esos motores al entrenarse.

## Estructura

```
src/vigia/data/load.py      lector de train/test/RUL y verificación del zip
src/vigia/data/profile.py   perfilado del dataset -> docs/datos.md
src/vigia/data/fault_modes.py  comprobación de los dos modos de fallo
src/vigia/features/         variables por motor, sin mirar el futuro
src/vigia/models/           modelos de referencia, LightGBM, red de supervivencia y detector
src/vigia/evaluation/       reparto por motores y métricas
src/vigia/evaluation_compare.py  comparación de dos modelos motor a motor
src/vigia/run_baselines.py  evaluación -> docs/baselines.md
src/vigia/run_lgbm.py       evaluación -> docs/lightgbm.md
src/vigia/run_anomaly.py    evaluación -> docs/anomalias.md
src/vigia/run_survival.py   evaluación -> docs/supervivencia.md (gráficas y texto en report_survival.py)
src/vigia/costs.py          simulación económica -> docs/ahorro.md (run_costs.py)
src/vigia/export_web.py     datos del replay -> web/public/data/
web/                        la web: vistas de planta, máquina y alarmas, y motor 3D
reports/                    resultados en JSON
reports/models/             red de supervivencia en ONNX y su normalización
tests/                      tests (los que usan el crudo se saltan si falta)
docs/                       documentación
data/raw/                   datos crudos (fuera de git)
```

## Atribución

Datos: A. Saxena, K. Goebel, D. Simon y N. Eklund, *"Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation"*, Proceedings of the 1st International Conference on Prognostics and Health Management (PHM08), Denver CO, 2008. NASA Ames Prognostics Center of Excellence (PCoE), Prognostics Data Repository.

Los datos se usan con fines de investigación y demostración; en este repositorio solo se publican código y resultados derivados.
