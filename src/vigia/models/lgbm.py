"""LightGBM con tres respuestas: P10, P50 y P90.

LightGBM suma muchos árboles de decisión pequeños; cada uno corrige lo que
fallan los anteriores. Se entrena uno por cuantil:

- **P50**: la predicción central. La mitad de las veces quedará más vida y la
  otra mitad, menos.
- **P10** y **P90**: los bordes del intervalo. Entre ellos debería caer la
  RUL real el 80 % de las veces.

Se usa igual que los modelos de referencia:

    model.fit(X, rul)            # X: filas crudas de motores de entrenamiento
    model.predict(X)             # P50
    model.predict_interval(X)    # tabla con p10, p50 y p90

Recibe las mismas variables que Ridge (tampoco ve la edad del motor), así que
la diferencia entre ambos se debe al modelo y no a los datos.

Todo se aprende dentro de ``fit`` y solo con los motores que recibe. Para
elegir hiperparámetros y calibrar el intervalo se vuelve a repartir ESOS
motores en folds internos: cada uno lo predice un modelo que no lo ha visto.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import lightgbm as lgb
import numpy as np
import pandas as pd

from vigia.evaluation.splits import RUL_CAP, unit_kfold
from vigia.features import FeatureBuilder
from vigia.models.baselines import _Baseline

QUANTILES = {"p10": 0.1, "p50": 0.5, "p90": 0.9}

# Fijados de antemano, sin probar alternativas.
FIXED_PARAMS = {
    "learning_rate": 0.05,
    "min_data_in_leaf": 100,
    "feature_fraction": 0.5,
    "lambda_l2": 1.0,
}
# Rejilla: tamaño de cada árbol x número de árboles. Se elige dentro de fit.
LEAVES_GRID = (7, 15, 31)
TREES_GRID = (100, 200, 400, 800)

# El intervalo se calibra por separado según la RUL PREDICHA (la real no se
# conoce al predecir): un motor sano y uno gastado no se equivocan igual.
CALIBRATION_EDGES = (30, 60, 90)
MIN_CALIBRATION_UNITS = 10


def conformal_shift(excess, tail: float) -> float:
    """Cuánto hay que mover un borde para que solo se escape ``tail``.

    ``excess`` es, en cada fila de calibración, cuántos ciclos se queda la RUL
    real fuera del borde (negativo si está dentro).
    """
    excess = np.sort(np.asarray(excess, dtype=float))
    n = len(excess)
    if n == 0:
        raise ValueError("No hay filas de calibración.")
    # El "+ 1" es la corrección de muestra finita del método conformal.
    rank = min(int(np.ceil((n + 1) * (1 - tail))), n)
    return float(excess[rank - 1])


class _QuantileTrees:
    """Un modelo LightGBM para un cuantil, arrancando desde la media.

    Por defecto LightGBM arranca desde el cuantil que busca. Aquí eso falla:
    con la RUL recortada, el cuantil 90 (y a veces la mediana) es justo el
    techo, 125. Ninguna fila queda por encima, todas "empujan" igual, no hay
    división que mejore nada y el modelo responde siempre 125. Con la media
    como punto de partida hay filas a los dos lados y aprende con normalidad.
    """

    def __init__(self, params: Mapping, trees: int):
        self.params = dict(params)
        self.trees = trees

    def fit(self, F: pd.DataFrame, y) -> _QuantileTrees:
        self.start_ = float(np.mean(y))
        data = lgb.Dataset(F, label=y, init_score=np.full(len(y), self.start_))
        self.booster_ = lgb.train(self.params, data, num_boost_round=self.trees)
        return self

    def predict(self, F: pd.DataFrame, trees: int | None = None) -> np.ndarray:
        return self.start_ + self.booster_.predict(F, num_iteration=trees)

    def contributions(self, F: pd.DataFrame) -> np.ndarray:
        """Aportación de cada variable (SHAP), sin la columna del punto de partida."""
        return self.booster_.predict(F, pred_contrib=True)[:, :-1]


class LightGBMRul(_Baseline):
    """Tres modelos LightGBM (P10, P50, P90) con ajuste interno por motor."""

    def __init__(
        self,
        leaves_grid: Sequence[int] = LEAVES_GRID,
        trees_grid: Sequence[int] = TREES_GRID,
        n_inner: int = 4,
        window: int = 30,
        seed: int = 42,
        num_threads: int = 4,
        cap: int = RUL_CAP,
    ):
        super().__init__(cap)
        self.leaves_grid = tuple(leaves_grid)
        self.trees_grid = tuple(sorted(trees_grid))
        self.n_inner = n_inner
        self.window = window
        self.seed = seed
        self.num_threads = num_threads

    # ---------- entrenamiento ----------

    def _train(self, F: pd.DataFrame, y, quantile: float, leaves: int, trees: int) -> _QuantileTrees:
        params = {
            **FIXED_PARAMS,
            "objective": "quantile",
            "alpha": quantile,
            "num_leaves": leaves,
            # Mismo resultado en cada ejecución: semilla, hilos y modo fijos.
            "seed": self.seed,
            "deterministic": True,
            "force_row_wise": True,
            "num_threads": self.num_threads,
            "verbosity": -1,
        }
        return _QuantileTrees(params, trees).fit(F, y)

    def _fit(self, X, y):
        y = np.asarray(y, dtype=float)
        units = X["unit"].to_numpy()

        # Folds internos: las medias por régimen también se reajustan en cada uno.
        inner = []
        for tr, va in unit_kfold(units, n_splits=self.n_inner, seed=self.seed):
            builder = FeatureBuilder(window=self.window).fit(X.iloc[tr])
            inner.append((tr, va, builder.transform(X.iloc[tr]), builder.transform(X.iloc[va])))

        self._choose_params(inner, y)
        self._calibrate(inner, y, units)

        # Modelo definitivo: con todos los motores de entrenamiento.
        self.features_ = FeatureBuilder(window=self.window).fit(X)
        F = self.features_.transform(X)
        self.models_ = {
            name: self._train(F, y, q, self.params_["num_leaves"], self.params_["n_trees"])
            for name, q in QUANTILES.items()
        }

    def _choose_params(self, inner, y) -> None:
        """Se queda con la combinación de menor MAE en los folds internos."""
        scores, self._inner_p50 = {}, {}
        for leaves in self.leaves_grid:
            oof = {trees: np.empty(len(y)) for trees in self.trees_grid}
            for tr, va, F_tr, F_va in inner:
                model = self._train(F_tr, y[tr], 0.5, leaves, self.trees_grid[-1])
                for trees in self.trees_grid:
                    oof[trees][va] = model.predict(F_va, trees=trees)
            for trees, pred in oof.items():
                pred = np.clip(pred, 0, self.cap)
                scores[leaves, trees] = float(np.abs(pred - y).mean())
                self._inner_p50[leaves, trees] = pred
        # A igualdad de error gana el primero, que es el más pequeño.
        best = min(scores, key=scores.get)
        self.params_ = {"num_leaves": best[0], "n_trees": best[1]}
        self.inner_scores_ = [
            {"num_leaves": leaves, "n_trees": trees, "mae": score}
            for (leaves, trees), score in scores.items()
        ]

    def _calibrate(self, inner, y, units) -> None:
        """Calcula cuánto hay que mover P10 y P90 (método conformal, CQR).

        Se mira cuánto se sale la RUL real del intervalo en motores que el
        modelo interno no ha visto. Cada borde se corrige por su lado para que
        se escape un 10 % por abajo y un 10 % por arriba.
        """
        leaves, trees = self.params_["num_leaves"], self.params_["n_trees"]
        raw = {"p50": self._inner_p50.pop((leaves, trees))}
        del self._inner_p50
        for name in ("p10", "p90"):
            raw[name] = np.empty(len(y))
            for tr, va, F_tr, F_va in inner:
                model = self._train(F_tr, y[tr], QUANTILES[name], leaves, trees)
                raw[name][va] = model.predict(F_va)
        table = self._tidy(pd.DataFrame(raw))

        below = (table["p10"] - y).to_numpy()
        above = (y - table["p90"]).to_numpy()
        group = self._group(table["p50"])
        rows = []
        for g in range(len(CALIBRATION_EDGES) + 1):
            mask = group == g
            # Con muy pocos motores en el grupo se usa la corrección general.
            if len(np.unique(units[mask])) < MIN_CALIBRATION_UNITS:
                mask = np.ones(len(y), dtype=bool)
            rows.append({"p10": conformal_shift(below[mask], QUANTILES["p10"]),
                         "p90": conformal_shift(above[mask], 1 - QUANTILES["p90"])})
        self.shift_ = pd.DataFrame(rows)

    # ---------- predicción ----------

    @staticmethod
    def _group(p50) -> np.ndarray:
        return np.digitize(np.asarray(p50), CALIBRATION_EDGES)

    def _tidy(self, table: pd.DataFrame) -> pd.DataFrame:
        """Limita a [0, cap] y evita que los cuantiles se crucen.

        Como cada cuantil es un modelo aparte, nada garantiza que P10 quede
        por debajo de P50. Si se cruzan, manda P50 y se ajusta el borde.
        Los bordes se redondean a décimas de ciclo: los árboles se acercan a
        125 sin llegar (124,999...) y sin redondear un motor sano quedaría
        "fuera" del intervalo por una milésima.
        """
        out = table[list(QUANTILES)].clip(0, self.cap)
        out[["p10", "p90"]] = out[["p10", "p90"]].round(1)
        out["p10"] = np.minimum(out["p10"], out["p50"])
        out["p90"] = np.maximum(out["p90"], out["p50"])
        return out

    def _predict(self, X):
        return self.models_["p50"].predict(self.features_.transform(X))

    def predict_interval(self, X: pd.DataFrame, calibrated: bool = True) -> pd.DataFrame:
        """Tabla con ``p10``, ``p50`` y ``p90``. ``p50`` es igual que ``predict``.

        Con ``calibrated=False`` devuelve el intervalo tal como sale de
        LightGBM, sin la corrección.
        """
        F = self.features_.transform(X)
        raw = {name: model.predict(F) for name, model in self.models_.items()}
        table = self._tidy(pd.DataFrame(raw, index=X.index))
        if calibrated:
            shift = self.shift_.iloc[self._group(table["p50"])]
            table["p10"] -= shift["p10"].to_numpy()
            table["p90"] += shift["p90"].to_numpy()
            table = self._tidy(table)
        return table

    def sensor_contributions(self, X: pd.DataFrame) -> pd.DataFrame:
        """Cuántos ciclos suma o resta cada sensor a la predicción P50 (SHAP).

        LightGBM reparte cada predicción entre las variables. Aquí se suman
        las tres de cada sensor (valor, media y pendiente).
        """
        F = self.features_.transform(X)
        contrib = self.models_["p50"].contributions(F)
        sensors = [name.split("_")[0] for name in F.columns]
        return pd.DataFrame(contrib, index=X.index, columns=F.columns).T.groupby(sensors).sum().T
