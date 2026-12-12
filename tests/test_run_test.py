"""El examen se prueba exclusivamente con tablas sintéticas."""
import json

import numpy as np
import pandas as pd
import pytest

from vigia import run_test as rt
from vigia.data import load


def forbidden(*args, **kwargs):
    pytest.fail("No se deben leer las respuestas")


@pytest.fixture
def frozen(tmp_path, monkeypatch):
    monkeypatch.setattr(load, "load_test_rul", forbidden)
    monkeypatch.setattr(load, "load_test_with_rul", forbidden)
    monkeypatch.setattr(rt, "git_commit", lambda root: "a" * 40)
    train = pd.DataFrame({"unit": [1, 1, 2, 2], "cycle": [1, 2, 1, 2], "rul": [1, 0, 1, 0]})
    test = train.drop(columns="rul")
    monkeypatch.setattr(rt, "load_train", lambda *a: train)
    monkeypatch.setattr(rt, "load_test", lambda *a: test)
    from vigia.models import survival, lgbm, lgbm_risk

    class Fake:
        def __init__(self, **kwargs):
            pass

        def fit(self, X, y):
            assert len(X) == 4 and X.unit.nunique() == 2
            return self

        def predict_cdf(self, X):
            assert len(X) == 4  # Se conserva la historia, no solo el último ciclo.
            return np.tile(np.linspace(0, 1, survival.N_BINS), (len(X), 1))

        def predict_interval(self, X, calibrated=True):
            assert len(X) == 4 and calibrated
            return pd.DataFrame({"p10": [0]*4, "p50": [10]*4, "p90": [20]*4}, index=X.index)

        def predict_risk(self, X):
            assert len(X) == 4
            return np.full(len(X), .5)

    monkeypatch.setattr(survival, "SurvivalRul", Fake)
    monkeypatch.setattr(lgbm, "LightGBMRul", Fake)
    monkeypatch.setattr(lgbm_risk, "LightGBMRisk", Fake)
    for s in rt.SUBSETS:
        (tmp_path / f"test_{s}.txt").write_text("synthetic test")
    rt.predecir(tmp_path, tmp_path)
    return tmp_path


def test_predecir_without_answers(frozen):
    directory = frozen / "reports" / "test"
    manifest = json.loads((directory / "congelado.json").read_text(encoding="utf-8"))
    for s in rt.SUBSETS:
        path = directory / f"predicciones_{s}.csv"
        table = pd.read_csv(path)
        assert table.unit.tolist() == [1, 2]
        assert table.n_cycles.tolist() == [2, 2]
        np.testing.assert_allclose(table.mezcla, (table.survival + table.lgbm) / 2)
        assert rt.sha256_of(path) == manifest["files"][s]["sha256"]
    with pytest.raises(FileExistsError):
        rt.predecir(frozen, frozen)


def test_changed_hash_aborts_before_answers(frozen):
    path = frozen / "reports" / "test" / "predicciones_FD004.csv"
    with path.open("a") as out:
        out.write("\n")
    with pytest.raises(ValueError, match="SHA256"):
        rt.puntuar(frozen)


def test_existing_result_aborts_before_answers(tmp_path, monkeypatch):
    monkeypatch.setattr(load, "load_test_rul", forbidden)
    directory = tmp_path / "reports" / "test"
    directory.mkdir(parents=True)
    (directory / "resultado.json").write_text("{}")
    with pytest.raises(FileExistsError, match="única"):
        rt.puntuar(tmp_path)


def test_started_evaluation_cannot_repeat(frozen):
    marker = frozen / "reports" / "test" / "evaluacion_iniciada.json"
    marker.write_text("{}")
    with pytest.raises(FileExistsError):
        rt.puntuar(frozen)


def test_metrics_by_hand():
    p = pd.DataFrame({"unit": [1, 2], "survival": [22., 126.], "lgbm": [20., 130.],
                      "mezcla": [21., 128.], "risk_30": [.8, .2], "lgbm_risk_30": [.5, .5],
                      "survival_p10": [18., 120.], "survival_p90": [24., 125.],
                      "lgbm_p10": [19., 120.], "lgbm_p90": [21., 125.]})
    truth = pd.DataFrame({"unit": [2, 1], "rul_final": [130., 20.]})
    r = rt.evaluate(p, truth)
    m = r["targets"]["uncapped"]["metrics"]["survival"]
    assert m["mae"] == 3
    assert m["rmse"] == pytest.approx(np.sqrt(10))
    assert m["bias"] == -1
    assert m["worst_late"] == 2
    assert m["phm08_sum"] == pytest.approx(np.expm1(.2) + np.expm1(4/13))
    assert r["targets"]["cap125"]["metrics"]["survival"]["mae"] == 1.5
    diff = r["targets"]["uncapped"]["differences"]["survival-lgbm"]
    assert diff["absolute"] == {"mean": 3., "lo": 2., "hi": 4., "n": 2}
    assert diff["squared"] == {"mean": 10., "lo": 4., "hi": 16., "n": 2}
    assert r["risk"]["n_positive"] == 1
    assert r["risk"]["models"]["risk_30"]["brier"] == pytest.approx(.04)
    assert r["risk"]["models"]["risk_30"]["log_loss"] == pytest.approx(-np.log(.8))
    assert r["intervals"]["survival"] == {"coverage": 1., "mean_width": 5.5}
    with pytest.raises(ValueError):
        rt.evaluate(p, truth.iloc[:1])
    with pytest.raises(pd.errors.MergeError):
        rt.evaluate(p, pd.concat([truth, truth]))


def test_score_synthetic_once_and_report_without_answers(frozen, monkeypatch):
    monkeypatch.setattr(load, "load_test_rul", lambda s: pd.DataFrame({"unit": [1, 2], "rul_final": [10, 140]}))
    rt.puntuar(frozen)
    doc = frozen / "docs" / "examen.md"
    expected = doc.read_text(encoding="utf-8")
    assert "datos reales" not in expected
    monkeypatch.setattr(load, "load_test_rul", forbidden)
    doc.unlink()
    (frozen / "reports" / "test" / "congelado.json").unlink()
    for s in rt.SUBSETS:
        (frozen / "reports" / "test" / f"predicciones_{s}.csv").unlink()
    rt.puntuar(frozen, solo_informe=True)
    assert doc.read_text(encoding="utf-8") == expected
    with pytest.raises(FileExistsError):
        rt.puntuar(frozen)
