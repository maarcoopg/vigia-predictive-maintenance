# vigia

**Mantenimiento predictivo con datos de sensores en replay.**

vigia estima la vida útil restante (RUL, *Remaining Useful Life*) de motores turbofán a partir de sus sensores y lo presenta como un panel de planta que reproduce, ciclo a ciclo, datos simulados por la NASA. El objetivo es comparar, en euros, el mantenimiento correctivo, el preventivo y el predictivo con una evaluación sin fugas de datos.

Estado: **fase 1, modelos de referencia.** Resumen del dataset en [`docs/datos.md`](docs/datos.md) y resultados completos en [`docs/baselines.md`](docs/baselines.md).

## Resultados de referencia

Error medio (MAE) al predecir los ciclos que le quedan a cada motor, con la RUL recortada a 125. Validación cruzada de 5 folds **por motor**, media ± desviación entre folds. El test oficial aún no se ha usado para entrenar, elegir ni evaluar modelos.

| Modelo | FD001 | FD004 |
|---|---|---|
| Constante (mediana) | 35,9 ± 0,9 | 32,3 ± 2,2 |
| Edad (mantenimiento por calendario) | 19,1 ± 4,4 | 27,0 ± 3,0 |
| Ridge sobre sensores | **12,7 ± 0,5** | **13,2 ± 1,0** |

Limitación principal: Ridge es optimista cuando el fallo se acerca. Con 30-59 ciclos reales por delante, predice de media 17 (FD001) y 20 (FD004) ciclos de más. Es lo primero que debe mejorar el siguiente modelo.

![RUL real y predicha de un motor de FD004](docs/img/baselines_FD004.png)

El motor de la gráfica se elige por regla (el de error mediano) y los modelos no lo vieron al entrenar.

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
python -m vigia.run_baselines   # regenera docs/baselines.md, reports/ y docs/img/
pytest                          # tests
```

## Estructura

```
src/vigia/data/load.py      lector de train/test/RUL y verificación del zip
src/vigia/data/profile.py   perfilado del dataset -> docs/datos.md
src/vigia/data/fault_modes.py  comprobación de los dos modos de fallo
src/vigia/features/         variables por motor, sin mirar el futuro
src/vigia/models/           modelos de referencia
src/vigia/evaluation/       reparto por motores y métricas
src/vigia/run_baselines.py  evaluación -> docs/baselines.md
reports/                    resultados en JSON
tests/                      tests (los que usan el crudo se saltan si falta)
docs/                       documentación
data/raw/                   datos crudos (fuera de git)
```

## Atribución

Datos: A. Saxena, K. Goebel, D. Simon y N. Eklund, *"Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation"*, Proceedings of the 1st International Conference on Prognostics and Health Management (PHM08), Denver CO, 2008. NASA Ames Prognostics Center of Excellence (PCoE), Prognostics Data Repository.

Los datos se usan con fines de investigación y demostración; en este repositorio solo se publican código y resultados derivados.
