"""Comprobaciones del exportador usando exclusivamente entrenamiento y OOF."""
import json

import numpy as np
import pandas as pd
import pytest

from vigia.data.load import REPO_ROOT, load_train
from vigia.evaluation.splits import unit_kfold
from vigia.export_web import (SENSORS, STARTS, ZONES, build_export, encode,
                              read_risk, select_units, zone_values)
from vigia.models.anomaly import HealthyDetector


@pytest.fixture(scope='module')
def exported():
    return build_export()


def test_contract_and_sources(exported):
    fleet = exported['fleet.json']
    assert len(fleet['machines']) == 12
    assert fleet['schema'] == 1
    report = json.loads((REPO_ROOT / 'reports/anomaly.json').read_text(encoding='utf-8'))
    for subset in ('FD001', 'FD004'):
        oof = pd.read_parquet(REPO_ROOT / f'data/interim/oof_{subset}.parquet')
        anomaly = pd.read_parquet(REPO_ROOT / f'data/interim/anomaly_{subset}.parquet')
        risk = read_risk(REPO_ROOT / f'data/interim/oof_survival_{subset}.parquet',
                         oof.sort_values(['unit', 'cycle']).reset_index(drop=True))
        assert risk is not None
        oof = oof.merge(risk[['unit', 'cycle', 'survival', 'survival_p10', 'survival_p90']],
                        on=['unit', 'cycle'], validate='one_to_one')
        machines = [m for m in fleet['machines'] if m['subset'] == subset]
        # Independent selection calculation, with stable tie-breaking by unit.
        means = {int(u): np.mean(np.abs(g.survival - np.minimum(g.rul_uncapped, 125)))
                 for u, g in oof.groupby('unit')}
        ranked = sorted(means, key=lambda u: (means[u], u))
        positions = [int(np.floor(q * (len(ranked) - 1) + .5))
                     for q in (.05, .25, .45, .65, .85, .95)]
        assert [m['unit'] for m in machines] == [ranked[p] for p in positions]
        for i, m in enumerate(machines):
            d = exported[m['file']]
            rows = oof[oof.unit.eq(m['unit'])].sort_values('cycle')
            a = anomaly[anomaly.unit.eq(m['unit'])].sort_values('cycle')
            n = m['life']
            assert d['cycles'] == list(range(1, n + 1))
            assert m['startCycle'] == int(n * STARTS[i])
            assert m['maeRank'] == positions[i] / (len(ranked) - 1)
            for field in ('rul', 'p10', 'p50', 'p90', 'score', 'alert'):
                assert len(d[field]) == n
            for field, column in [('rul', 'rul_uncapped'), ('p10', 'survival_p10'),
                                  ('p50', 'survival'), ('p90', 'survival_p90')]:
                np.testing.assert_array_equal(d[field], rows[column])
            assert d['rul'] == list(range(n - 1, -1, -1))
            assert d['score'][:4] == [None] * 4
            np.testing.assert_allclose(np.array(d['score'], dtype=float), a.score, rtol=0, atol=0)
            np.testing.assert_array_equal(d['alert'], a.alert.astype(int))
            alerts = a.loc[a.alert.astype(bool), 'cycle']
            assert m['alertCycle'] == (int(alerts.iloc[0]) if len(alerts) else None)
            thresholds = {f['fold']: f['threshold'] for f in report['subsets'][subset]['folds']}
            assert d['threshold'] == thresholds[int(rows.fold.iloc[0])]
            q = np.array([d['p10'], d['p50'], d['p90']])
            assert (q >= 0).all() and (q <= 125).all() and (np.diff(q, axis=0) >= 0).all()
            assert set(d['alert']) <= {0, 1}
            assert set(d['zones']) == set(ZONES)
            for values in d['zones'].values():
                assert len(values) == n and np.isfinite(values).all()
                assert min(values) >= 0 and max(values) <= 1
            for sensor, values in d['sensors'].items():
                assert sensor in fleet['sensors'] and len(values) == n
                assert np.isfinite(values).all()
                np.testing.assert_array_equal(values, np.round(values, 2))
            for h in (15, 30, 50):
                values = d[f'risk{h}']
                assert len(values) == n and min(values) >= 0 and max(values) <= 1
                np.testing.assert_array_equal(values, risk.loc[risk.unit.eq(m['unit']), f'risk_{h}'])
                # Coherencia: la mediana llega a h justo cuando el riesgo a h llega al 50 %.
                clear = np.abs(np.array(values) - .5) > 1e-6
                np.testing.assert_array_equal((q[1] <= h)[clear], (np.array(values) >= .5)[clear])
    assert fleet['models'] == {'rul': 'supervivencia', 'risk': 'supervivencia'}


def test_fold_normalization_and_zones(exported):
    for subset in ('FD001', 'FD004'):
        train = load_train(subset).sort_values(['unit', 'cycle']).reset_index(drop=True)
        machines = {m['unit']: m for m in exported['fleet.json']['machines'] if m['subset'] == subset}
        for tr, va in unit_kfold(train.unit, n_splits=5, seed=42):
            validation = train.iloc[va]
            chosen = set(machines).intersection(validation.unit)
            if not chosen:
                continue
            detector = HealthyDetector().fit(train.iloc[tr])
            assert not set(validation.unit).intersection(detector.fit_units_)
            assert not set(validation.unit).intersection(detector.calibration_units_)
            for unit in chosen:
                d = exported[machines[unit]['file']]
                z = detector.normalizer_.normalize(validation[validation.unit.eq(unit)])
                assert set(d['sensors']) == set(detector.normalizer_.sensors_)
                for s in z:
                    np.testing.assert_array_equal(d['sensors'][s], z[s].round(2))
                for zone in ZONES:
                    cols = [s for s in z if SENSORS[s]['zone'] == zone]
                    raw = z[cols].abs().max(axis=1).to_numpy() if cols else np.zeros(len(z))
                    expected = [min(float(np.median(raw[max(0, t-4):t+1])) / 6, 1)
                                for t in range(len(raw))]
                    np.testing.assert_array_equal(d['zones'][zone], expected)


def test_zone_causality_and_order():
    z = pd.DataFrame({'s3': [0., 12., 0., 12., 0., 600.],
                      's11': [12., 0., 12., 0., 12., 0.]})
    full = zone_values(z)
    # Max precedes smoothing: each cycle has an absolute maximum of 12.
    assert full['hpc'] == [1.] * 6
    assert full['comb'] == [0.] * 6
    for end in range(1, len(z)):
        prefix = zone_values(z.iloc[:end])
        changed = z.copy()
        changed.iloc[end:] = -999
        for zone in ZONES:
            assert prefix[zone] == full[zone][:end] == zone_values(changed)[zone][:end]


def test_selection_ties_and_shuffle():
    rows = pd.DataFrame({'unit': range(1, 101), 'p50': [100.] * 100,
                         'rul_uncapped': [200.] * 100})
    assert [u for u, _ in select_units(rows)] == [6, 26, 46, 65, 85, 95]
    assert select_units(rows) == select_units(rows.sample(frac=1, random_state=8))


def test_partial_survival(monkeypatch):
    ref = pd.DataFrame({'unit': [1, 1], 'cycle': [1, 2], 'fold': [0, 0]})
    from unittest.mock import Mock
    path = Mock()
    path.exists.return_value = False
    assert read_risk(path, ref) is None
    path.exists.return_value = True
    good = ref.assign(risk_15=.1, risk_30=.2, risk_50=.3)
    monkeypatch.setattr(pd, 'read_parquet', lambda _: good)
    assert read_risk(path, ref) is not None
    for bad in (good.iloc[:1], good.assign(risk_30=np.nan), good.assign(fold=1),
                good.assign(risk_15=.9), good.assign(risk_50=2),
                pd.concat([good.iloc[:1], good.iloc[:1]])):
        monkeypatch.setattr(pd, 'read_parquet', lambda _: bad)
        assert read_risk(path, ref) is None


def test_determinism_and_written_json(exported):
    repeated = build_export()
    for name, value in exported.items():
        payload = encode(value)
        assert payload == encode(repeated[name])
        assert payload == (REPO_ROOT / 'web/public/data' / name).read_bytes()
        assert b'NaN' not in payload and b'Infinity' not in payload
        json.loads(payload)
