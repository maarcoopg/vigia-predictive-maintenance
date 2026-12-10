"""Tests básicos del lector de C-MAPSS.

Necesitan los datos crudos en data/raw/ (no se suben al repo). Si no están,
los tests se saltan en lugar de fallar, para que el repo funcione sin datos.
"""

import pytest

from vigia.data.load import (
    CMAPS_DIR,
    COLUMNS,
    ZIP_PATH,
    load_test,
    load_test_rul,
    load_test_with_rul,
    load_train,
    verify_zip,
)

pytestmark = pytest.mark.skipif(
    not (CMAPS_DIR / "train_FD001.txt").exists(),
    reason="Faltan los datos crudos en data/raw/CMaps (ver README)",
)

# Motores esperados (train, test) según los archivos.
EXPECTED_UNITS = {"FD001": (100, 100), "FD004": (249, 248)}


@pytest.mark.parametrize("subset", ["FD001", "FD004"])
def test_formas_y_columnas(subset):
    train = load_train(subset)
    test = load_test(subset)
    n_train, n_test = EXPECTED_UNITS[subset]
    assert list(train.columns) == [*COLUMNS, "rul"]
    assert list(test.columns) == COLUMNS
    assert train["unit"].nunique() == n_train
    assert test["unit"].nunique() == n_test
    assert len(load_test_rul(subset)) == n_test


@pytest.mark.parametrize("subset", ["FD001", "FD004"])
def test_sin_nan(subset):
    assert not load_train(subset).isna().any().any()
    assert not load_test_with_rul(subset).isna().any().any()


@pytest.mark.parametrize("subset", ["FD001", "FD004"])
def test_rul_train_no_negativa_y_llega_a_cero(subset):
    train = load_train(subset)
    assert (train["rul"] >= 0).all()
    # En el último ciclo de cada motor la RUL es exactamente 0 (ahí falla).
    ultimo = train.loc[train.groupby("unit")["cycle"].idxmax()]
    assert (ultimo["rul"] == 0).all()
    # Y la RUL baja de uno en uno: ciclos consecutivos empezando en 1.
    for _, g in train.groupby("unit"):
        assert g["cycle"].tolist() == list(range(1, len(g) + 1))


def test_rul_test_coincide_con_archivo():
    test = load_test_with_rul("FD001")
    rul = load_test_rul("FD001").set_index("unit")["rul_final"]
    ultimo = test.loc[test.groupby("unit")["cycle"].idxmax()].set_index("unit")
    assert (ultimo["rul"] == rul).all()
    assert (test["rul"] > 0).all()


def test_subconjunto_invalido():
    with pytest.raises(ValueError):
        load_train("FD009")


@pytest.mark.skipif(not ZIP_PATH.exists(), reason="Falta el zip original")
def test_sha256_zip():
    verify_zip()


def test_sha256_detecta_zip_distinto(tmp_path):
    falso = tmp_path / "falso.zip"
    falso.write_bytes(b"no soy el zip")
    with pytest.raises(ValueError):
        verify_zip(falso)
