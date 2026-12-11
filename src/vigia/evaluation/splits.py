"""Reparto de motores entre entrenamiento y validación.

Regla de oro: se reparte por MOTORES, nunca por filas. Dos vuelos seguidos del
mismo motor son casi iguales; si uno cae en entrenamiento y el otro en
validación, el modelo "reconoce" el motor y la nota sale inflada. Eso es una
fuga de datos.
"""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np

# Techo de la RUL: un motor sano no da pistas de si le quedan 180 o 250 ciclos.
RUL_CAP = 125


def cap_rul(rul, cap: int = RUL_CAP) -> np.ndarray:
    """Recorta la RUL a ``cap`` ciclos ("le queda mucho")."""
    return np.minimum(np.asarray(rul), cap)


def unit_kfold(
    units, n_splits: int = 5, seed: int = 42
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Validación cruzada por motor.

    ``units`` es la columna ``unit`` (un valor por fila). Devuelve, para cada
    fold, las posiciones de las filas de entrenamiento y las de validación.
    Cada motor se valida exactamente una vez.
    """
    units = np.asarray(units)
    unique = np.unique(units)
    if n_splits < 2:
        raise ValueError("n_splits debe ser al menos 2.")
    if n_splits > len(unique):
        raise ValueError(f"Hay {len(unique)} motores: no salen {n_splits} folds.")
    shuffled = np.random.default_rng(seed).permutation(unique)
    for val_units in np.array_split(shuffled, n_splits):
        in_val = np.isin(units, val_units)
        yield np.flatnonzero(~in_val), np.flatnonzero(in_val)


def assert_no_unit_overlap(train_units, val_units) -> None:
    """Lanza ValueError si algún motor está a la vez en los dos lados."""
    shared = np.intersect1d(np.asarray(train_units), np.asarray(val_units))
    if len(shared):
        raise ValueError(f"Fuga de datos: motores en ambos lados: {shared[:10].tolist()}")
