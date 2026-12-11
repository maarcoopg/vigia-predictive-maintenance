import math

import numpy as np
import pytest

from vigia.evaluation import metrics as m


def test_mae_y_rmse_a_mano():
    # errores: +3 y -4
    assert m.mae([10, 10], [13, 6]) == pytest.approx(3.5)
    assert m.rmse([10, 10], [13, 6]) == pytest.approx(math.sqrt(12.5))


def test_nasa_score_a_mano_y_asimetrico():
    tarde = m.nasa_score([50], [60])
    pronto = m.nasa_score([50], [40])
    assert tarde == pytest.approx(math.e - 1)
    assert pronto == pytest.approx(math.exp(10 / 13) - 1)
    assert tarde > pronto
    assert m.nasa_score([5], [5]) == 0
    assert m.nasa_score([50, 50], [60, 40], "mean") == pytest.approx((tarde + pronto) / 2)
    with pytest.raises(ValueError):
        m.nasa_score([1], [1], "max")


def test_cobertura_incluye_bordes():
    assert m.interval_coverage([1, 2, 3, 4], [1, 0, 4, 0], [5, 2, 5, 3]) == 0.5
    with pytest.raises(ValueError):
        m.interval_coverage([1], [2], [0])


def test_error_por_tramo():
    df = m.error_by_rul_bin([0, 29, 30, 125], [2, 25, 30, 115]).set_index("bin")
    assert df["n"].tolist() == [2, 1, 0, 1]
    assert df.loc["0-29", "mae"] == 3
    assert df.loc["0-29", "bias"] == -1
    assert math.isnan(df.loc["60-89", "mae"])
    assert df.loc["90-125", "bias"] == -10
    with pytest.raises(ValueError):
        m.error_by_rul_bin([126], [100])


def test_resumen_por_motor():
    # motor 1: tres filas sin error; motor 2: una fila con error 8
    s = m.summarize([10] * 4, [10, 10, 10, 18], units=[1, 1, 1, 2])
    assert s["mae"] == 2 and s["mae_unit_mean"] == 4
    assert s["n"] == 4 and s["bias"] == 2


@pytest.mark.parametrize("t,p", [([], []), ([1], [1, 2]), ([np.nan], [1]), ([1], [np.inf])])
def test_entradas_invalidas(t, p):
    with pytest.raises(ValueError):
        m.mae(t, p)
