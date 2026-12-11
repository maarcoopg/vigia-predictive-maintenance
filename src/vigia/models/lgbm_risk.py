"""LightGBM que responde "¿falla en los próximos h ciclos?" con una probabilidad.

Es el rival justo de la red de supervivencia en esa pregunta: se entrena
solo para ella, con las mismas variables y la misma forma de elegir
hiperparámetros que ``LightGBMRul``. Si la red no lo iguala, su riesgo no
aporta precisión.

Cada horizonte necesita su propio modelo; nada obliga a que el riesgo a 50
ciclos salga mayor que el riesgo a 30.
"""

from __future__ import annotations

from collections.abc import Sequence

import lightgbm as lgb
import numpy as np
import pandas as pd

from vigia.evaluation.metrics import log_loss
from vigia.evaluation.splits import unit_kfold
from vigia.features import FeatureBuilder
from vigia.models.lgbm import FIXED_PARAMS, LEAVES_GRID

# Empieza más abajo que en LightGBMRul: al clasificar, demasiados árboles
# estropean antes las probabilidades que el acierto.
RISK_TREES_GRID = (25, 50, 100, 200, 400, 800)


class LightGBMRisk:
    """P(RUL <= horizon). Promedia varias semillas, igual que la red."""

    def __init__(
        self,
        horizon: int = 30,
        leaves_grid: Sequence[int] = LEAVES_GRID,
        trees_grid: Sequence[int] = RISK_TREES_GRID,
        seeds: Sequence[int] = (42, 43, 44),
        n_inner: int = 4,
        window: int = 30,
        seed: int = 42,
        num_threads: int = 4,
    ):
        self.horizon = horizon
        self.leaves_grid = tuple(leaves_grid)
        self.trees_grid = tuple(sorted(trees_grid))
        self.seeds = tuple(seeds)
        self.n_inner = n_inner
        self.window = window
        self.seed = seed
        self.num_threads = num_threads

    def _train(self, features, label, leaves: int, trees: int, seed: int) -> lgb.Booster:
        params = {
            **FIXED_PARAMS,
            "objective": "binary",
            "num_leaves": leaves,
            "seed": seed,
            "deterministic": True,
            "force_row_wise": True,
            "num_threads": self.num_threads,
            "verbosity": -1,
        }
        return lgb.train(params, lgb.Dataset(features, label=label), num_boost_round=trees)

    def fit(self, X: pd.DataFrame, rul) -> LightGBMRisk:
        if len(X) != len(rul):
            raise ValueError("X y rul no tienen la misma longitud.")
        label = (np.asarray(rul) <= self.horizon).astype(int)
        oof = {(leaves, trees): np.empty(len(X))
               for leaves in self.leaves_grid for trees in self.trees_grid}
        for tr, va in unit_kfold(X["unit"], n_splits=self.n_inner, seed=self.seed):
            builder = FeatureBuilder(window=self.window).fit(X.iloc[tr])
            train, val = builder.transform(X.iloc[tr]), builder.transform(X.iloc[va])
            for leaves in self.leaves_grid:
                booster = self._train(train, label[tr], leaves, self.trees_grid[-1], self.seed)
                for trees in self.trees_grid:
                    oof[leaves, trees][va] = booster.predict(val, num_iteration=trees)
        self.inner_scores_ = [{"num_leaves": leaves, "n_trees": trees,
                               "log_loss": log_loss(label, p)}
                              for (leaves, trees), p in oof.items()]
        best = min(self.inner_scores_, key=lambda s: s["log_loss"])
        self.params_ = {k: best[k] for k in ("num_leaves", "n_trees")}

        self.features_ = FeatureBuilder(window=self.window).fit(X)
        F = self.features_.transform(X)
        self.models_ = [self._train(F, label, best["num_leaves"], best["n_trees"], seed)
                        for seed in self.seeds]
        return self

    def predict_risk(self, X: pd.DataFrame) -> np.ndarray:
        F = self.features_.transform(X)
        return np.mean([model.predict(F) for model in self.models_], axis=0)
