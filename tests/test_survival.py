"""Tests de la red de supervivencia. Motores inventados y redes diminutas."""

import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch", reason="Falta PyTorch (pip install -e .[survival])")

from test_features import make_fleet
from vigia.data.load import CMAPS_DIR, SENSOR_COLS
from vigia.evaluation.metrics import calibration_table, log_losses
from vigia.evaluation.splits import RUL_CAP, unit_kfold
from vigia.models.baselines import ConstantBaseline
from vigia.models.lgbm_risk import LightGBMRisk
from vigia.models.survival import (
    EDGES,
    N_BINS,
    TCN,
    SurvivalRul,
    Windows,
    bins_survived,
    cdf_from_logits,
    export_onnx,
    normalized_windows,
    quantile_at,
    risk_at,
    survival_nll,
)
from vigia.run_survival import cross_validate_survival, fit_fold

LIVES = (150, 180, 210, 160, 240, 200, 170, 190, 220)


def small(**kwargs):
    defaults = {"channels_grid": (4, 8), "seeds": (1, 2), "n_inner": 2, "max_epochs": 3}
    return SurvivalRul(**{**defaults, **kwargs})


def small_risk():
    return LightGBMRisk(leaves_grid=(7,), trees_grid=(10, 20), seeds=(1,), n_inner=2)


def xy(df):
    return df.drop(columns="rul"), df["rul"].to_numpy()


def assert_same_model(a: SurvivalRul, b: SurvivalRul):
    """Compara todo lo que se aprende en fit."""
    assert a.params_ == b.params_
    assert a.inner_curves_ == b.inner_curves_
    pd.testing.assert_frame_equal(a.features_.mean_, b.features_.mean_, check_exact=True)
    pd.testing.assert_frame_equal(a.features_.std_, b.features_.std_, check_exact=True)
    for p, q in zip(a.model_.parameters(), b.model_.parameters(), strict=True):
        assert torch.equal(p, q)


@pytest.fixture(scope="module")
def fleet():
    return make_fleet(lives=LIVES)


@pytest.fixture(scope="module")
def model(fleet):
    return small().fit(*xy(fleet))


# ---------- la pérdida y la curva ----------


def test_perdida_a_mano():
    """Tres tramos con riesgos 0,1, 0,2 y 0,5."""
    hazard = torch.tensor([[0.1, 0.2, 0.5]] * 3, dtype=torch.float64)
    logits = torch.logit(hazard)
    # Falla en el 2.º tramo: supera el 1.º y cae en el 2.º.
    # Censurado: supera los tres. Falla en el 1.º: no cuenta nada más.
    loss = survival_nll(logits, torch.tensor([1, 3, 0]))
    expected = [-np.log(0.9 * 0.2), -np.log(0.9 * 0.8 * 0.5), -np.log(0.1)]
    np.testing.assert_allclose(loss.numpy(), expected)


def test_cdf_a_mano():
    logits = torch.logit(torch.tensor([[0.1, 0.2, 0.5]], dtype=torch.float64))
    np.testing.assert_allclose(cdf_from_logits(logits), [[0.1, 1 - 0.72, 1 - 0.36]])


def test_tramos_y_censura():
    assert bins_survived([0, 5, 6, 30, 31, 124]).tolist() == [0, 0, 1, 5, 6, N_BINS - 1]
    # Con 125 o más no se le ha visto fallar: supera todos los tramos.
    assert bins_survived([RUL_CAP, 300]).tolist() == [N_BINS, N_BINS]


def test_riesgo_y_cuantiles_a_mano():
    # Todo el riesgo en el tramo 6-10, repartido por igual entre sus 5 ciclos.
    cdf = np.ones((1, N_BINS))
    cdf[0, 0] = 0
    assert risk_at(cdf, 5) == 0 and risk_at(cdf, 10) == 1
    assert risk_at(cdf, 8) == pytest.approx(0.6)
    assert quantile_at(cdf, 0.6) == pytest.approx(8)
    # Si la mediana no se alcanza antes de 125, la respuesta es 125.
    assert quantile_at(np.linspace(0.01, 0.4, N_BINS)[None], 0.5) == RUL_CAP
    for h in (-1, 125):
        with pytest.raises(ValueError):
            risk_at(cdf, h)


# ---------- el modelo ----------


def test_aprende_el_desgaste(fleet):
    X, y = xy(make_fleet(lives=(170, 230), seed=9))
    y = np.minimum(y, RUL_CAP)
    net = small(channels_grid=(16,), max_epochs=40).fit(*xy(fleet))
    constant = ConstantBaseline().fit(*xy(fleet))
    assert np.abs(net.predict(X) - y).mean() < 0.7 * np.abs(constant.predict(X) - y).mean()


def test_riesgo_monotono_y_cuantiles_sin_cruces(model, fleet):
    extreme = fleet.copy()
    extreme[SENSOR_COLS] *= 100
    for data in (fleet, extreme):
        X = data.drop(columns="rul")
        risks = np.array([model.predict_risk(X, h) for h in range(0, RUL_CAP, 4)])
        assert (np.diff(risks, axis=0) >= 0).all()
        assert (risks >= 0).all() and (risks <= 1).all()
        table = model.predict_interval(X)
        assert (table["p10"] <= table["p50"]).all() and (table["p50"] <= table["p90"]).all()
        assert (table >= 0).all().all() and (table <= RUL_CAP).all().all()
        np.testing.assert_array_equal(table["p50"], model.predict(X))


def test_la_mediana_coincide_con_el_riesgo_del_50(model, fleet):
    X = fleet.drop(columns="rul")
    cdf, median = model.predict_cdf(X), model.predict(X)
    inside = np.flatnonzero((median > 0) & (median < EDGES[-1]))[:20]
    assert len(inside)
    for i in inside:
        assert risk_at(cdf[[i]], median[i]) == pytest.approx(0.5)


def test_determinismo_y_no_toca_el_azar_global(model, fleet):
    torch.manual_seed(0)
    expected = torch.rand(3)
    torch.manual_seed(0)
    again = small().fit(*xy(fleet))
    assert torch.equal(torch.rand(3), expected)
    assert_same_model(model, again)


def test_el_orden_de_las_filas_no_importa_al_predecir(model, fleet):
    X = fleet.drop(columns="rul")
    shuffled = X.sample(frac=1, random_state=0)
    expected = pd.Series(model.predict(X), index=X.index)
    np.testing.assert_allclose(model.predict(shuffled), expected[shuffled.index], atol=1e-3)


def test_relleno_al_inicio_de_vida(model, fleet):
    X = fleet[fleet["unit"] == 2].drop(columns="rul")
    x, mask = Windows(model.features_, X, 30).batch(torch.tensor([0, 9, 29, 60]))
    assert mask.sum(dim=1).tolist() == [1, 10, 30, 30]
    assert mask[1, :20].sum() == 0  # el hueco queda a la izquierda
    z = model.features_.normalize(X).to_numpy()
    np.testing.assert_allclose(x[1, :, 20:].T, z[:10], rtol=1e-5)
    assert (x[1, :, :20] == 0).all()


# ---------- sin fugas ----------


def test_las_convoluciones_son_causales():
    net = TCN(n_sensors=3, channels=4).eval()
    x, mask = torch.randn(2, 3, 30), torch.ones(2, 30)
    altered = x.clone()
    altered[:, :, 20:] += 5
    before, after = net.sequence(x, mask), net.sequence(altered, mask)
    assert torch.equal(before[:, :, :20], after[:, :, :20])
    assert not torch.equal(before[:, :, 20:], after[:, :, 20:])


def test_predecir_no_mira_el_futuro_ni_la_edad(model, fleet):
    engine = fleet[fleet["unit"] == 5].drop(columns="rul")
    full = model.predict_cdf(engine)
    for t in (1, 15, 100):
        past = model.predict_cdf(engine[engine["cycle"] <= t])
        np.testing.assert_allclose(past, full[:t], atol=1e-5)
    altered = engine.copy()
    altered.loc[altered["cycle"] > 100, SENSOR_COLS] *= 5
    np.testing.assert_allclose(model.predict_cdf(altered)[:100], full[:100], atol=1e-5)
    older = engine.assign(cycle=engine["cycle"] + 500)
    np.testing.assert_allclose(model.predict_cdf(older), full, atol=1e-5)


def test_alterar_validacion_no_cambia_el_ajuste(fleet):
    """Ni la red ni su rival dependen de los motores con los que se mide."""
    tr, va = next(unit_kfold(fleet["unit"], n_splits=3))
    altered = fleet.copy()
    altered.loc[va, SENSOR_COLS] = altered.loc[va, SENSOR_COLS] * 10 + 1e3
    altered.loc[va, "rul"] = 3
    fitted = []

    def spy(make):
        def build():
            fitted.append(make())
            return fitted[-1]
        return build

    for data in (fleet, altered):
        X, y = xy(data)
        fit_fold(X, y, tr, va, spy(small), spy(small_risk))
    net_a, risk_a, net_b, risk_b = fitted
    assert_same_model(net_a, net_b)
    assert risk_a.inner_scores_ == risk_b.inner_scores_
    assert [m.model_to_string() for m in risk_a.models_] == [
        m.model_to_string() for m in risk_b.models_]


def test_cada_fila_tiene_prediccion(fleet):
    oof, folds = cross_validate_survival(fleet, small, small_risk, n_splits=3, n_jobs=1)
    assert len(oof) == len(fleet) and len(folds) == 3
    assert not oof.isna().any().any()
    for fold, (_, va) in enumerate(unit_kfold(fleet["unit"], n_splits=3)):
        assert (oof.loc[va, "fold"] == fold).all()
    assert (oof["risk_15"] <= oof["risk_30"]).all() and (oof["risk_30"] <= oof["risk_50"]).all()
    assert oof["lgbm_risk_30"].between(0, 1).all()


# ---------- exportación y métricas ----------


def test_onnx_da_lo_mismo_que_torch(model, fleet, tmp_path):
    ort = pytest.importorskip("onnxruntime")
    pytest.importorskip("onnx")
    path = tmp_path / "red.onnx"
    export_onnx(model, path, tmp_path / "red.json")
    X = fleet.drop(columns="rul")
    x, mask = normalized_windows(model, X)
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    cdf = session.run(["cdf"], {"x": x, "mask": mask})[0]
    np.testing.assert_allclose(cdf, model.predict_cdf(X), atol=1e-5)
    # Y con una sola fila, como lo usaría un panel en vivo.
    one = session.run(["cdf"], {"x": x[:1], "mask": mask[:1]})[0]
    np.testing.assert_allclose(one, cdf[:1], atol=1e-5)


def test_calibracion_y_log_loss_a_mano():
    table = calibration_table([0, 1, 1, 1], [0.1, 0.15, 0.95, 1.0])
    assert [row["n"] for row in table] == [2, 2]
    assert table[0]["predicted"] == pytest.approx(0.125)
    assert [row["observed"] for row in table] == [0.5, 1]
    np.testing.assert_allclose(log_losses([1, 0], [0.8, 0.8]), [-np.log(0.8), -np.log(0.2)])


@pytest.mark.skipif(
    not (CMAPS_DIR / "train_FD001.txt").exists(), reason="Faltan los datos crudos"
)
def test_no_se_abre_el_test_oficial(monkeypatch, tmp_path):
    import vigia.run_survival as run

    opened = []
    original = pd.read_csv

    def spy(path, *args, **kwargs):
        opened.append(path.name)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(pd, "read_csv", spy)
    train = run.load_train("FD001")
    train = train[train["unit"] <= 6]
    cross_validate_survival(train, small, small_risk, n_splits=2, n_jobs=1)
    assert opened == ["train_FD001.txt"]
