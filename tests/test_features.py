"""Tests de las variables: cálculo correcto y, sobre todo, sin fugas.

Usan motores inventados, así que no necesitan los datos de la NASA.
"""

import numpy as np
import pandas as pd
import pytest

from vigia.data.load import OP_COLS, SENSOR_COLS
from vigia.features import FeatureBuilder

# Dos regímenes de operación reales del dataset.
REGIMES = np.array([[0.0, 0.0, 100.0], [25.0, 0.62, 60.0]])


def make_fleet(lives=(60, 45, 80, 52), seed=0) -> pd.DataFrame:
    """Flota inventada: s2 sube con el desgaste, s1 solo depende del régimen."""
    rng = np.random.default_rng(seed)
    parts = []
    for unit, life in enumerate(lives, start=1):
        regime = rng.integers(0, 2, life)
        ops = REGIMES[regime] + rng.normal(0, [1e-3, 1e-4, 0], (life, 3))
        sensors = rng.normal(0, 1, (life, 21)) + 100 * regime[:, None]
        cycle = np.arange(1, life + 1)
        g = pd.DataFrame(np.hstack([ops, sensors]), columns=[*OP_COLS, *SENSOR_COLS])
        g["s1"] = 500.0 + regime
        g["s2"] += 5 * cycle / life
        g.insert(0, "cycle", cycle)
        g.insert(0, "unit", unit)
        g["rul"] = life - cycle
        parts.append(g)
    return pd.concat(parts, ignore_index=True)


@pytest.fixture
def fleet():
    return make_fleet()


def test_normaliza_dentro_de_cada_regimen(fleet):
    z = FeatureBuilder().fit(fleet).normalize(fleet)
    by_regime = z.groupby(fleet["op1"].round())
    assert by_regime.ngroups == 2
    np.testing.assert_allclose(by_regime.mean(), 0, atol=1e-9)
    np.testing.assert_allclose(by_regime.std(), 1)


def test_descarta_solo_los_sensores_constantes_por_regimen(fleet):
    # s1 cambia entre regímenes, pero dentro de cada uno es fijo.
    # s3 es fijo en un régimen y varía en el otro: se conserva.
    in_first = fleet["op1"].round() == 0
    fleet.loc[in_first, "s3"] = 7.0
    fb = FeatureBuilder().fit(fleet)
    assert fb.sensors_ == [s for s in SENSOR_COLS if s != "s1"]
    features = fb.transform(fleet)
    assert (features.loc[in_first, "s3"] == 0).all()
    assert np.isfinite(features.to_numpy()).all()


def test_media_y_pendiente_coinciden_con_el_calculo_directo(fleet):
    """Compara la versión rápida con un bucle fácil de entender."""
    fb = FeatureBuilder(window=12, min_slope_cycles=5).fit(fleet)
    z, features = fb.normalize(fleet), fb.transform(fleet)
    for _, rows in fleet.groupby("unit"):
        for k in range(len(rows)):
            recent = rows.index[max(0, k - 11) : k + 1]
            y, x = z.loc[recent, "s2"], fleet.loc[recent, "cycle"]
            assert features.at[rows.index[k], "s2_mean"] == pytest.approx(y.mean())
            slope = np.polyfit(x, y, 1)[0] if len(recent) >= 5 else 0.0
            assert features.at[rows.index[k], "s2_slope"] == pytest.approx(slope, abs=1e-9)


def test_inicio_de_vida(fleet):
    features = FeatureBuilder(window=30, min_slope_cycles=10).fit_transform(fleet)
    first = fleet["cycle"] == 1
    np.testing.assert_allclose(features.loc[first, "s2_mean"], features.loc[first, "s2"])
    assert (features.loc[fleet["cycle"] < 10, "s2_slope"] == 0).all()
    assert (features.loc[fleet["cycle"] >= 10, "s2_slope"] != 0).all()


@pytest.mark.parametrize("t", [1, 9, 25, 50])
def test_cambiar_el_futuro_no_cambia_el_pasado(fleet, t):
    fb = FeatureBuilder(window=20).fit(fleet)
    past = (fleet["unit"] == 3) & (fleet["cycle"] <= t)
    future = (fleet["unit"] == 3) & (fleet["cycle"] > t)
    altered = fleet.copy()
    altered.loc[future, SENSOR_COLS] += 1e3
    before, after = fb.transform(fleet), fb.transform(altered)
    pd.testing.assert_frame_equal(before[past], after[past], check_exact=True)
    # El cambio sí se nota donde toca: si no, el test no probaría nada.
    assert not np.allclose(before[future], after[future])
    # Y da lo mismo que si el futuro no existiera.
    pd.testing.assert_frame_equal(before[past], fb.transform(fleet[~future])[past[~future]])


def test_un_motor_no_depende_de_los_demas(fleet):
    fb = FeatureBuilder().fit(fleet)
    one = fleet["unit"] == 2
    pd.testing.assert_frame_equal(fb.transform(fleet)[one], fb.transform(fleet[one]))


def test_transform_no_modifica_lo_aprendido(fleet):
    fb = FeatureBuilder().fit(fleet[fleet["unit"] <= 2])
    mean, std, sensors = fb.mean_.copy(), fb.std_.copy(), list(fb.sensors_)
    other = fleet[fleet["unit"] > 2].copy()
    other[SENSOR_COLS] *= 50
    fb.transform(other)
    pd.testing.assert_frame_equal(fb.mean_, mean)
    pd.testing.assert_frame_equal(fb.std_, std)
    assert fb.sensors_ == sensors


def test_el_orden_de_las_filas_no_importa(fleet):
    fb = FeatureBuilder().fit(fleet)
    shuffled = fleet.sample(frac=1, random_state=1)
    out = fb.transform(shuffled)
    assert out.index.equals(shuffled.index)
    pd.testing.assert_frame_equal(out.sort_index(), fb.transform(fleet))


def test_no_usa_la_rul(fleet):
    without = fleet.drop(columns="rul")
    pd.testing.assert_frame_equal(
        FeatureBuilder().fit_transform(fleet), FeatureBuilder().fit_transform(without)
    )


def test_errores_claros(fleet):
    with pytest.raises(RuntimeError):
        FeatureBuilder().transform(fleet)
    fb = FeatureBuilder().fit(fleet)
    with pytest.raises(ValueError, match="Regímenes"):
        fb.transform(fleet.assign(op1=10.0))
    with pytest.raises(ValueError, match="repetidos"):
        fb.transform(pd.concat([fleet, fleet.head(1)]))
    with pytest.raises(ValueError, match="vacíos"):
        fb.transform(fleet.assign(s2=np.nan))
