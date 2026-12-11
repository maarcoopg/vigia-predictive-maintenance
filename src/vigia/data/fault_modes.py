"""¿Hay dos formas de fallar en FD004? Comprobación sencilla con train.

En ``docs/datos.md`` se vio que en FD004 los sensores s15, s20 y s21 parecen
no seguir al desgaste y que s7 y s12 cambian de signo respecto a FD001.
Hipótesis: hay dos modos de fallo que mueven esos sensores en sentidos
opuestos y, al mezclarlos, la correlación se cancela.
"""

from __future__ import annotations

import pandas as pd

from vigia.features import FeatureBuilder

SUSPECT_SENSORS = ["s7", "s12", "s15", "s20", "s21"]


def end_of_life_shift(
    train: pd.DataFrame, start_cycles: int = 30, end_cycles: int = 20
) -> pd.DataFrame:
    """Cuánto se ha movido cada sensor al final de la vida de cada motor.

    Media de los últimos ``end_cycles`` ciclos menos media de los primeros
    ``start_cycles``, con los sensores normalizados por régimen. Devuelve una
    fila por motor. Positivo = el sensor sube con el desgaste.

    Es un análisis descriptivo que mira la vida entera: NO sirve como variable
    de un modelo, porque usa el futuro.
    """
    z = FeatureBuilder().fit(train).normalize(train)[SUSPECT_SENSORS]
    unit = train["unit"]
    start = z[train["cycle"] <= start_cycles].groupby(unit).mean()
    end = z[train["rul"] < end_cycles].groupby(unit).mean()
    return end - start


def summarize_shift(shift: pd.DataFrame) -> dict:
    """Reparte los motores según si s15 sube o baja, y resume cada grupo."""
    up = shift["s15"] > 0
    return {
        "n_s15_sube": int(up.sum()),
        "n_s15_baja": int((~up).sum()),
        "min_abs_s15": float(shift["s15"].abs().min()),
        "media_si_s15_sube": shift[up].mean().to_dict() if up.any() else None,
        "media_si_s15_baja": shift[~up].mean().to_dict() if (~up).any() else None,
    }
