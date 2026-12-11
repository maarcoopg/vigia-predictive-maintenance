"""Comprobaciones rápidas con motores simulados pequeños."""

import numpy as np
import pandas as pd
import pytest

from vigia.data.load import SENSOR_COLS
from vigia.evaluation.splits import unit_kfold
from vigia.models.anomaly import HealthyDetector, causal_median, sustained_alert
from vigia.run_anomaly import cross_validate, summarize, representative_unit, robustness_check


@pytest.fixture
def sample():
    rng = np.random.default_rng(7)
    n_units, cycles = 15, 45
    unit = np.repeat(np.arange(1, n_units + 1), cycles)
    cycle = np.tile(np.arange(1, cycles + 1), n_units)
    regime = cycle % 2
    df = pd.DataFrame({"unit": unit, "cycle": cycle, "op1": regime * 10,
                       "op2": 0.0, "op3": 100.0, "rul": cycles - cycle})
    for sensor in SENSOR_COLS:
        df[sensor] = rng.normal(size=len(df)) + regime * 5 + np.maximum(cycle - 30, 0) / 3
    return df


def assert_same_fit(a, b):
    pd.testing.assert_frame_equal(a.normalizer_.mean_, b.normalizer_.mean_)
    pd.testing.assert_frame_equal(a.normalizer_.std_, b.normalizer_.std_)
    np.testing.assert_array_equal(a.covariance_.covariance_, b.covariance_.covariance_)
    np.testing.assert_array_equal(a.covariance_.location_, b.covariance_.location_)
    assert a.threshold_ == b.threshold_


def test_future_and_order(sample):
    model = HealthyDetector().fit(sample[sample.unit <= 10])
    X = sample[sample.unit > 10].copy()
    baseline = model.score_samples(X)
    changed = X.copy()
    changed.loc[(changed.unit == 11) & (changed.cycle > 20), SENSOR_COLS] += 500
    past = (X.unit != 11) | (X.cycle <= 20)
    np.testing.assert_array_equal(baseline[past], model.score_samples(changed)[past])
    shuffled = X.sample(frac=1, random_state=4)
    pd.testing.assert_frame_equal(model.contributions(X).sort_index(),
                                  model.contributions(shuffled).sort_index())
    raw = model.raw_score_samples(X)
    np.testing.assert_allclose(model.contributions(X).sum(axis=1), raw)
    np.testing.assert_allclose(baseline, causal_median(X, raw))
    one = X.iloc[[10]]
    pd.testing.assert_frame_equal(model.contributions(one), model.contributions(X).loc[one.index])
    prefix = X[X.cycle <= 20]
    np.testing.assert_allclose(model.score_samples(prefix), baseline[X.cycle <= 20])


def test_validation_does_not_change_fit_or_threshold(sample):
    tr, va = next(unit_kfold(sample.unit, n_splits=5, seed=42))
    baseline = HealthyDetector().fit(sample.iloc[tr])
    changed = sample.copy()
    changed.loc[va, SENSOR_COLS] *= 100
    changed.loc[va, "rul"] = -100
    other = HealthyDetector().fit(changed.iloc[tr])
    assert_same_fit(baseline, other)
    _, original_folds = cross_validate(sample)
    _, changed_folds = cross_validate(changed)
    assert original_folds[0] == changed_folds[0]


def test_only_healthy_and_no_labels(sample):
    baseline = HealthyDetector().fit(sample)
    changed = sample.copy()
    changed.loc[changed.cycle > 30, SENSOR_COLS] += 1000
    changed = changed.drop(columns="rul")
    other = HealthyDetector().fit(changed)
    assert_same_fit(baseline, other)


def test_calibration_disjoint_and_normalization_frozen(sample):
    model = HealthyDetector().fit(sample)
    assert not set(model.fit_units_) & set(model.calibration_units_)
    assert set(model.fit_units_) | set(model.calibration_units_) == set(sample.unit)
    expected = sample[sample.unit.isin(model.fit_units_) & (sample.cycle <= 30)]
    np.testing.assert_allclose(model.normalizer_.mean_.iloc[0],
                               expected[expected.op1 == 0][SENSOR_COLS].mean())
    calibration = sample[sample.unit.isin(model.calibration_units_) & (sample.cycle <= 30)]
    assert model.threshold_ == np.nanquantile(model.score_samples(calibration), 0.99)
    changed = sample.copy()
    changed.loc[changed.unit.isin(model.calibration_units_), SENSOR_COLS] += 50
    other = HealthyDetector().fit(changed)
    pd.testing.assert_frame_equal(model.normalizer_.mean_, other.normalizer_.mean_)
    np.testing.assert_array_equal(model.covariance_.covariance_, other.covariance_.covariance_)
    assert model.threshold_ != other.threshold_


def test_confirmation_and_gaps():
    X = pd.DataFrame({"unit": [1] * 13 + [2] * 5,
                      "cycle": list(range(1, 14)) + [1, 2, 4, 5, 6]})
    scores = [2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 0, 0, 0] + [2] * 5
    alert = sustained_alert(X, scores, threshold=1, k=5)
    np.testing.assert_array_equal(np.flatnonzero(alert), [9, 10, 11, 12])
    assert X.loc[np.flatnonzero(alert)[0], "cycle"] == 10


def test_determinism(sample):
    a = HealthyDetector().fit(sample)
    b = HealthyDetector().fit(sample.sample(frac=1, random_state=3))
    assert_same_fit(a, b)
    np.testing.assert_array_equal(a.predict(sample), b.predict(sample))
    first, folds = cross_validate(sample)
    second, other_folds = cross_validate(sample)
    pd.testing.assert_frame_equal(first, second)
    assert folds == other_folds
    for fold in folds:
        assert not set(fold["validation_units"]) & (set(fold["fit_units"]) | set(fold["calibration_units"]))


def test_metric_denominators_and_median():
    rows = pd.DataFrame({"unit": [1, 2, 3, 4], "cycle": [10] * 4,
                         "rul": [0, 10, 130, 40], "fold": [0] * 4,
                         "score": [2, 2, 2, 0], "alert": [True, True, True, False]})
    result = summarize(rows, [{"fold": 0, "threshold": 1}])
    assert result["before_failure_pct"] == 50
    assert result["late_among_alerted_pct"] == pytest.approx(200 / 3)
    assert result["early_all_units_pct"] == 25
    assert result["healthy_above_threshold_pct"] == 75
    assert result["lead_median"] == 10
    assert representative_unit(rows) == 2
    rows["alert"] = False
    assert summarize(rows, [{"fold": 0, "threshold": 1}])["lead_min"] is None
    assert representative_unit(rows) == 1


@pytest.mark.parametrize("length", [1, 2])
@pytest.mark.parametrize("magnitude", [1e6, 1e100, 1e150])
def test_short_sensor_spikes_never_confirm(sample, length, magnitude):
    """Cada posición, incluidos los ciclos 1–5, con fondo sano sin ruido."""
    model = HealthyDetector().fit(sample)
    X = sample[sample.unit == 1].copy().reset_index(drop=True)
    X["op1"] = 0
    X[SENSOR_COLS] = np.tile(model.normalizer_.mean_.iloc[0].to_numpy(), (len(X), 1))
    assert not model.predict(X).any()
    for pos in range(len(X) - length + 1):
        changed = X.copy()
        changed.loc[pos:pos + length - 1, "s16"] += magnitude
        raw = model.raw_score_samples(changed)
        assert raw[pos] > model.threshold_
        score = model.score_samples(changed)
        assert np.isnan(score[:4]).all()
        assert not model.predict(changed).any(), (length, magnitude, pos)


def test_sustained_shift_and_warmup():
    X = pd.DataFrame({"unit": [1] * 25, "cycle": np.arange(1, 26)})
    raw = np.full(len(X), 100.0)
    scores = causal_median(X, raw)
    assert np.isnan(scores[:4]).all()
    alert = sustained_alert(X, scores, threshold=1)
    assert np.flatnonzero(alert)[0] + 1 == 9
    raw[:9] = 0
    scores = causal_median(X, raw)
    alert = sustained_alert(X, scores, threshold=1)
    assert np.flatnonzero(alert)[0] + 1 == 16
    # Un hueco obliga a reunir de nuevo cinco ciclos completos.
    X.loc[10:, "cycle"] += 1
    assert np.isnan(causal_median(X, raw)[10:14]).all()


def test_robustness_window_and_frozen_threshold():
    X = pd.DataFrame({"unit": [1] * 20, "cycle": np.arange(1, 21),
                      "rul": np.arange(19, -1, -1), "fold": [0] * 20})
    raw = np.full(len(X), 2.0)
    raw[4] = 1000
    X["raw_score"] = raw
    X["score"] = causal_median(X, raw)
    X["alert"] = sustained_alert(X, X.score, 1)
    original = X.copy(deep=True)
    result = robustness_check(X, [{"fold": 0, "threshold": 1}])
    assert result["n_checked"] == 1
    assert result["lost_at_original_cycle"] == 0
    assert result["without_later_alert"] == 0
    assert result["details"][0] == {"unit": 1, "original_cycle": 9,
                                    "peak_cycle": 5, "replacement": 2.0,
                                    "lost_at_original_cycle": False, "new_cycle": 9}
    pd.testing.assert_frame_equal(X, original)
    X["alert"] = False
    assert robustness_check(X, [{"fold": 0, "threshold": 1}])["n_checked"] == 0
