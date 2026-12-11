"""Comparar dos modelos motor a motor, con su margen de duda.

Sirve para cualquier par de modelos. Solo hace falta una tabla con las
predicciones *out-of-fold*, una fila por motor y ciclo:

    unit | rul | modelo_a | modelo_b

Comparación **emparejada**: en cada motor se resta el error de un modelo y el
del otro, así que un motor difícil lo es para los dos y no estorba.

El intervalo sale de un **bootstrap de motores**: se sortean motores con
repetición miles de veces y se mira cuánto baila la media. Se sortean motores
y no filas porque los ciclos de un mismo motor se parecen mucho; contarlos
como independientes daría un intervalo falsamente estrecho.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

N_BOOT = 10_000


def bootstrap_mean(values, n_boot: int = N_BOOT, seed: int = 42, level: float = 0.95) -> dict:
    """Media de ``values`` (uno por motor) e intervalo bootstrap percentil."""
    values = np.asarray(values, dtype=float)
    if len(values) == 0 or not np.isfinite(values).all():
        raise ValueError("Hace falta al menos un motor y ningún valor vacío.")
    rng = np.random.default_rng(seed)
    means = np.array([values[rng.integers(0, len(values), len(values))].mean()
                      for _ in range(n_boot)])
    lo, hi = np.quantile(means, [(1 - level) / 2, (1 + level) / 2])
    return {"mean": float(values.mean()), "lo": float(lo), "hi": float(hi), "n": len(values)}


def unit_errors(oof: pd.DataFrame, model: str, kind: str = "mae") -> pd.Series:
    """Error de cada motor: ``mae`` (tamaño) o ``bias`` (predicha - real)."""
    error = oof[model] - oof["rul"]
    if kind == "mae":
        error = error.abs()
    elif kind != "bias":
        raise ValueError("kind debe ser 'mae' o 'bias'.")
    return error.groupby(oof["unit"]).mean()


def compare_models(
    oof: pd.DataFrame,
    new: str,
    ref: str,
    rul_range: tuple[float, float] = (0, np.inf),
    kind: str = "mae",
    n_boot: int = N_BOOT,
    seed: int = 42,
) -> dict:
    """Diferencia ``new - ref`` por motor, con IC95. Negativo = menos que ``ref``.

    ``rul_range`` es [desde, hasta) de RUL real. Cada motor cuenta igual. Para
    ``mae``, negativo significa que ``new`` mejora; ``units_better`` es la
    fracción de motores en los que lo hace.
    """
    rows = oof[(oof["rul"] >= rul_range[0]) & (oof["rul"] < rul_range[1])]
    value_new, value_ref = unit_errors(rows, new, kind), unit_errors(rows, ref, kind)
    diff = value_new - value_ref
    out = {
        "new": float(value_new.mean()),
        "ref": float(value_ref.mean()),
        "diff": bootstrap_mean(diff, n_boot=n_boot, seed=seed),
    }
    if kind == "mae":
        out["units_better"] = float((diff < 0).mean())
    return out


def compare_groups(values_a, values_b, n_boot: int = N_BOOT, seed: int = 42) -> dict:
    """Diferencia de medias ``a - b`` entre dos grupos de motores DISTINTOS.

    Aquí no hay parejas: se sortean motores en cada grupo por su lado.
    """
    a, b = np.asarray(values_a, dtype=float), np.asarray(values_b, dtype=float)
    if not len(a) or not len(b):
        raise ValueError("Los dos grupos deben tener motores.")
    rng = np.random.default_rng(seed)
    diffs = [a[rng.integers(0, len(a), len(a))].mean() - b[rng.integers(0, len(b), len(b))].mean()
             for _ in range(n_boot)]
    lo, hi = np.quantile(diffs, [0.025, 0.975])
    return {"mean": float(a.mean() - b.mean()), "lo": float(lo), "hi": float(hi)}
