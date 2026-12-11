"""De sensores crudos a variables útiles para un modelo, sin fugas de datos.

Dos pasos:

1. ``fit`` (solo con motores de entrenamiento): aprende, para cada régimen de
   operación, la media y la desviación de cada sensor, y qué sensores no
   aportan nada.
2. ``transform`` (con cualquier motor): aplica lo aprendido y calcula, para
   cada ciclo t, variables que solo miran los ciclos <= t de ESE motor.
   Es lo que tendríamos en una planta real: el futuro no se conoce.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from vigia.data.load import SENSOR_COLS
from vigia.data.profile import regime_labels


class FeatureBuilder:
    """Normaliza por régimen y resume la historia reciente de cada motor.

    Por cada sensor que se conserva salen tres columnas:

    - ``sX``: valor del ciclo actual, normalizado ("a cuántas desviaciones
      está de lo habitual en este régimen").
    - ``sX_mean``: media de los últimos ``window`` ciclos. Quita ruido.
    - ``sX_slope``: pendiente de la recta que mejor se ajusta a esos ciclos:
      cuánto sube o baja el sensor por ciclo.

    Al inicio de la vida todavía no hay ``window`` ciclos. Entonces la media
    usa los que haya (en el ciclo 1 es el propio valor) y la pendiente vale 0
    hasta reunir ``min_slope_cycles``: con tan pocos puntos sería casi solo
    ruido. No se descarta ninguna fila.
    """

    def __init__(self, window: int = 30, min_slope_cycles: int = 10):
        if window < 2:
            raise ValueError("window debe ser al menos 2.")
        if not 2 <= min_slope_cycles <= window:
            raise ValueError("min_slope_cycles debe estar entre 2 y window.")
        self.window = window
        self.min_slope_cycles = min_slope_cycles

    def fit(self, df: pd.DataFrame) -> FeatureBuilder:
        """Aprende medias, desviaciones y sensores útiles. Solo con train."""
        by_regime = df.groupby(regime_labels(df))[SENSOR_COLS]
        # Un sensor que en un régimen marca siempre lo mismo no tiene
        # desviación: se deja como NaN y al normalizar valdrá 0 ("lo normal").
        varies = by_regime.nunique() > 1
        self.mean_ = by_regime.mean()
        self.std_ = by_regime.std().where(varies)
        # Sin información = constante en todos los regímenes.
        self.sensors_ = [s for s in SENSOR_COLS if varies[s].any()]
        return self

    @property
    def feature_names(self) -> list[str]:
        return [f"{s}{suffix}" for suffix in ("", "_mean", "_slope") for s in self.sensors_]

    def normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        """Cada sensor menos la media de su régimen, entre su desviación."""
        if not hasattr(self, "mean_"):
            raise RuntimeError("Hay que llamar a fit antes que a transform.")
        regimes = regime_labels(df)
        unknown = set(regimes.unique()) - set(self.mean_.index)
        if unknown:
            raise ValueError(f"Regímenes que no estaban en entrenamiento: {sorted(unknown)}")
        mean = self.mean_.loc[regimes, self.sensors_].to_numpy()
        std = self.std_.loc[regimes, self.sensors_].to_numpy()
        z = (df[self.sensors_].to_numpy(dtype=float) - mean) / std
        return pd.DataFrame(np.nan_to_num(z, nan=0.0), index=df.index, columns=self.sensors_)

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Devuelve las variables, con las mismas filas y orden que ``df``."""
        if df[[*SENSOR_COLS, "op1", "op2", "op3"]].isna().any().any():
            raise ValueError("Hay valores vacíos en los sensores o en los ajustes.")
        if df.duplicated(["unit", "cycle"]).any():
            raise ValueError("Hay ciclos repetidos dentro de un motor.")
        # Trabajamos en orden cronológico y al final devolvemos el original.
        order = np.lexsort((df["cycle"].to_numpy(), df["unit"].to_numpy()))
        ordered = df.iloc[order].reset_index(drop=True)
        unit = ordered["unit"]
        z = self.normalize(ordered)
        x = ordered["cycle"].astype(float)

        def window_sum(values):
            """Suma de los últimos ``window`` ciclos de cada motor.

            Truco para no usar bucles: suma acumulada hasta hoy menos suma
            acumulada hasta hace ``window`` ciclos.
            """
            total = values.groupby(unit).cumsum()
            return total - total.groupby(unit).shift(self.window).fillna(0.0)

        n = np.minimum(ordered.groupby("unit").cumcount() + 1, self.window)
        sum_x, sum_xx = window_sum(x), window_sum(x * x)
        sum_z, sum_xz = window_sum(z), window_sum(z.mul(x, axis=0))

        mean = sum_z.div(n, axis=0)
        # Fórmula de la pendiente por mínimos cuadrados.
        numerator = sum_xz.mul(n, axis=0) - sum_z.mul(sum_x, axis=0)
        denominator = (n * sum_xx - sum_x**2).where(n >= self.min_slope_cycles)
        slope = numerator.div(denominator, axis=0).fillna(0.0)

        out = np.empty((len(df), 3 * len(self.sensors_)))
        out[order] = np.hstack([z.to_numpy(), mean.to_numpy(), slope.to_numpy()])
        return pd.DataFrame(out, index=df.index, columns=self.feature_names)

    def fit_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        return self.fit(df).transform(df)
