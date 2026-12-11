"""Tests de LightGBM, de su validación cruzada y de la comparación por motor.

Usan motores inventados y modelos diminutos para que tarden poco.
"""

import numpy as np
import pandas as pd
import pytest

from test_features import make_fleet
from vigia.data.load import CMAPS_DIR, SENSOR_COLS
from vigia.evaluation.splits import RUL_CAP, unit_kfold
from vigia.evaluation_compare import bootstrap_mean, compare_groups, compare_models
from vigia.models.baselines import ConstantBaseline
from vigia.models.lgbm import LightGBMRul, conformal_shift
from vigia.run_baselines import cross_validate
from vigia.run_lgbm import coverage_table, cross_validate_lgbm

LIVES = (150, 180, 210, 160, 240, 200, 170, 190, 220, 155, 185, 205)


def small():
    return LightGBMRul(leaves_grid=(7,), trees_grid=(20, 60), n_inner=3)


def xy(df):
    return df.drop(columns="rul"), df["rul"].to_numpy()


def assert_same_model(a: LightGBMRul, b: LightGBMRul):
    """Compara todo lo que se aprende en fit."""
    assert a.params_ == b.params_
    assert a.inner_scores_ == b.inner_scores_
    pd.testing.assert_frame_equal(a.shift_, b.shift_, check_exact=True)
    pd.testing.assert_frame_equal(a.features_.mean_, b.features_.mean_, check_exact=True)
    pd.testing.assert_frame_equal(a.features_.std_, b.features_.std_, check_exact=True)
    assert a.features_.sensors_ == b.features_.sensors_
    for name, model in a.models_.items():
        assert model.start_ == b.models_[name].start_
        assert model.booster_.model_to_string() == b.models_[name].booster_.model_to_string()


@pytest.fixture(scope="module")
def fleet():
    return make_fleet(lives=LIVES)


@pytest.fixture(scope="module")
def model(fleet):
    return small().fit(*xy(fleet))


@pytest.fixture(scope="module")
def cv(fleet):
    return cross_validate_lgbm(fleet, small, n_splits=3)


# ---------- el modelo ----------


def test_aprende_el_desgaste(fleet):
    new = make_fleet(lives=(170, 230), seed=9)
    X, y = xy(new)
    y = np.minimum(y, RUL_CAP)
    errors = [np.abs(m.fit(*xy(fleet)).predict(X) - y).mean()
              for m in (small(), ConstantBaseline())]
    assert errors[0] < 0.7 * errors[1]


@pytest.mark.parametrize("calibrated", [False, True])
def test_cuantiles_ordenados_y_dentro_de_limites(model, fleet, calibrated):
    extreme = fleet.copy()
    extreme[SENSOR_COLS] *= 100
    for X in (fleet, extreme):
        table = model.predict_interval(X, calibrated=calibrated)
        assert (table["p10"] <= table["p50"]).all()
        assert (table["p50"] <= table["p90"]).all()
        assert (table >= 0).all().all() and (table <= RUL_CAP).all().all()
        np.testing.assert_array_equal(table["p50"], model.predict(X))


def test_p90_aprende_aunque_muchas_filas_esten_en_el_techo(model, fleet):
    """Con más de un 10 % de filas a 125, LightGBM sin ajustar el punto de
    partida responde 125 siempre, también a punto de fallar."""
    assert (fleet["rul"] >= RUL_CAP).mean() > 0.1
    dying = model.predict_interval(fleet[fleet["rul"] < 10], calibrated=False)
    # Con tan pocos árboles aún no llega abajo del todo, pero se mueve.
    assert dying["p90"].median() < 90


def test_determinismo(model, fleet):
    assert_same_model(model, small().fit(*xy(fleet)))


def test_contribuciones_suman_la_prediccion(model, fleet):
    X = fleet.head(200)
    contrib = model.sensor_contributions(X)
    assert set(contrib.columns) == set(model.features_.sensors_)
    raw = model.models_["p50"].predict(model.features_.transform(X))
    gap = raw - contrib.sum(axis=1)
    # Lo que falta es el mismo punto de partida en todas las filas.
    np.testing.assert_allclose(gap, gap.iloc[0])


def test_conformal_shift():
    # 99 valores: el que deja fuera un 10 % es el número 90.
    assert conformal_shift(np.arange(1, 100), 0.1) == 90
    # Negativo: el borde estaba demasiado lejos y se acerca.
    assert conformal_shift(np.full(50, -3.0), 0.1) == -3
    # Con muy pocas filas se queda con la peor.
    assert conformal_shift([1, 5, 2], 0.1) == 5
    with pytest.raises(ValueError):
        conformal_shift([], 0.1)


# ---------- sin fugas ----------


def test_predecir_no_mira_el_futuro(model, fleet):
    engine = fleet[fleet["unit"] == 5].drop(columns="rul")
    full = model.predict_interval(engine).to_numpy()
    for t in (1, 15, 100):
        past = model.predict_interval(engine[engine["cycle"] <= t])
        np.testing.assert_allclose(past, full[:t])
    # Y si el futuro es otro, lo ya predicho no cambia.
    altered = engine.copy()
    altered.loc[altered["cycle"] > 100, SENSOR_COLS] *= 5
    np.testing.assert_allclose(model.predict_interval(altered).to_numpy()[:100], full[:100])


def test_alterar_validacion_no_cambia_el_modelo(cv, fleet):
    """Ni árboles, ni hiperparámetros, ni calibración dependen de los motores
    con los que luego se mide el error."""
    _, val = next(unit_kfold(fleet["unit"], n_splits=3))
    altered = fleet.copy()
    altered.loc[val, SENSOR_COLS] = altered.loc[val, SENSOR_COLS] * 10 + 1e3
    altered.loc[val, "rul"] = 3
    _, _, models = cross_validate_lgbm(altered, small, n_splits=3)
    assert_same_model(cv[2][0], models[0])


def test_mismos_folds_que_los_modelos_de_referencia(cv, fleet):
    _, oof, _ = cv
    _, reference = cross_validate(fleet, n_splits=3)
    pd.testing.assert_frame_equal(
        oof[["unit", "cycle", "rul", "fold", "ridge"]],
        reference[["unit", "cycle", "rul", "fold", "ridge"]],
    )


def test_cada_fila_tiene_prediccion_e_intervalo(cv, fleet):
    _, oof, models = cv
    assert len(models) == 3 and len(oof) == len(fleet)
    assert not oof.isna().any().any()
    assert (oof["lgbm_p10"] <= oof["lgbm"]).all() and (oof["lgbm"] <= oof["lgbm_p90"]).all()
    np.testing.assert_array_equal(oof["rul_uncapped"], fleet["rul"])


# ---------- cobertura y comparación ----------


def test_tabla_de_cobertura():
    oof = pd.DataFrame({"rul": [10, 20, 40, 70, 100, 125]})
    for suffix in ("", "_raw"):
        oof[f"lgbm_p10{suffix}"] = [0, 25, 50, 60, 90, 110]
        oof[f"lgbm_p90{suffix}"] = [5, 30, 60, 80, 110, 125]
    table = {r["bin"]: r["calibrated"] for r in coverage_table(oof)
             if r["bin"] in ("global", "0-29")}
    assert table["global"]["coverage"] == 0.5
    assert table["0-29"] == {"coverage": 0, "below_p10": 0.5, "above_p90": 0.5, "width": 5}


@pytest.fixture
def predictions():
    """40 motores de vida distinta; ``b`` falla siempre 2 ciclos más que ``a``."""
    rng = np.random.default_rng(0)
    parts = []
    for unit in range(40):
        rul = np.arange(rng.integers(70, 120))[::-1]
        error = rng.uniform(1, 10)
        parts.append(pd.DataFrame({"unit": unit, "rul": rul, "a": rul + error,
                                   "b": rul + error + 2}))
    return pd.concat(parts, ignore_index=True)


def test_comparacion_emparejada(predictions):
    result = compare_models(predictions, "a", "b", n_boot=200)
    # Los motores son muy distintos entre sí, pero la diferencia es siempre -2.
    for key in ("mean", "lo", "hi"):
        assert result["diff"][key] == pytest.approx(-2)
    assert result["diff"]["n"] == 40
    assert result["units_better"] == 1


def test_comparacion_filtra_por_rul_real(predictions):
    predictions.loc[predictions["rul"] >= 60, "a"] += 1000
    near = compare_models(predictions, "a", "b", (0, 60), kind="bias", n_boot=200)
    assert near["diff"]["mean"] == pytest.approx(-2)


def test_bootstrap_cuenta_motores_no_filas():
    """Repetir filas dentro de cada motor no debe estrechar el intervalo."""
    rng = np.random.default_rng(1)
    units = pd.DataFrame({"unit": range(20), "rul": 50, "b": 50.0})
    units["a"] = 50 + rng.uniform(0, 10, 20)
    repeated = pd.concat([units] * 30, ignore_index=True)
    one, many = (compare_models(d, "a", "b", n_boot=300)["diff"] for d in (units, repeated))
    assert many == pytest.approx(one)


def test_bootstrap_reproducible_y_con_sentido():
    values = np.random.default_rng(2).normal(5, 1, 200)
    a = bootstrap_mean(values, n_boot=500)
    assert a == bootstrap_mean(values, n_boot=500)
    assert a["lo"] < a["mean"] < a["hi"]
    assert a["hi"] - a["lo"] == pytest.approx(2 * 1.96 / np.sqrt(200), rel=0.25)
    with pytest.raises(ValueError):
        bootstrap_mean([1, np.nan])


def test_comparar_grupos_distintos():
    rng = np.random.default_rng(3)
    result = compare_groups(rng.normal(8, 1, 50), rng.normal(5, 1, 80), n_boot=500)
    assert 2 < result["lo"] < result["mean"] < result["hi"] < 4


@pytest.mark.skipif(
    not (CMAPS_DIR / "train_FD001.txt").exists(), reason="Faltan los datos crudos"
)
def test_no_se_abre_el_test_oficial(monkeypatch):
    import vigia.run_lgbm as run

    opened = []
    original = pd.read_csv

    def spy(path, *args, **kwargs):
        opened.append(path.name)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(pd, "read_csv", spy)
    original_cv = run.cross_validate_lgbm
    monkeypatch.setattr(run, "cross_validate_lgbm",
                        lambda train: original_cv(train, small, n_splits=2))
    run.evaluate_subset("FD001")
    assert opened == ["train_FD001.txt"]
