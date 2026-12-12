"""Evalúa LightGBM con los mismos folds que los modelos de referencia.

Uso (desde la raíz del repo, con el entorno activado):

    python -m vigia.run_lgbm

Escribe ``docs/lightgbm.md``, ``reports/lgbm.json``, las gráficas de
``docs/img/lgbm_*`` y las predicciones *out-of-fold* en
``data/interim/oof_<subset>.parquet``. Misma semilla, mismo resultado.

El test oficial no se usa aquí: solo se lee ``load_train``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # dibuja a archivo, sin abrir ventanas
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vigia.data.fault_modes import end_of_life_shift
from vigia.data.load import REPO_ROOT, load_train
from vigia.data.profile import fmt_dec, fmt_int
from vigia.evaluation.metrics import error_by_rul_bin, interval_coverage, nasa_score
from vigia.evaluation.splits import RUL_CAP
from vigia.evaluation_compare import compare_groups, compare_models, unit_errors
from vigia.models.baselines import RidgeBaseline
from vigia.models.lgbm import LEAVES_GRID, TREES_GRID, LightGBMRul
from vigia.run_baselines import (
    METRICS,
    N_SPLITS,
    SEED,
    SUBSETS,
    _pm,
    _rounded,
    cross_validate,
    representative_unit,
)

DOC_PATH = REPO_ROOT / "docs" / "lightgbm.md"
IMG_DIR = REPO_ROOT / "docs" / "img"
JSON_PATH = REPO_ROOT / "reports" / "lgbm.json"
OOF_DIR = REPO_ROOT / "data" / "interim"

LABELS = {"ridge": "Ridge", "lgbm": "LightGBM"}
BINS = {"0-29": (0, 30), "30-59": (30, 60), "60-89": (60, 90), "90-125": (90, RUL_CAP + 1)}
# Tramos en los que se compara con Ridge.
RANGES = {"global": (0, np.inf), "RUL<60": (0, 60), **BINS}


def cross_validate_lgbm(
    train: pd.DataFrame,
    make_lgbm: Callable[[], LightGBMRul] = LightGBMRul,
    n_splits: int = N_SPLITS,
    seed: int = SEED,
) -> tuple[pd.DataFrame, pd.DataFrame, list[LightGBMRul]]:
    """Ridge y LightGBM con los mismos folds, más los intervalos de LightGBM.

    Reutiliza la validación cruzada de los modelos de referencia. Devuelve las
    métricas por fold, las predicciones out-of-fold y el modelo de cada fold.
    """
    fitted: list[LightGBMRul] = []

    def factory():
        fitted.append(make_lgbm())
        return fitted[-1]

    folds, oof = cross_validate(train, {"ridge": RidgeBaseline, "lgbm": factory}, n_splits, seed)
    X = train.drop(columns="rul").reset_index(drop=True)
    for fold, model in enumerate(fitted):
        va = oof.index[oof["fold"] == fold]
        for calibrated, suffix in ((False, "_raw"), (True, "")):
            table = model.predict_interval(X.loc[va], calibrated=calibrated)
            for edge in ("p10", "p90"):
                oof.loc[va, f"lgbm_{edge}{suffix}"] = table[edge]
    # La RUL sin recortar, por si hace falta al mostrar los resultados.
    oof.insert(3, "rul_uncapped", train["rul"].to_numpy())
    return folds, oof, fitted


def coverage_table(oof: pd.DataFrame, by: str = "rul") -> list[dict]:
    """Cobertura del intervalo, global y por tramos de la columna ``by``."""
    rows = []
    for name, (lo, hi) in {"global": RANGES["global"], **BINS}.items():
        g = oof[(oof[by] >= lo) & (oof[by] < hi)]
        row = {"bin": name, "n": len(g)}
        for key, suffix in (("raw", "_raw"), ("calibrated", "")):
            low, high = g[f"lgbm_p10{suffix}"], g[f"lgbm_p90{suffix}"]
            row[key] = {
                "coverage": interval_coverage(g["rul"], low, high),
                "below_p10": float((g["rul"] < low).mean()),
                "above_p90": float((g["rul"] > high).mean()),
                "width": float((high - low).mean()),
            }
        rows.append(row)
    return rows


def tail_errors(oof: pd.DataFrame, model: str) -> dict:
    """Los errores grandes, que la media esconde."""
    error = oof[model] - oof["rul"]
    penalty = [nasa_score([t], [p]) for t, p in zip(oof["rul"], oof[model])]
    worst = np.sort(penalty)[::-1][: len(oof) // 100]
    return {
        "nasa_top1_share": float(worst.sum() / np.sum(penalty)),
        "worst_late": float(error.max()),
        "late30_near": float((error[oof["rul"] < 60] > 30).mean()),
    }


def coverage_at_cap(oof: pd.DataFrame) -> dict:
    """Cobertura calibrada en las filas del techo y en las demás."""
    inside = (oof["rul"] >= oof["lgbm_p10"]) & (oof["rul"] <= oof["lgbm_p90"])
    cap = oof["rul"] == RUL_CAP
    return {"at_cap": float(inside[cap].mean()), "below_cap": float(inside[~cap].mean())}


def sensor_importance(train: pd.DataFrame, oof: pd.DataFrame, models) -> list[dict]:
    """Peso de cada sensor (SHAP medio en valor absoluto, en ciclos).

    Se calcula en los motores de validación de cada fold, con el modelo que no
    los vio. Un sensor descartado en un fold cuenta como 0 en ese fold.
    """
    X = train.drop(columns="rul").reset_index(drop=True)
    by_fold = pd.DataFrame([
        model.sensor_contributions(X[(oof["fold"] == fold).to_numpy()]).abs().mean()
        for fold, model in enumerate(models)
    ]).fillna(0.0)
    share = by_fold.div(by_fold.sum(axis=1), axis=0)
    table = pd.DataFrame({"cycles": by_fold.mean(), "share": share.mean(),
                          "share_min": share.min(), "share_max": share.max()})
    table = table.sort_values("cycles", ascending=False, kind="stable")
    return table.rename_axis("sensor").reset_index().to_dict("records")


def fault_group_errors(train: pd.DataFrame, oof: pd.DataFrame) -> dict | None:
    """Error por motor en cada grupo de fallo (s15 sube o baja).

    Los grupos se forman mirando la vida entera, así que solo sirven para
    analizar: ningún modelo los recibe. ``None`` si solo hay un grupo.
    """
    up = end_of_life_shift(train)["s15"] > 0
    if up.all() or not up.any():
        return None
    out = {"n_units": {"sube": int(up.sum()), "baja": int((~up).sum())}}
    for name in ("global", "RUL<60"):
        lo, hi = RANGES[name]
        rows = oof[(oof["rul"] >= lo) & (oof["rul"] < hi)]
        out[name] = {}
        for model in LABELS:
            err = unit_errors(rows, model)
            in_up = up.reindex(err.index)
            out[name][model] = {
                "sube": float(err[in_up].mean()),
                "baja": float(err[~in_up].mean()),
                "diff_sube_baja": compare_groups(err[in_up], err[~in_up]),
            }
    return out


def evaluate_subset(subset: str) -> tuple[dict, pd.DataFrame]:
    """Todo lo que se publica de un subconjunto, y sus predicciones."""
    train = load_train(subset)
    folds, oof, models = cross_validate_lgbm(train)
    by_model = folds.groupby("model")
    unit = representative_unit(oof, "lgbm")
    unit_rows = oof[oof["unit"] == unit]
    result = {
        "n_units": int(train["unit"].nunique()),
        "n_rows": len(train),
        "share_rul_at_cap": float((oof["rul"] == RUL_CAP).mean()),
        "models": {
            name: {
                "mean": by_model.get_group(name)[list(METRICS)].mean().to_dict(),
                "std": by_model.get_group(name)[list(METRICS)].std().to_dict(),
                "folds": by_model.get_group(name).drop(columns="model").to_dict("records"),
                "by_rul_bin": error_by_rul_bin(oof["rul"], oof[name]).to_dict("records"),
                "bias_by_predicted_bin": [
                    float((g[name] - g["rul"]).mean())
                    for lo, hi in BINS.values()
                    for g in [oof[(oof[name] >= lo) & (oof[name] < hi)]]
                ],
                **tail_errors(oof, name),
            }
            for name in LABELS
        },
        "vs_ridge": {
            kind: {name: compare_models(oof, "lgbm", "ridge", rng, kind)
                   for name, rng in RANGES.items()}
            for kind in ("mae", "bias")
        },
        "interval_by_real_rul": coverage_table(oof, "rul"),
        "interval_by_predicted_rul": coverage_table(oof, "lgbm"),
        "coverage_at_cap": coverage_at_cap(oof),
        "sensors": sensor_importance(train, oof, models),
        "fault_groups": fault_group_errors(train, oof),
        "chosen_params": [m.params_ for m in models],
        "inner_scores": [m.inner_scores_ for m in models],
        "calibration_shift": [m.shift_.to_dict("records") for m in models],
        "representative_unit": {
            "unit": unit,
            "life_cycles": len(unit_rows),
            "mae": {m: float((unit_rows[m] - unit_rows["rul"]).abs().mean()) for m in LABELS},
        },
    }
    return result, oof


def _style(ax, muted: str) -> None:
    ax.tick_params(colors=muted, length=0)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc")


def plot_unit(rows: pd.DataFrame, subset: str, path: Path) -> None:
    """Banda P10-P90 y P50 de LightGBM frente a Ridge y la RUL real."""
    ink, muted = "#191919", "#666666"
    fig, ax = plt.subplots(figsize=(7.5, 4.6), dpi=150)
    ax.fill_between(rows["cycle"], rows["lgbm_p10"], rows["lgbm_p90"], color="#12805c",
                    alpha=0.18, lw=0, label="LightGBM, intervalo P10-P90")
    ax.plot(rows["cycle"], rows["ridge"], color="#257de0", lw=1.4, ls="--", label="Ridge")
    ax.plot(rows["cycle"], rows["lgbm"], color="#12805c", lw=1.8, label="LightGBM, P50")
    ax.plot(rows["cycle"], rows["rul"], color=ink, lw=2,
            label=f"RUL real (recortada a {RUL_CAP})")
    ax.set_title(f"{subset}, motor {rows['unit'].iloc[0]}: vida restante real y predicha",
                 loc="left", color=ink, fontsize=12, pad=24)
    ax.text(0, 1.03, "Motor de error mediano. Los modelos no lo vieron al entrenar.",
            transform=ax.transAxes, color=muted, fontsize=9)
    ax.set_xlabel("Ciclo de uso", color=muted)
    ax.set_ylabel("Ciclos restantes", color=muted)
    ax.set_xlim(1, rows["cycle"].max())
    ax.set_ylim(0, RUL_CAP + 8)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    _style(ax, muted)
    ax.legend(loc="lower left", frameon=False, fontsize=9, labelcolor=ink)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def plot_sensors(results: dict, path: Path) -> None:
    """Peso de cada sensor en las predicciones, un panel por subconjunto."""
    ink, muted = "#191919", "#666666"
    fig, axes = plt.subplots(1, len(results), figsize=(9, 5), dpi=150, sharex=True)
    for ax, (subset, r) in zip(axes, results.items()):
        table = pd.DataFrame(r["sensors"])[::-1]
        share, low, high = (100 * table[c] for c in ("share", "share_min", "share_max"))
        ax.barh(table["sensor"], share, color="#12805c", height=0.68)
        ax.hlines(table["sensor"], low, high, color=ink, lw=1)
        ax.set_title(subset, loc="left", color=ink, fontsize=11)
        ax.set_xlabel("% del peso total", color=muted)
        ax.grid(axis="x", color="#e6e6e6", lw=0.8)
        _style(ax, muted)
    fig.suptitle("Cuánto pesa cada sensor en la predicción de LightGBM", x=0.01, ha="left",
                 color=ink, fontsize=12)
    fig.text(0.01, 0.905, "Media de los 5 folds en motores no vistos. Línea: mínimo y máximo "
             "entre folds.", color=muted, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def _signed(x: float, nd: int = 1) -> str:
    x = round(x, nd) + 0.0
    return f"{'+' if x > 0 else ''}{fmt_dec(x, nd)}"


def _ci(d: dict) -> str:
    return f"{_signed(d['mean'])} [{_signed(d['lo'])}; {_signed(d['hi'])}]"


def _pct(x: float) -> str:
    return f"{fmt_dec(100 * x, 0)} %"


def _verdict(d: dict) -> str:
    """Lo que permite decir el intervalo de una diferencia de MAE."""
    if d["hi"] < 0:
        return "Mejora"
    return "Empeora" if d["lo"] > 0 else "Sin diferencia clara"


def _join(items) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} y {items[-1]}"


def build_report(results: dict) -> str:
    lines: list[str] = []
    w = lines.append

    w("# LightGBM frente a Ridge")
    w("")
    w("Documento generado por `python -m vigia.run_lgbm`. No editar a mano.")
    w("")
    w("> **Cifras de validación cruzada.** El test oficial se usó una sola vez, al final ([`examen.md`](examen.md)). Todos los números de aquí salen de validación cruzada "
      "con los motores de entrenamiento, con los mismos folds que "
      "[`baselines.md`](baselines.md). Los datos son simulaciones de la NASA.")
    w("")
    w("## Resumen")
    w("")
    for subset, r in results.items():
        ridge, lgbm = (r["models"][m]["mean"]["mae"] for m in ("ridge", "lgbm"))
        diff = r["vs_ridge"]["mae"]["global"]["diff"]
        w(f"- **{subset}**: MAE de {fmt_dec(lgbm)} ciclos frente a {fmt_dec(ridge)} de Ridge. "
          f"Por motor, la diferencia es {_ci(diff)} (IC95). {_verdict(diff)}.")
    b = {s: {m: [x["bias"] for x in r["models"][m]["by_rul_bin"]] for m in LABELS}
         for s, r in results.items()}
    for i, name in enumerate(("0-29", "30-59")):
        w(f"- **Aviso tardío con {name} ciclos reales por delante**: " + "; ".join(
            f"{_signed(b[s]['lgbm'][i])} en {s} (Ridge, {_signed(b[s]['ridge'][i])})"
            for s in results) + ".")
    late = all(b[s]["lgbm"][1] > 0 for s in results)
    if late:
        w("- El aviso tardío se reduce, pero **no desaparece**: sigue habiendo un sesgo "
          "positivo en todos los tramos por debajo de 90.")
    worse = [(s, n) for s, r in results.items() for n in BINS
             if r["vs_ridge"]["mae"][n]["diff"]["lo"] > 0]
    if worse:
        w("- **No gana en todo**: es peor que Ridge en " + _join(
            f"el tramo {n} de {s}" for s, n in worse) + ".")
    w("- El intervalo P10-P90 de LightGBM sin corregir se queda corto (cobertura de " + _join(
        f"{_pct(r['interval_by_real_rul'][0]['raw']['coverage'])} en {s}"
        for s, r in results.items()) + ", cuando debería rondar el 80 %). Calibrado sube a "
      + _join(f"{_pct(r['interval_by_real_rul'][0]['calibrated']['coverage'])} en {s}"
              for s, r in results.items()) + ", aunque no por igual en todos los tramos.")
    w("")
    w("## Resultados")
    w("")
    w(f"Media ± desviación típica entre {N_SPLITS} folds. Cuanto más cerca de 0, mejor.")
    w("")
    w("| Subconjunto | Modelo | MAE | RMSE | NASA (media por fila) | Sesgo | MAE medio por motor |")
    w("|---|---|---|---|---|---|---|")
    for subset, r in results.items():
        for name, stats in r["models"].items():
            w(f"| {subset} | {LABELS[name]} | {_pm(stats, 'mae')} | {_pm(stats, 'rmse')} | "
              f"{_pm(stats, 'nasa_mean')} | {_pm(stats, 'bias')} | "
              f"{_pm(stats, 'mae_unit_mean')} |")
    w("")
    w("La puntuación NASA mejora mucho menos que el MAE. Crece de forma exponencial y la "
      "dominan unos pocos errores grandes: el 1 % de filas con peor nota suma el "
      + _join(f"{_pct(r['models']['lgbm']['nasa_top1_share'])} en {s}" for s, r in results.items())
      + " del total de LightGBM. Es decir, LightGBM falla menos a menudo, pero cuando falla mucho no falla menos "
        "que Ridge (su peor aviso tardío es de " + _join(
          f"{fmt_dec(r['models']['lgbm']['worst_late'], 0)} ciclos en {s}, frente a "
          f"{fmt_dec(r['models']['ridge']['worst_late'], 0)}" for s, r in results.items())
      + ").")
    w("")
    w("## Comparación motor a motor")
    w("")
    w("En cada motor se resta el MAE de Ridge al de LightGBM; negativo = LightGBM falla menos. "
      "El intervalo del 95 % sale de sortear motores con repetición 10.000 veces. Si no "
      "incluye el 0, es difícil atribuir la diferencia al azar de qué motores han tocado.")
    w("")
    w("| Subconjunto | RUL real | Ridge | LightGBM | Diferencia [IC95] | Motores en que mejora | |")
    w("|---|---|---|---|---|---|---|")
    for subset, r in results.items():
        for name, c in r["vs_ridge"]["mae"].items():
            w(f"| {subset} | {'Global' if name == 'global' else name} | {fmt_dec(c['ref'])} | "
              f"{fmt_dec(c['new'])} | {_ci(c['diff'])} | {_pct(c['units_better'])} | "
              f"{_verdict(c['diff'])} |")
    w("")
    w("Cada motor cuenta igual, por eso las cifras globales no coinciden exactamente con el MAE "
      "por filas de la tabla anterior. El intervalo recoge la variación entre motores, pero no "
      "la de volver a entrenar con otra muestra, así que es algo optimista. Tampoco corrige "
      "por mirar varios tramos a la vez.")
    w("")
    w("## ¿Avisa tarde?")
    w("")
    w("Sesgo = predicha menos real. Positivo = el modelo cree que queda más de lo que queda. La "
      "última columna es el cambio de sesgo por motor con su IC95.")
    w("")
    w("| Subconjunto | RUL real | Ridge | LightGBM | Cambio [IC95] |")
    w("|---|---|---|---|---|")
    for subset, r in results.items():
        for i, name in enumerate(BINS):
            w(f"| {subset} | {name} | {_signed(b[subset]['ridge'][i])} | "
              f"{_signed(b[subset]['lgbm'][i])} | {_ci(r['vs_ridge']['bias'][name]['diff'])} |")
    w("")
    w("Con menos de 60 ciclos reales, los avisos más de 30 ciclos tarde pasan " + _join(
        f"del {fmt_dec(100 * r['models']['ridge']['late30_near'])} % al "
        f"{fmt_dec(100 * r['models']['lgbm']['late30_near'])} % de las filas en {s}"
        for s, r in results.items()) + ".")
    w("")
    w("Parte del sesgo que queda es inevitable al mirarlo por RUL **real**: si el modelo duda, "
      "su respuesta se va hacia valores intermedios, y en los motores gastados eso es pasarse. "
      "En la práctica solo se conoce la predicción, así que conviene mirarlo también al revés: "
      "cuando el modelo **dice** un valor, ¿cuánto se desvía de media?")
    w("")
    w("| Subconjunto | Modelo | " + " | ".join(f"Dice {n}" for n in BINS) + " |")
    w("|---|---|" + "---|" * len(BINS))
    for subset, r in results.items():
        for m, label in LABELS.items():
            w(f"| {subset} | {label} | " + " | ".join(
                _signed(x) for x in r["models"][m]["bias_by_predicted_bin"]) + " |")
    w("")
    w("## Intervalo P10-P90: ¿acierta el 80 %?")
    w("")
    w("Cobertura = porcentaje de filas en que la RUL real cae dentro del intervalo. «Por "
      "debajo» es el fallo peligroso: quedaba menos vida que el P10. Lo ideal es 10 % por "
      "debajo y 10 % por encima.")
    for subset, r in results.items():
        w("")
        w(f"**{subset}**")
        w("")
        w("| RUL real | Filas | Cobertura sin calibrar | Cobertura calibrada | Por debajo "
          "de P10 (sin → con) | Por encima de P90 (sin → con) | Ancho en ciclos (sin → con) |")
        w("|---|---|---|---|---|---|---|")
        for row in r["interval_by_real_rul"]:
            raw, cal = row["raw"], row["calibrated"]
            w(f"| {'Global' if row['bin'] == 'global' else row['bin']} | {fmt_int(row['n'])} | "
              f"{_pct(raw['coverage'])} | {_pct(cal['coverage'])} | "
              f"{_pct(raw['below_p10'])} → {_pct(cal['below_p10'])} | "
              f"{_pct(raw['above_p90'])} → {_pct(cal['above_p90'])} | "
              f"{fmt_dec(raw['width'], 0)} → {fmt_dec(cal['width'], 0)} |")
    w("")
    low = {s: r["interval_by_real_rul"][3]["calibrated"] for s, r in results.items()}
    w("**El punto débil está entre 60 y 89 ciclos reales**: aun calibrado, la cobertura es de "
      + _join(f"{_pct(c['coverage'])} en {s}" for s, c in low.items())
      + ", y la RUL real cae por debajo del P10 en el "
      + _join(f"{_pct(c['below_p10'])} en {s}" for s, c in low.items())
      + " de las filas, no en el 10 %. Ahí el modelo aún confunde motores que empiezan a "
        "gastarse con motores sanos.")
    w("")
    w(f"**Cuidado con la cobertura global: el recorte a {RUL_CAP} la infla.** Cuando la RUL real "
      f"es {RUL_CAP}, basta con que el P90 llegue al techo para no fallar por arriba, y en un "
      "motor sano eso es fácil. Esas filas pesan mucho en la media. Separándolas, la cobertura "
      "calibrada queda así:")
    w("")
    w(f"| Subconjunto | Filas con RUL real = {RUL_CAP} | Cobertura en ellas | Cobertura en el "
      "resto |")
    w("|---|---|---|---|")
    for subset, r in results.items():
        c = r["coverage_at_cap"]
        w(f"| {subset} | {_pct(r['share_rul_at_cap'])} | {_pct(c['at_cap'])} | "
          f"{_pct(c['below_cap'])} |")
    w("")
    w("### Cómo se calibra")
    w("")
    w("Se usa el método conformal (CQR). Los motores de entrenamiento de cada fold se reparten "
      "en 4 grupos internos; cada grupo lo predice un modelo que no lo ha visto y se mide "
      "cuánto se sale la RUL real por cada lado. Con eso se desplazan P10 y P90, cada uno por "
      "su cuenta. Los motores con los que luego se mide la cobertura no intervienen.")
    w("")
    w("La corrección depende de la RUL **predicha** (0-30, 30-60, 60-90 y más de 90), porque la "
      "real no se conoce al predecir. Por eso la cobertura se iguala bien en los tramos de RUL "
      "predicha y no tanto en los de RUL real:")
    w("")
    w("| Subconjunto | " + " | ".join(f"Dice {n}" for n in BINS) + " |")
    w("|---|" + "---|" * len(BINS))
    for subset, r in results.items():
        w(f"| {subset} | " + " | ".join(
            _pct(row["calibrated"]["coverage"])
            for row in r["interval_by_predicted_rul"][1:]) + " |")
    w("")
    w("El precio de calibrar es un intervalo más ancho, sobre todo a media vida. No es una "
      "garantía para cada motor: los ciclos de un mismo motor se parecen, y en un motor raro "
      "el intervalo puede fallar durante muchos ciclos seguidos.")
    w("")
    w("## Qué sensores pesan más")
    w("")
    w("Para cada predicción, SHAP reparte entre las variables los ciclos que suman o restan. "
      "Aquí se juntan las tres variables de cada sensor (valor, media y pendiente) y se hace la "
      "media del valor absoluto en motores no vistos.")
    w("")
    w("![Peso de cada sensor en FD001 y FD004](img/lgbm_sensores.png)")
    w("")
    for subset, r in results.items():
        top = r["sensors"][:5]
        w(f"- **{subset}**: " + _join(f"{t['sensor']} ({_pct(t['share'])})" for t in top)
          + f". Entre los cinco suman el {_pct(sum(t['share'] for t in top))}.")
    w("")
    w("Esto dice en qué se apoya el modelo, no qué causa la avería. Muchos sensores se mueven a "
      "la vez y el modelo puede repartir el peso entre ellos de forma distinta en cada fold (las "
      "líneas de la gráfica): el orden exacto no es fiable.")
    w("")
    w("## ¿Acierta igual con los dos modos de fallo de FD004?")
    w("")
    w("En [`baselines.md`](baselines.md) se vio que los motores de FD004 forman dos grupos "
      "opuestos según si el sensor s15 sube o baja al final. Ningún modelo recibe ese grupo: "
      "solo se usa aquí para analizar. MAE medio por motor:")
    w("")
    groups = results["FD004"]["fault_groups"]
    n = groups["n_units"]
    w(f"| RUL real | Modelo | s15 sube ({n['sube']} motores) | s15 baja ({n['baja']} motores) | "
      "Diferencia [IC95] |")
    w("|---|---|---|---|---|")
    for name in ("global", "RUL<60"):
        for m, label in LABELS.items():
            g = groups[name][m]
            w(f"| {'Global' if name == 'global' else name} | {label} | {fmt_dec(g['sube'])} | "
              f"{fmt_dec(g['baja'])} | {_ci(g['diff_sube_baja'])} |")
    w("")
    near = {m: groups["RUL<60"][m] for m in LABELS}
    if all(near["lgbm"][g] < near["ridge"][g] for g in ("sube", "baja")):
        w("LightGBM reduce el error en los dos grupos.")
    d = near["lgbm"]["diff_sube_baja"]
    if d["lo"] > 0 or d["hi"] < 0:
        worst = "sube" if d["mean"] > 0 else "baja"
        gain = {g: near["ridge"][g] - near["lgbm"][g] for g in ("sube", "baja")}
        w(f"Pero **no acierta igual en ambos**: cerca del fallo se equivoca más cuando s15 "
          f"{worst}. Frente a Ridge gana {fmt_dec(gain['sube'])} ciclos en el grupo que sube y "
          f"{fmt_dec(gain['baja'])} en el que baja. El error medio de FD004 esconde esa "
          "diferencia. El dataset no dice qué modo tiene cada motor, así que no se puede saber "
          "a qué avería corresponde.")
    w("")
    w("## Un motor de ejemplo")
    w("")
    w("Se elige por regla: el motor de MAE mediano con LightGBM. Intervalo ya calibrado.")
    for subset, r in results.items():
        u = r["representative_unit"]
        w("")
        w(f"![Intervalo, predicción y RUL real del motor {u['unit']} de {subset}]"
          f"(img/lgbm_{subset}.png)")
        w("")
        w(f"{subset}, motor {u['unit']}: {u['life_cycles']} ciclos de vida. MAE de "
          f"{fmt_dec(u['mae']['lgbm'])} con LightGBM y {fmt_dec(u['mae']['ridge'])} con Ridge.")
    w("")
    w("## Cómo está hecho")
    w("")
    w("- **Variables**: las mismas que Ridge (valor, media y pendiente de 30 ciclos por sensor, "
      "normalizadas por régimen). LightGBM tampoco recibe la edad del motor.")
    w("- **Tres modelos**: uno por cuantil (P10, P50 y P90). Si se cruzan, manda P50. Todo se "
      f"limita a [0, {RUL_CAP}].")
    w("- **Hiperparámetros**: rejilla pequeña, "
      f"{_join(str(x) for x in LEAVES_GRID)} hojas por {_join(str(x) for x in TREES_GRID)} "
      "árboles, elegida con los 4 grupos internos de cada fold por el MAE de P50. El resto se "
      "fijó de antemano. Las combinaciones elegidas están en `reports/lgbm.json`.")
    edge = [f"{sum(p['n_trees'] == TREES_GRID[-1] for p in r['chosen_params'])} de {N_SPLITS} "
            f"folds en {s}" for s, r in results.items()]
    w(f"- El máximo de árboles ({TREES_GRID[-1]}) sale elegido en {_join(edge)}. Con más "
      "árboles quizá mejoraría algo; no se amplió la rejilla después de ver los resultados.")
    w("- **Punto de partida**: LightGBM arranca por defecto desde el cuantil que busca. Con la "
      f"RUL recortada, el P90 es justo {RUL_CAP} y el modelo se queda bloqueado respondiendo "
      f"siempre {RUL_CAP}. Aquí los tres arrancan desde la media.")
    w("- **Sin fugas**: medias por régimen, hiperparámetros y calibración salen solo de los "
      "motores de entrenamiento de cada fold. Hay tests que alteran los motores de validación, o "
      "el futuro de un motor, y comprueban que nada cambia.")
    w("- **Reproducible**: semilla, modo determinista y número de hilos fijos.")
    w("")
    w("## Limitaciones")
    w("")
    w("- Los mismos grupos internos eligen los hiperparámetros y calibran el intervalo. Con una "
      "rejilla tan pequeña el efecto debería ser pequeño, y la cobertura publicada se mide fuera.")
    w(f"- Con la RUL recortada a {RUL_CAP}, el modelo no distingue entre 125 y 250 ciclos "
      "restantes.")
    w("- Estos números no son comparables con los de los artículos, que suelen evaluar el último "
      "ciclo de cada motor del test oficial.")
    w("- C-MAPSS es una simulación. Nada de esto garantiza el mismo error en motores reales.")
    w("")
    return "\n".join(lines)


def main() -> None:
    results = {}
    for subset in SUBSETS:
        results[subset], oof = evaluate_subset(subset)
        OOF_DIR.mkdir(parents=True, exist_ok=True)
        oof.to_parquet(OOF_DIR / f"oof_{subset}.parquet", index=False)
        unit = results[subset]["representative_unit"]["unit"]
        plot_unit(oof[oof["unit"] == unit], subset, IMG_DIR / f"lgbm_{subset}.png")
        for name, stats in results[subset]["models"].items():
            print(f"{subset} {name:6s} MAE {stats['mean']['mae']:6.2f}  "
                  f"RMSE {stats['mean']['rmse']:6.2f}  NASA {stats['mean']['nasa_mean']:7.2f}")
    config = {"n_splits": N_SPLITS, "seed": SEED, "rul_cap": RUL_CAP,
              "leaves_grid": list(LEAVES_GRID), "trees_grid": list(TREES_GRID),
              "evaluated_on": "validación cruzada por motor sobre train (test oficial sin usar)"}
    JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    JSON_PATH.write_text(
        json.dumps(_rounded({"config": config, "subsets": results}), ensure_ascii=False,
                   indent=2) + "\n", encoding="utf-8")
    plot_sensors(results, IMG_DIR / "lgbm_sensores.png")
    DOC_PATH.write_text(build_report(results), encoding="utf-8")
    print(f"Escrito {DOC_PATH}\nEscrito {JSON_PATH}")


if __name__ == "__main__":
    main()
