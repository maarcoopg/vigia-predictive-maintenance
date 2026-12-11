"""Tests de los modelos de referencia y de su validación cruzada."""

import numpy as np
import pandas as pd
import pytest

from test_features import make_fleet
from vigia.data.load import CMAPS_DIR, SENSOR_COLS
from vigia.evaluation.splits import RUL_CAP, unit_kfold
from vigia.models.baselines import (
    BASELINES,
    AgeBaseline,
    ConstantBaseline,
    RidgeBaseline,
)
from vigia.run_baselines import cross_validate, evaluate_subset, representative_unit


@pytest.fixture
def fleet():
    return make_fleet(lives=(150, 180, 210, 160, 240, 200, 170, 190))


def xy(df):
    return df.drop(columns="rul"), df["rul"].to_numpy()


def test_constante_es_la_mediana_recortada():
    df = make_fleet(lives=(301,))
    model = ConstantBaseline().fit(*xy(df))
    # La mediana sin recortar sería 150.
    assert (model.predict(df) == RUL_CAP).all()


def test_edad_es_vida_tipica_menos_ciclo():
    train = make_fleet(lives=(100, 120, 200))
    model = AgeBaseline().fit(*xy(train))
    assert model.typical_life_ == 120
    X = pd.DataFrame({"unit": 1, "cycle": [1, 20, 119, 120, 180]})
    # 119 porque 120 - 1 no llega al techo; después de la vida típica, 0.
    assert model.predict(X).tolist() == [119, 100, 1, 0, 0]


def test_ridge_aprende_el_desgaste(fleet):
    X, y = xy(fleet)
    err = {
        m: np.abs(BASELINES[m]().fit(X, y).predict(X) - np.minimum(y, RUL_CAP)).mean()
        for m in ("constante", "ridge")
    }
    assert err["ridge"] < 0.7 * err["constante"]


@pytest.mark.parametrize("name", BASELINES)
def test_predicciones_dentro_de_limites(fleet, name):
    X, y = xy(fleet)
    extreme = X.copy()
    extreme[SENSOR_COLS] *= 100
    pred = BASELINES[name]().fit(X, y).predict(extreme)
    assert pred.shape == (len(X),)
    assert (pred >= 0).all() and (pred <= RUL_CAP).all()


@pytest.mark.parametrize("name", BASELINES)
def test_predecir_no_mira_el_futuro(fleet, name):
    """Predecir con la vida entera o cortada en t da lo mismo hasta t."""
    X, y = xy(fleet)
    model = BASELINES[name]().fit(X, y)
    engine = X[X["unit"] == 5]
    full = model.predict(engine)
    for t in (1, 15, 100):
        np.testing.assert_allclose(model.predict(engine[engine["cycle"] <= t]), full[:t])


def test_fit_nunca_recibe_motores_de_validacion(fleet):
    """Un modelo espía apunta qué motores ve en fit y en predict."""
    log = []

    class Spy(ConstantBaseline):
        def fit(self, X, rul):
            assert "rul" not in X.columns
            self.seen = set(X["unit"])
            return super().fit(X, rul)

        def predict(self, X):
            assert "rul" not in X.columns
            log.append((self.seen, set(X["unit"])))
            return super().predict(X)

    cross_validate(fleet, {"espia": Spy}, n_splits=4)
    assert len(log) == 4
    everyone = set(fleet["unit"])
    for trained, validated in log:
        assert trained.isdisjoint(validated)
        assert trained | validated == everyone
    assert set.union(*(v for _, v in log)) == everyone


def test_alterar_validacion_no_cambia_lo_ajustado(fleet):
    """Estropea los motores de validación de un fold: los modelos de ese fold
    deben aprender exactamente lo mismo."""
    _, val = next(unit_kfold(fleet["unit"], n_splits=4))
    altered = fleet.copy()
    altered.loc[val, SENSOR_COLS] = altered.loc[val, SENSOR_COLS] * 10 + 1e3
    altered.loc[val, "rul"] = 3

    def first_fold_models(df):
        fitted = []

        def factory(cls):
            def make():
                fitted.append(cls())
                return fitted[-1]
            return make

        cross_validate(df, {n: factory(c) for n, c in BASELINES.items()}, n_splits=4)
        return fitted[: len(BASELINES)]

    const_a, age_a, ridge_a = first_fold_models(fleet)
    const_b, age_b, ridge_b = first_fold_models(altered)
    assert const_a.value_ == const_b.value_
    assert age_a.typical_life_ == age_b.typical_life_
    pd.testing.assert_frame_equal(ridge_a.features_.mean_, ridge_b.features_.mean_)
    pd.testing.assert_frame_equal(ridge_a.features_.std_, ridge_b.features_.std_)
    assert ridge_a.features_.sensors_ == ridge_b.features_.sensors_
    for step in ("standardscaler", "ridge"):
        attr = "mean_" if step == "standardscaler" else "coef_"
        np.testing.assert_array_equal(
            getattr(ridge_a.model_[step], attr), getattr(ridge_b.model_[step], attr)
        )


def test_misma_semilla_mismo_resultado(fleet):
    folds_a, oof_a = cross_validate(fleet, n_splits=4, seed=7)
    folds_b, oof_b = cross_validate(fleet, n_splits=4, seed=7)
    pd.testing.assert_frame_equal(folds_a, folds_b, check_exact=True)
    pd.testing.assert_frame_equal(oof_a, oof_b, check_exact=True)
    _, other_seed = cross_validate(fleet, n_splits=4, seed=8)
    assert not oof_a["fold"].equals(other_seed["fold"])


def test_cada_fila_se_predice_una_vez(fleet):
    _, oof = cross_validate(fleet, n_splits=4)
    assert len(oof) == len(fleet)
    assert not oof.isna().any().any()
    assert (oof.groupby("unit")["fold"].nunique() == 1).all()


def test_motor_representativo_es_el_mediano():
    oof = pd.DataFrame({"unit": [1, 2, 3, 4, 5], "rul": 0, "ridge": [9, 1, 5, 30, 2]})
    assert representative_unit(oof) == 3


@pytest.mark.skipif(
    not (CMAPS_DIR / "train_FD001.txt").exists(), reason="Faltan los datos crudos"
)
def test_no_se_abre_el_test_oficial(monkeypatch):
    """Vigila qué archivos se leen al evaluar: solo el de entrenamiento."""
    opened = []
    original = pd.read_csv

    def spy(path, *args, **kwargs):
        opened.append(path.name)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(pd, "read_csv", spy)
    evaluate_subset("FD001")
    assert opened == ["train_FD001.txt"]
