"""Evalúa la red de supervivencia con los mismos folds que LightGBM.

Uso (desde la raíz del repo, con el entorno activado):

    pip install -e .[survival]
    python -m vigia.run_lgbm                      # antes, si falta oof_*.parquet
    python -m vigia.run_survival
    python -m vigia.run_survival --solo-informe   # rehace docs y gráficas sin entrenar

Escribe ``docs/supervivencia.md``, ``reports/survival.json``, las gráficas
``docs/img/survival_*`` (ver ``report_survival.py``), los modelos ONNX de ``reports/models/`` y las
predicciones *out-of-fold* en ``data/interim/oof_survival_<subset>.parquet``.

El test oficial no se usa aquí: solo se lee ``load_train``.
"""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from vigia.data.load import REPO_ROOT, load_train
from vigia.evaluation.metrics import (
    brier,
    calibration_table,
    error_by_rul_bin,
    interval_coverage,
    log_loss,
    log_losses,
    summarize,
)
from vigia.evaluation.splits import RUL_CAP, assert_no_unit_overlap, cap_rul, unit_kfold
from vigia.evaluation_compare import bootstrap_mean, compare_models
from vigia.models.lgbm_risk import LightGBMRisk
from vigia.models.survival import (
    CHANNELS_GRID,
    MAX_EPOCHS,
    PATIENCE,
    SEEDS,
    SurvivalRul,
    export_onnx,
    interval_from_cdf,
    normalized_windows,
    risk_at,
)
from vigia.run_baselines import METRICS, N_SPLITS, SEED, SUBSETS, _rounded, representative_unit
from vigia.run_lgbm import BINS, RANGES

JSON_PATH = REPO_ROOT / "reports" / "survival.json"
MODEL_DIR = REPO_ROOT / "reports" / "models"
OOF_DIR = REPO_ROOT / "data" / "interim"

HORIZON = 30
RISK_HORIZONS = (15, 30, 50)
LABELS = {"lgbm": "LightGBM", "survival": "Red de supervivencia"}


# ---------- validación cruzada ----------


def fit_fold(X: pd.DataFrame, y, tr, va, make_net: Callable, make_risk: Callable) -> dict:
    """Entrena la red y el clasificador con ``tr`` y predice ``va``."""
    units = X["unit"].to_numpy()
    assert_no_unit_overlap(units[tr], units[va])
    net = make_net().fit(X.iloc[tr], y[tr])
    rival = make_risk().fit(X.iloc[tr], y[tr])

    cdf = net.predict_cdf(X.iloc[va])
    table = interval_from_cdf(cdf, index=va)
    out = pd.DataFrame({"survival": table["p50"], "survival_p10": table["p10"],
                        "survival_p90": table["p90"]})
    for h in RISK_HORIZONS:
        out[f"risk_{h}"] = risk_at(cdf, h)
    out[f"lgbm_risk_{HORIZON}"] = rival.predict_risk(X.iloc[va])
    # Cada red por separado, para medir cuánto depende todo de la semilla.
    for i, seed in enumerate(net.seeds):
        single = net.predict_cdf(X.iloc[va], member=i)
        out[f"seed{seed}"] = interval_from_cdf(single, index=va)["p50"]
        out[f"seed{seed}_risk"] = risk_at(single, HORIZON)
    return {"pred": out, "params": net.params_, "curves": net.inner_curves_,
            "n_parameters": net.n_parameters, "risk_params": rival.params_}


def cross_validate_survival(
    train: pd.DataFrame,
    make_net: Callable[[], SurvivalRul] = SurvivalRul,
    make_risk: Callable[[], LightGBMRisk] = LightGBMRisk,
    n_splits: int = N_SPLITS,
    seed: int = SEED,
    n_jobs: int = N_SPLITS,
) -> tuple[pd.DataFrame, list[dict]]:
    """Predicciones out-of-fold y detalles de cada fold (en paralelo)."""
    X = train.drop(columns="rul").reset_index(drop=True)
    y = cap_rul(train["rul"])
    splits = list(unit_kfold(X["unit"], n_splits=n_splits, seed=seed))
    folds = Parallel(n_jobs=n_jobs)(
        delayed(fit_fold)(X, y, tr, va, make_net, make_risk) for tr, va in splits
    )
    oof = X[["unit", "cycle"]].assign(rul=y, rul_uncapped=train["rul"].to_numpy(), fold=-1)
    for i, (_, va) in enumerate(splits):
        oof.loc[va, "fold"] = i
    return oof.join(pd.concat([f.pop("pred") for f in folds])), folds


def add_lightgbm(oof: pd.DataFrame, subset: str) -> pd.DataFrame:
    """Añade las predicciones ya publicadas de LightGBM, fila a fila."""
    path = OOF_DIR / f"oof_{subset}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"Falta {path}. Ejecuta antes: python -m vigia.run_lgbm")
    lgbm = pd.read_parquet(path)
    keys = ["unit", "cycle", "rul", "fold"]
    if not (lgbm[keys].to_numpy() == oof[keys].to_numpy()).all():
        raise ValueError("Los folds de LightGBM no coinciden con los de la red.")
    return oof.join(lgbm[["lgbm", "lgbm_p10", "lgbm_p90"]])


# ---------- resumen de resultados ----------


def coverage_rows(oof: pd.DataFrame, model: str) -> list[dict]:
    """Cobertura del intervalo: global, por tramo de RUL real y sin el techo."""
    ranges = {"global": RANGES["global"], **BINS, "RUL<125": (0, RUL_CAP)}
    rows = []
    for name, (lo, hi) in ranges.items():
        g = oof[(oof["rul"] >= lo) & (oof["rul"] < hi)]
        low, high = g[f"{model}_p10"], g[f"{model}_p90"]
        rows.append({
            "bin": name,
            "n": len(g),
            "coverage": interval_coverage(g["rul"], low, high),
            "below_p10": float((g["rul"] < low).mean()),
            "above_p90": float((g["rul"] > high).mean()),
            "width": float((high - low).mean()),
        })
    return rows


def risk_summary(oof: pd.DataFrame) -> dict:
    """Riesgo a 30 ciclos: la red frente al clasificador, por filas y por motor."""
    label = (oof["rul"] <= HORIZON).astype(int)
    probs = {"survival": oof[f"risk_{HORIZON}"], "lgbm": oof[f"lgbm_risk_{HORIZON}"]}
    out = {
        "share_positive": float(label.mean()),
        # Suelo: decir siempre la frecuencia media, sin mirar sensores.
        "base_brier": brier(label, np.full(len(label), label.mean())),
        "base_log_loss": log_loss(label, np.full(len(label), label.mean())),
        "models": {m: {"brier": brier(label, p), "log_loss": log_loss(label, p),
                       "mean_prob": float(p.mean()),
                       "calibration": calibration_table(label, p)} for m, p in probs.items()},
    }
    losses = {"brier": lambda p: (p - label) ** 2,
              "log_loss": lambda p: pd.Series(log_losses(label, p), index=oof.index)}
    out["diff"] = {
        name: bootstrap_mean((loss(probs["survival"]) - loss(probs["lgbm"]))
                             .groupby(oof["unit"]).mean())
        for name, loss in losses.items()
    }
    return out


def seed_summary(oof: pd.DataFrame, seeds) -> list[dict]:
    label = (oof["rul"] <= HORIZON).astype(int)
    return [{
        "seed": seed,
        "mae": summarize(oof["rul"], oof[f"seed{seed}"])["mae"],
        "rmse": summarize(oof["rul"], oof[f"seed{seed}"])["rmse"],
        "brier": brier(label, oof[f"seed{seed}_risk"]),
        "log_loss": log_loss(label, oof[f"seed{seed}_risk"]),
        "vs_lgbm": compare_models(oof, f"seed{seed}", "lgbm")["diff"],
    } for seed in seeds]


def summarize_subset(oof: pd.DataFrame, folds: list[dict], seeds=SEEDS) -> dict:
    """Todo lo que se publica de un subconjunto."""
    models = {}
    for name in LABELS:
        by_fold = pd.DataFrame([summarize(g["rul"], g[name], g["unit"])
                                for _, g in oof.groupby("fold")])
        error = oof[name] - oof["rul"]
        models[name] = {
            "mean": by_fold[list(METRICS)].mean().to_dict(),
            "std": by_fold[list(METRICS)].std().to_dict(),
            "folds": by_fold.to_dict("records"),
            "by_rul_bin": error_by_rul_bin(oof["rul"], oof[name]).to_dict("records"),
            "late30_near": float((error[oof["rul"] < 60] > 30).mean()),
            "worst_late": float(error.max()),
            "coverage": coverage_rows(oof, name),
        }
    unit = representative_unit(oof, "survival")
    rows = oof[oof["unit"] == unit]
    return {
        "n_units": int(oof["unit"].nunique()),
        "n_rows": len(oof),
        "share_censored": float((oof["rul"] >= RUL_CAP).mean()),
        "models": models,
        "vs_lgbm": {kind: {name: compare_models(oof, "survival", "lgbm", rng, kind)
                           for name, rng in RANGES.items()} for kind in ("mae", "bias")},
        "risk": risk_summary(oof),
        "seeds": seed_summary(oof, seeds),
        "folds": folds,
        "representative_unit": {
            "unit": unit, "life_cycles": len(rows),
            "mae": {m: float((rows[m] - rows["rul"]).abs().mean()) for m in LABELS},
        },
    }


# ---------- modelo para publicar ----------


def export_final(train: pd.DataFrame, subset: str, directory: Path = MODEL_DIR,
                 make_net: Callable[[], SurvivalRul] = SurvivalRul) -> dict:
    """Entrena con todos los motores de train, exporta y comprueba el ONNX."""
    import onnxruntime

    X = train.drop(columns="rul").reset_index(drop=True)
    model = make_net().fit(X, train["rul"].to_numpy())
    path = directory / f"survival_{subset}.onnx"
    export_onnx(model, path, path.with_suffix(".json"))

    x, mask = normalized_windows(model, X)
    session = onnxruntime.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    cdf = np.vstack([session.run(["cdf"], {"x": x[i:i + 4096], "mask": mask[i:i + 4096]})[0]
                     for i in range(0, len(x), 4096)]).astype(float)
    reference = model.predict_cdf(X)
    return {
        "file": path.name,
        "size_kb": path.stat().st_size / 1024,
        "n_parameters_per_net": model.n_parameters,
        "n_nets": len(model.seeds),
        "params": model.params_,
        "rows_checked": len(X),
        "max_abs_diff_probability": float(np.abs(cdf - reference).max()),
        "max_abs_diff_median": float(np.abs(interval_from_cdf(cdf)["p50"]
                                            - interval_from_cdf(reference)["p50"]).max()),
    }


def main() -> None:
    if "--solo-informe" not in sys.argv[1:]:
        results = {}
        for subset in SUBSETS:
            train = load_train(subset)
            start = time.perf_counter()
            oof, folds = cross_validate_survival(train)
            cv_time = time.perf_counter() - start
            public = [c for c in oof.columns if not c.startswith("seed")]
            oof[public].to_parquet(OOF_DIR / f"oof_survival_{subset}.parquet", index=False)
            results[subset] = summarize_subset(add_lightgbm(oof, subset), folds)
            start = time.perf_counter()
            results[subset]["onnx"] = export_final(train, subset)
            print(f"{subset}: validación {cv_time / 60:.1f} min, modelo final "
                  f"{(time.perf_counter() - start) / 60:.1f} min", flush=True)
        config = {"n_splits": N_SPLITS, "seed": SEED, "rul_cap": RUL_CAP, "seeds": list(SEEDS),
                  "channels_grid": list(CHANNELS_GRID), "max_epochs": MAX_EPOCHS,
                  "patience": PATIENCE, "horizon": HORIZON,
                  "evaluated_on": "validación cruzada por motor sobre train "
                                  "(test oficial sin usar)"}
        JSON_PATH.write_text(
            json.dumps(_rounded({"config": config, "subsets": results}, 6), ensure_ascii=False,
                       indent=2) + "\n", encoding="utf-8")
    # Se importa aquí porque ese módulo usa las constantes de este.
    from vigia.report_survival import write_report

    write_report()


if __name__ == "__main__":
    main()
