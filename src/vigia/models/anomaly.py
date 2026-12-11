"""Distancia al estado sano de motores simulados, sin usar RUL."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.covariance import ShrunkCovariance

from vigia.evaluation.splits import assert_no_unit_overlap
from vigia.features import FeatureBuilder


def sustained_alert(X: pd.DataFrame, scores, threshold: float, k: int = 5) -> np.ndarray:
    """Estado persistente desde la confirmación; un hueco rompe la racha."""
    if k < 1:
        raise ValueError("k debe ser positivo.")
    scores = np.asarray(scores)
    out = np.zeros(len(X), dtype=bool)
    order = np.lexsort((X.cycle.to_numpy(), X.unit.to_numpy()))
    units, cycles = X.unit.to_numpy(), X.cycle.to_numpy()
    previous_unit, previous_cycle, streak, confirmed = None, None, 0, False
    for pos in order:
        unit, cycle = units[pos], cycles[pos]
        if unit != previous_unit:
            streak, confirmed = 0, False
        elif cycle != previous_cycle + 1:
            streak = 0
        streak = streak + 1 if scores[pos] > threshold else 0
        confirmed = confirmed or streak >= k
        out[pos] = confirmed
        previous_unit, previous_cycle = unit, cycle
    return out


def causal_median(X: pd.DataFrame, raw_scores, window: int = 5) -> np.ndarray:
    """Mediana causal; sin ventana completa consecutiva devuelve NaN.

    Los NaN no pueden iniciar ni prolongar una racha de alerta. Tras un
    hueco se esperan de nuevo window ciclos consecutivos.
    """
    if window < 1:
        raise ValueError("La ventana debe ser positiva.")
    if X.duplicated(["unit", "cycle"]).any():
        raise ValueError("Hay ciclos repetidos dentro de un motor.")
    order = np.lexsort((X.cycle.to_numpy(), X.unit.to_numpy()))
    ordered = X.iloc[order].reset_index(drop=True)
    segments = (ordered.unit.ne(ordered.unit.shift()) | ordered.cycle.diff().ne(1)).cumsum()
    raw = pd.Series(np.asarray(raw_scores, dtype=float)[order])
    smooth = raw.groupby(segments).transform(
        lambda s: s.rolling(window, min_periods=window).median())
    out = np.empty(len(X))
    out[order] = smooth.to_numpy()
    return out


class HealthyDetector:
    """Mahalanobis al cuadrado, con mediana móvil causal de 5 ciclos.

    fit separa motores de ajuste y calibración antes de mirar sensores.
    score_samples necesita la historia desde el ciclo 1; los primeros
    cuatro ciclos no tienen puntuación disponible y no cuentan para alertar.
    contributions devuelve aportes crudos con signo, sin suavizar: su suma
    es raw_score_samples, no la mediana que se usa para la alerta.
    Las correlaciones pueden producir aportes negativos. Para colorear,
    usar una escala divergente; son sensores desviados, no un diagnóstico
    de la pieza rota. Las columnas descartadas aportan cero.
    """

    def __init__(self, healthy_cycles=30, window=5, k=5, quantile=0.99,
                 calibration_fraction=0.25, shrinkage=0.1, seed=42):
        if min(healthy_cycles, window, k) < 1:
            raise ValueError("Los ciclos y las ventanas deben ser positivos.")
        if not 0 < quantile < 1 or not 0 < calibration_fraction < 1:
            raise ValueError("Cuantil y fracción deben estar entre 0 y 1.")
        if not 0 < shrinkage <= 1:
            raise ValueError("La regularización debe estar entre 0 y 1.")
        self.healthy_cycles, self.window, self.k = healthy_cycles, window, k
        self.quantile, self.calibration_fraction = quantile, calibration_fraction
        self.shrinkage, self.seed = shrinkage, seed

    def fit(self, X: pd.DataFrame):
        units = np.unique(X.unit)
        if len(units) < 2:
            raise ValueError("Se necesitan al menos dos motores.")
        shuffled = np.random.default_rng(self.seed).permutation(units)
        n_cal = min(len(units) - 1, max(1, int(np.ceil(len(units) * self.calibration_fraction))))
        self.calibration_units_ = np.sort(shuffled[:n_cal])
        self.fit_units_ = np.sort(shuffled[n_cal:])
        assert_no_unit_overlap(self.fit_units_, self.calibration_units_)
        healthy = X[X.cycle <= self.healthy_cycles].sort_values(["unit", "cycle"])
        fitting = healthy[healthy.unit.isin(self.fit_units_)]
        calibration = healthy[healthy.unit.isin(self.calibration_units_)]
        self.normalizer_ = FeatureBuilder().fit(fitting)
        self.covariance_ = ShrunkCovariance(shrinkage=self.shrinkage).fit(
            self.normalizer_.normalize(fitting).to_numpy())
        scores = self.score_samples(calibration)
        available = scores[np.isfinite(scores)]
        if not len(available):
            raise ValueError("No hay ventanas completas sanas para calibrar.")
        self.threshold_ = float(np.quantile(available, self.quantile))
        return self

    def contributions(self, X: pd.DataFrame) -> pd.DataFrame:
        """Aportes crudos por sensor del ciclo actual, sin suavizar."""
        if X.duplicated(["unit", "cycle"]).any():
            raise ValueError("Hay ciclos repetidos dentro de un motor.")
        order = np.lexsort((X.cycle.to_numpy(), X.unit.to_numpy()))
        ordered = X.iloc[order].reset_index(drop=True)
        z = self.normalizer_.normalize(ordered).to_numpy() - self.covariance_.location_
        if not np.isfinite(z).all():
            raise ValueError("Hay sensores no finitos.")
        raw = pd.DataFrame(z * (z @ self.covariance_.precision_),
                           columns=self.normalizer_.sensors_)
        out = np.empty_like(raw.to_numpy())
        out[order] = raw.to_numpy()
        return pd.DataFrame(out, index=X.index, columns=raw.columns)

    def raw_score_samples(self, X: pd.DataFrame) -> np.ndarray:
        """Distancia cruda al cuadrado: suma de los aportes por sensor."""
        return self.contributions(X).sum(axis=1).to_numpy()

    def score_samples(self, X: pd.DataFrame) -> np.ndarray:
        """Mediana causal de la distancia; NaN hasta completar la ventana."""
        return causal_median(X, self.raw_score_samples(X), self.window)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return sustained_alert(X, self.score_samples(X), self.threshold_, self.k)
