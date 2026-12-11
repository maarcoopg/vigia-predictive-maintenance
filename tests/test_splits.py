import numpy as np
import pytest

from vigia.evaluation.splits import assert_no_unit_overlap, cap_rul, unit_kfold

# 10 motores de longitud distinta, con las filas mezcladas a propósito.
UNITS = np.random.default_rng(0).permutation(np.repeat(np.arange(1, 11), np.arange(3, 13)))


def test_cap_rul():
    assert cap_rul([0, 125, 300]).tolist() == [0, 125, 125]


def test_ningun_motor_en_los_dos_lados_y_todos_validados_una_vez():
    seen_units, seen_rows = [], []
    for tr, va in unit_kfold(UNITS, 3):
        assert_no_unit_overlap(UNITS[tr], UNITS[va])
        assert len(tr) + len(va) == len(UNITS)
        seen_units += np.unique(UNITS[va]).tolist()
        seen_rows += va.tolist()
    assert sorted(seen_units) == list(range(1, 11))
    assert sorted(seen_rows) == list(range(len(UNITS)))


def test_misma_semilla_mismo_reparto():
    def vals(seed):
        return [va.tolist() for _, va in unit_kfold(UNITS, 5, seed)]

    assert vals(1) == vals(1)
    assert vals(1) != vals(2)


@pytest.mark.parametrize("n", [1, 11])
def test_n_splits_invalido(n):
    with pytest.raises(ValueError):
        list(unit_kfold(UNITS, n))


def test_detecta_solape():
    with pytest.raises(ValueError, match="Fuga"):
        assert_no_unit_overlap([1, 2], [2, 3])
