"""Pruebas del lector con archivos sintéticos, sin respuestas oficiales."""
import hashlib

import pytest

from vigia.data.load import (
    COLUMNS, load_train, load_test, load_test_rul, load_test_with_rul, verify_zip,
)


@pytest.fixture
def data_dir(tmp_path):
    for subset in ("FD001", "FD004"):
        for kind in ("train", "test"):
            rows = [" ".join(map(str, [unit, cycle, *([0.5] * 24)]))
                    for unit in (1, 2) for cycle in range(1, unit + 4)]
            (tmp_path / f"{kind}_{subset}.txt").write_text("\n".join(rows))
        (tmp_path / f"RUL_{subset}.txt").write_text("10\n20\n")
    return tmp_path


@pytest.mark.parametrize("subset", ["FD001", "FD004"])
def test_formas_y_columnas(subset, data_dir):
    train = load_train(subset, data_dir)
    test = load_test(subset, data_dir)
    assert list(train.columns) == [*COLUMNS, "rul"]
    assert list(test.columns) == COLUMNS
    assert train.unit.nunique() == test.unit.nunique() == 2
    assert len(load_test_rul(subset, data_dir)) == 2
    assert not train.isna().any().any()
    assert not test.isna().any().any()


@pytest.mark.parametrize("subset", ["FD001", "FD004"])
def test_rul_train(subset, data_dir):
    train = load_train(subset, data_dir)
    for _, g in train.groupby("unit"):
        assert g.rul.tolist() == list(reversed(range(len(g))))


@pytest.mark.parametrize("subset", ["FD001", "FD004"])
def test_rul_test(subset, data_dir):
    test = load_test_with_rul(subset, data_dir)
    assert not test.isna().any().any()
    for unit, g in test.groupby("unit"):
        assert g.rul.tolist() == [10 * unit + i for i in reversed(range(len(g)))]
    assert load_test_rul(subset, data_dir).rul_final.tolist() == [10, 20]


def test_subconjunto_invalido(data_dir):
    with pytest.raises(ValueError):
        load_train("FD009", data_dir)


def test_sha256_zip(tmp_path):
    path = tmp_path / "synthetic.zip"
    path.write_bytes(b"synthetic")
    verify_zip(path, expected=hashlib.sha256(b"synthetic").hexdigest())
    with pytest.raises(ValueError):
        verify_zip(path, expected="incorrecto")


# Comprobaciones con los archivos de la NASA, si están en data/raw (no se suben).
# Solo train y sensores del test: las respuestas oficiales (RUL_FD00x) no se abren aquí.
from vigia.data.load import CMAPS_DIR, ZIP_PATH  # noqa: E402

real = pytest.mark.skipif(not (CMAPS_DIR / "train_FD001.txt").exists(),
                          reason="Faltan los datos crudos en data/raw/CMaps (ver README)")


@real
@pytest.mark.parametrize("subset,n_train,n_test", [("FD001", 100, 100), ("FD004", 249, 248)])
def test_archivos_nasa(subset, n_train, n_test):
    train, test = load_train(subset), load_test(subset)
    assert train.unit.nunique() == n_train and test.unit.nunique() == n_test
    assert not train.isna().any().any() and not test.isna().any().any()
    ultimo = train.loc[train.groupby("unit")["cycle"].idxmax()]
    assert (ultimo.rul == 0).all() and (train.rul >= 0).all()
    for df in (train, test):
        for _, g in df.groupby("unit"):
            assert g.cycle.tolist() == list(range(1, len(g) + 1))


@pytest.mark.skipif(not ZIP_PATH.exists(), reason="Falta el zip original")
def test_sha256_zip_original():
    verify_zip()
