"""Métricas de error de la RUL.

Convenio en todo el módulo: error = predicha - real.
Positivo = el modelo creía que quedaba más vida de la real (avisa TARDE).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _clean(*arrays) -> list[np.ndarray]:
    """Convierte a float y comprueba longitudes, vacíos y NaN/infinitos."""
    out = [np.asarray(a, dtype=float) for a in arrays]
    if any(a.ndim != 1 for a in out):
        raise ValueError("Se esperan vectores de una dimensión.")
    if len({len(a) for a in out}) != 1:
        raise ValueError("Los vectores no tienen la misma longitud.")
    if len(out[0]) == 0:
        raise ValueError("No hay datos que evaluar.")
    if not all(np.isfinite(a).all() for a in out):
        raise ValueError("Hay valores NaN o infinitos.")
    return out


def mae(y_true, y_pred) -> float:
    """Error absoluto medio, en ciclos."""
    t, p = _clean(y_true, y_pred)
    return float(np.mean(np.abs(p - t)))


def rmse(y_true, y_pred) -> float:
    """Raíz del error cuadrático medio: castiga más los fallos grandes."""
    t, p = _clean(y_true, y_pred)
    return float(np.sqrt(np.mean((p - t) ** 2)))


def nasa_score(y_true, y_pred, reduce: str = "sum") -> float:
    """Puntuación de la NASA (menor es mejor, 0 es perfecto).

    Es asimétrica: avisar tarde (d > 0) crece más rápido que avisar pronto,
    porque tarde significa avería y pronto solo una revisión adelantada.
    """
    t, p = _clean(y_true, y_pred)
    d = p - t
    scores = np.where(d < 0, np.expm1(-d / 13), np.expm1(d / 10))
    if reduce == "sum":
        return float(scores.sum())
    if reduce == "mean":
        return float(scores.mean())
    raise ValueError("reduce debe ser 'sum' o 'mean'.")


def interval_coverage(y_true, lo, hi) -> float:
    """Fracción de valores reales dentro de [lo, hi], bordes incluidos."""
    t, low, high = _clean(y_true, lo, hi)
    if (low > high).any():
        raise ValueError("Hay intervalos con lo > hi.")
    return float(np.mean((t >= low) & (t <= high)))


def brier(label, prob) -> float:
    """Media de (probabilidad - lo que pasó)². 0 es perfecto."""
    y, p = _clean(label, prob)
    return float(np.mean((p - y) ** 2))


def log_losses(label, prob) -> np.ndarray:
    """Pérdida logarítmica de cada fila: castiga mucho estar seguro y fallar."""
    y, p = _clean(label, prob)
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def log_loss(label, prob) -> float:
    return float(log_losses(label, prob).mean())


def calibration_table(label, prob, n_bins: int = 10) -> list[dict]:
    """Compara lo que se dice con lo que pasa, por tramos de probabilidad.

    En un modelo calibrado, de las veces que dice "70 %" falla el 70 %.
    Los tramos sin filas no salen.
    """
    y, p = _clean(label, prob)
    group = np.minimum((p * n_bins).astype(int), n_bins - 1)
    return [{"lo": g / n_bins, "hi": (g + 1) / n_bins, "n": int((group == g).sum()),
             "predicted": float(p[group == g].mean()), "observed": float(y[group == g].mean())}
            for g in np.unique(group)]


def error_by_rul_bin(y_true, y_pred, bins=(0, 30, 60, 90, 126)) -> pd.DataFrame:
    """Error según lo cerca que está el fallo. Tramos [a, b) de RUL real.

    Lo importante es acertar cuando queda poco. Los tramos vacíos salen con
    n = 0; un valor fuera de todos los tramos lanza ValueError (para no
    perder filas en silencio).
    """
    t, p = _clean(y_true, y_pred)
    if (t < bins[0]).any() or (t >= bins[-1]).any():
        raise ValueError(f"Hay RUL reales fuera de [{bins[0]}, {bins[-1]}).")
    rows = []
    for a, b in zip(bins[:-1], bins[1:]):
        e = (p - t)[(t >= a) & (t < b)]
        has = len(e) > 0
        rows.append(
            {
                "bin": f"{a}-{b - 1}",
                "n": len(e),
                "mae": float(np.abs(e).mean()) if has else np.nan,
                "rmse": float(np.sqrt((e**2).mean())) if has else np.nan,
                "bias": float(e.mean()) if has else np.nan,
            }
        )
    return pd.DataFrame(rows)


def summarize(y_true, y_pred, units=None) -> dict:
    """Resumen de métricas.

    Con ``units`` añade ``mae_unit_mean``: la media de los MAE de cada motor,
    para que los motores que vivieron más (más filas) no pesen más.
    """
    t, p = _clean(y_true, y_pred)
    out = {
        "mae": mae(t, p),
        "rmse": rmse(t, p),
        "nasa_mean": nasa_score(t, p, reduce="mean"),
        "bias": float((p - t).mean()),
        "n": len(t),
    }
    if units is not None:
        units = np.asarray(units)
        if len(units) != len(t):
            raise ValueError("units no tiene la misma longitud que los datos.")
        out["mae_unit_mean"] = float(pd.Series(np.abs(p - t)).groupby(units).mean().mean())
    return out
