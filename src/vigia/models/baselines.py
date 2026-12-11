"""Modelos de referencia (baselines): lo mínimo que hay que superar.

Todos se usan igual:

    model.fit(X, rul)      # X: filas crudas de motores de entrenamiento
    model.predict(X)       # X: filas crudas de cualquier motor

``X`` son los datos tal como salen del lector, sin la columna ``rul``. Cada
modelo prepara dentro lo que necesita, así que todo lo que "aprende" (medias
por régimen, sensores descartados...) sale solo de los motores de ``fit``.

La RUL se recorta a 125 ciclos al entrenar y las predicciones se limitan a
[0, 125].
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from vigia.evaluation.splits import RUL_CAP, cap_rul
from vigia.features import FeatureBuilder


class _Baseline:
    """Parte común: recortar el objetivo y limitar las predicciones."""

    def __init__(self, cap: int = RUL_CAP):
        self.cap = cap

    def fit(self, X: pd.DataFrame, rul) -> _Baseline:
        if len(X) != len(rul):
            raise ValueError("X y rul no tienen la misma longitud.")
        self._fit(X, cap_rul(rul, self.cap))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return np.clip(self._predict(X), 0, self.cap)


class ConstantBaseline(_Baseline):
    """Responde siempre lo mismo: la mediana de la RUL de entrenamiento."""

    def _fit(self, X, y):
        self.value_ = float(np.median(y))

    def _predict(self, X):
        return np.full(len(X), self.value_)


class AgeBaseline(_Baseline):
    """Mantenimiento por calendario: vida típica menos ciclos de uso.

    La vida típica es la mediana de lo que duraron los motores de
    entrenamiento (que llegan todos hasta el fallo). No mira ningún sensor.
    Si un motor supera la vida típica, predice 0.
    """

    def _fit(self, X, y):
        self.typical_life_ = float(X.groupby("unit")["cycle"].max().median())

    def _predict(self, X):
        return self.typical_life_ - X["cycle"].to_numpy(dtype=float)


class RidgeBaseline(_Baseline):
    """Regresión lineal con freno (Ridge) sobre las variables de sensores.

    Suma cada variable por un peso. El freno (``alpha``) evita pesos enormes
    cuando hay sensores que dicen casi lo mismo. ``alpha`` es fijo: no se ha
    buscado el valor que da mejor nota. No recibe la edad del motor, para
    medir qué aportan los sensores por sí solos.
    """

    def __init__(self, alpha: float = 1.0, window: int = 30, cap: int = RUL_CAP):
        super().__init__(cap)
        self.alpha = alpha
        self.window = window

    def _fit(self, X, y):
        self.features_ = FeatureBuilder(window=self.window)
        self.model_ = make_pipeline(StandardScaler(), Ridge(alpha=self.alpha))
        self.model_.fit(self.features_.fit_transform(X), y)

    def _predict(self, X):
        return self.model_.predict(self.features_.transform(X))


# Nombre que sale en las tablas -> cómo crear el modelo, siempre desde cero.
BASELINES = {
    "constante": ConstantBaseline,
    "edad": AgeBaseline,
    "ridge": RidgeBaseline,
}
