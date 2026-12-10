# vigia

**Mantenimiento predictivo con datos de sensores en replay.**

vigia estima la vida útil restante (RUL, *Remaining Useful Life*) de motores turbofán a partir de sus sensores y lo presenta como un panel de planta que reproduce datos reales grabados ciclo a ciclo. El objetivo es comparar, en euros, el mantenimiento correctivo, el preventivo y el predictivo con una evaluación sin fugas de datos.

Estado: **fase 0, reconocimiento de datos.** Resumen del dataset en [`docs/datos.md`](docs/datos.md).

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
pytest                          # tests del lector
```

## Estructura

```
src/vigia/data/load.py      lector de train/test/RUL y verificación del zip
src/vigia/data/profile.py   perfilado del dataset -> docs/datos.md
tests/                      tests (se saltan si no hay datos)
docs/                       documentación
data/raw/                   datos crudos (fuera de git)
```

## Atribución

Datos: A. Saxena, K. Goebel, D. Simon y N. Eklund, *"Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation"*, Proceedings of the 1st International Conference on Prognostics and Health Management (PHM08), Denver CO, 2008. NASA Ames Prognostics Center of Excellence (PCoE), Prognostics Data Repository.

Los datos se usan con fines de investigación y demostración; en este repositorio solo se publican código y resultados derivados.
