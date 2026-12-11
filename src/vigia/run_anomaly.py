"""Evalúa alertas en C-MAPSS simulado y escribe un informe reproducible."""

from __future__ import annotations

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vigia.data.load import REPO_ROOT, load_train
from vigia.data.fault_modes import end_of_life_shift
from vigia.evaluation.splits import unit_kfold, assert_no_unit_overlap
from vigia.models.anomaly import HealthyDetector, causal_median, sustained_alert


def cross_validate(train: pd.DataFrame):
    """Cada motor se puntúa una vez, con un modelo que no lo ha visto."""
    X = train.drop(columns="rul").reset_index(drop=True)
    oof = train[["unit", "cycle", "rul"]].reset_index(drop=True).copy()
    oof = oof.assign(fold=-1, raw_score=np.nan, score=np.nan, alert=False)
    folds = []
    for fold, (tr, va) in enumerate(unit_kfold(X.unit, n_splits=5, seed=42)):
        assert_no_unit_overlap(X.iloc[tr].unit, X.iloc[va].unit)
        model = HealthyDetector().fit(X.iloc[tr])
        raw_scores = model.raw_score_samples(X.iloc[va])
        scores = causal_median(X.iloc[va], raw_scores, model.window)
        oof.loc[va, "fold"] = fold
        oof.loc[va, "score"] = scores
        oof.loc[va, "raw_score"] = raw_scores
        oof.loc[va, "alert"] = sustained_alert(X.iloc[va], scores, model.threshold_, model.k)
        folds.append({"fold": fold, "threshold": model.threshold_,
                      "fit_units": model.fit_units_.tolist(),
                      "calibration_units": model.calibration_units_.tolist(),
                      "validation_units": sorted(X.iloc[va].unit.unique().tolist())})
    return oof, folds


def first_alerts(oof):
    return (oof[oof.alert].sort_values(["unit", "cycle"])
            .groupby("unit", sort=True).first().reset_index())


def summarize(oof, folds):
    """Porcentajes por motor salvo la tasa de ciclos sanos sobre umbral."""
    first = first_alerts(oof)
    lead = first.rul.to_numpy()
    n = oof.unit.nunique()
    thresholds = oof.fold.map({f["fold"]: f["threshold"] for f in folds})
    healthy = oof.cycle <= 30
    return {"n_units": int(n), "n_alerted": len(first),
            "n_without_alert": int(n - len(first)),
            "before_failure_pct": float(100 * (lead > 0).sum() / n) if n else None,
            "at_failure_count": int((lead == 0).sum()),
            "lead_median": float(np.median(lead)) if len(lead) else None,
            "lead_p10": float(np.quantile(lead, 0.1)) if len(lead) else None,
            "lead_p90": float(np.quantile(lead, 0.9)) if len(lead) else None,
            "lead_min": float(lead.min()) if len(lead) else None,
            "late_among_alerted_pct": float(100 * (lead < 20).mean()) if len(lead) else None,
            "early_count": int((lead > 125).sum()),
            "early_all_units_pct": float(100 * (lead > 125).sum() / n) if n else None,
            "healthy_cycles": int(healthy.sum()),
            "healthy_cycles_available": int((healthy & oof.score.notna()).sum()),
            "healthy_above_threshold_pct": float(100 * (oof.score[healthy] > thresholds[healthy]).mean())}


def robustness_check(oof, folds):
    """Sustituye un pico crudo y comprueba la primera confirmación original.

    Ventana t-8,...,t, incluido el ciclo de confirmación t: son los nueve
    ciclos que alimentan las cinco medianas. Empates: primer máximo.
    Se conservan modelo y umbral; no se vuelve a ajustar ni calibrar.
    """
    thresholds = {f["fold"]: f["threshold"] for f in folds}
    details = []
    for first in first_alerts(oof).itertuples(index=False):
        rows = oof[oof.unit == first.unit].sort_values("cycle").reset_index(drop=True)
        window = rows.index[rows.cycle.between(first.cycle - 8, first.cycle)]
        raw = rows.raw_score.to_numpy(copy=True)
        peak = int(window[np.argmax(raw[window])])
        replacement = float(np.median(raw[window]))
        raw[peak] = replacement
        scores = causal_median(rows, raw, window=5)
        alerts = sustained_alert(rows, scores, thresholds[first.fold], k=5)
        confirmed = np.flatnonzero(alerts)
        new_cycle = int(rows.cycle.iloc[confirmed[0]]) if len(confirmed) else None
        original_pos = int(rows.index[rows.cycle == first.cycle][0])
        details.append({"unit": int(first.unit), "original_cycle": int(first.cycle),
                        "peak_cycle": int(rows.cycle.iloc[peak]), "replacement": replacement,
                        "lost_at_original_cycle": bool(not alerts[original_pos]),
                        "new_cycle": new_cycle})
    return {"n_checked": len(details),
            "lost_at_original_cycle": sum(d["lost_at_original_cycle"] for d in details),
            "without_later_alert": sum(d["new_cycle"] is None for d in details),
            "details": details}


def representative_unit(oof):
    """Mediana inferior de antelación entre avisados; empate por motor."""
    first = first_alerts(oof).sort_values(["rul", "unit"])
    if first.empty:
        return int(oof.unit.min())
    return int(first.iloc[(len(first) - 1) // 2].unit)


def plot_unit(oof, folds, subset, unit):
    rows = oof[oof.unit == unit].sort_values("cycle")
    threshold = next(f["threshold"] for f in folds if f["fold"] == rows.fold.iloc[0])
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    ax.plot(rows.cycle, rows.score, color="#257de0", label="Puntuación suavizada")
    ax.axhline(threshold, color="#666666", ls="--", label="Umbral de calibración")
    alerted = rows[rows.alert]
    if not alerted.empty:
        ax.axvline(alerted.cycle.iloc[0], color="#d75b28", label="Alerta confirmada")
    ax.set(title=f"{subset}, motor {unit}: datos simulados", xlabel="Ciclo",
           ylabel="Mahalanobis al cuadrado (mediana de 5 ciclos)")
    ax.legend(frameon=False)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    path = REPO_ROOT / "docs" / "img" / f"anomaly_{subset}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def build_report(results):
    lines = ["# Detector de anomalías", "",
             "Generado por `python -m vigia.run_anomaly`. NASA C-MAPSS contiene datos simulados.", "",
             "## En pocas palabras", "",
             "El detector compara los sensores con los de motores al principio de su vida. "
             "Avisa cuando ve un cambio que se mantiene: un pico aislado, o dos seguidos, "
             "no bastan por sí solos si el resto de ciclos está por debajo del umbral. "
             "No calcula cuánto queda hasta el fallo ni identifica una pieza rota.", "",
             "Una primera versión con media móvil se descartó: un solo pico podía elevar "
             "cinco medias seguidas y confirmar una alerta que parecía sostenida. "
             "El defecto se detectó después de ver la validación; se cambió a mediana para "
             "resistir uno o dos picos, sin probar variantes para elegir la que diera mejores cifras. "
             "Por tanto, estos resultados revisados no son una evaluación nueva e independiente.", "",
             "## Método y separación de motores", "",
             "Se usa solo load_train de FD001 y FD004; el test oficial queda sin usar. "
             "Validación por motor con unit_kfold(n_splits=5, seed=42). "
             "Dentro de cada fold se reserva al azar el 25 % de motores (redondeo hacia arriba, "
             "semilla 42) para fijar el umbral; el resto sirve para aprender el estado sano. "
             "Ningún motor está a la vez en ajuste, calibración o validación dentro de un fold.", "",
             "Los ciclos 1–30 se suponen sanos. Solo esos ciclos de ajuste determinan sensores, "
             "medias y desviaciones por régimen y covarianza. Se reutiliza la normalización por "
             "régimen de FeatureBuilder, sin sus medias ni pendientes temporales. "
             "Los sensores constantes se omiten; un régimen desconocido produce un error.", "",
             "Mahalanobis al cuadrado mide cuánto se aparta el conjunto de sensores del estado "
             "sano, teniendo en cuenta que algunos se mueven juntos. Se conserva una regularización "
             "del 10 % para que la comparación sea estable. Frente a PCA, no descarta direcciones "
             "en las que podría aparecer un cambio.", "",
             "La puntuación para alertar es la mediana de las cinco puntuaciones crudas más "
             "recientes del mismo motor, incluido el ciclo actual. Se esperan cinco ciclos "
             "consecutivos completos: los primeros cuatro tienen score no disponible (NaN), "
             "no cuentan para una racha ni para calibrar. Tras un hueco se vuelve a esperar. "
             "La primera alerta posible es en el ciclo 9. Así, ni uno ni dos picos iniciales "
             "pueden confirmar por sí solos un aviso.", "",
             "El umbral es el percentil 99 (interpolación lineal) de las medianas disponibles "
             "en los ciclos 1–30 de calibración. La alerta exige 5 ciclos consecutivos estrictamente "
             "por encima; un hueco rompe la racha. Se fecha al confirmar y queda activada. "
             "Se mantienen los demás parámetros de la primera versión. La mediana y la espera "
             "inicial se fijaron por la propiedad de resistencia a picos, antes de esta ejecución.", "",
             "## Resultados", "",
             "Se agrupan todas las predicciones de validación. La RUL no se recorta y se usa "
             "solo para evaluar. Antelación = RUL en la primera confirmación, entre motores "
             "avisados (incluye margen cero). Antes del fallo exige margen > 0. "
             "El porcentaje con margen < 20 usa como denominador los avisados; el de avisos "
             "muy tempranos (RUL > 125), todos los motores. La última columna cuenta ciclos, "
             "no alertas sostenidas, en los primeros 30 ciclos de validación: el denominador "
             "incluye los cuatro ciclos iniciales sin puntuación, que no superan el umbral. "
             "P10 y P90 delimitan el 80 % central de los márgenes de aviso.", "",
             "| Conjunto | Motores | Sin aviso | Antes del fallo % | Mediana | P10 | P90 | Mínimo | Margen <20 % | Muy tempranos % (n) | Sanos sobre umbral % |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    def number(x):
        return "—" if x is None else f"{x:.2f}"
    for subset, result in results.items():
        for label, metrics in [(subset, result["metrics"]), *[(f"{subset}: {g}", m) for g, m in result["groups"].items()]]:
            cells = [number(metrics[key]) for key in ("before_failure_pct", "lead_median", "lead_p10", "lead_p90", "lead_min", "late_among_alerted_pct")]
            lines.append(f"| {label} | {metrics['n_units']} | {metrics['n_without_alert']} | " + " | ".join(cells)
                         + f" | {number(metrics['early_all_units_pct'])} ({metrics['early_count']}) | {number(metrics['healthy_above_threshold_pct'])} |")
    lines += ["", "Los grupos de FD004 son descriptivos: signo del cambio de s15 entre inicio "
              "y final según end_of_life_shift. Usan la vida completa solo después de predecir; "
              "no son etiquetas verificadas de piezas y nunca entran en ajuste ni calibración.", "",
              "## Comprobación frente a picos", "",
              "Para cada primera alerta confirmada en el ciclo t, se toman las nueve puntuaciones "
              "crudas desde t−8 hasta t, incluido t. Son las que alimentan las cinco medianas que "
              "confirman el aviso. Se sustituye solo el mayor pico por la mediana de esa ventana "
              "(en empates, el primero) y se recalculan puntuaciones y alertas con el mismo umbral.", "",
              "Se cuentan los avisos que ya no están confirmados en su fecha original y, por "
              "separado, los motores que quedan sin aviso hasta el final. El primer recuento "
              "incluye avisos retrasados. Es una comprobación posterior de sensibilidad, no "
              "un paso del detector ni una forma de elegir parámetros.", "",
              "| Conjunto | Avisos comprobados | No se confirman en la fecha original | Sin aviso hasta el final |",
              "|---|---:|---:|---:|"]
    for subset, result in results.items():
        r = result["robustness"]
        lines.append(f"| {subset} | {r['n_checked']} | {r['lost_at_original_cycle']} | {r['without_later_alert']} |")
    lines += ["",
              "## Ejemplos elegidos por regla", "",
              "Se ordenan los motores avisados por antelación y después por número de motor; "
              "se toma la mediana inferior. Sin avisos se usaría el motor de menor número."]
    for subset, result in results.items():
        m = result["metrics"]
        lines += ["", f"{subset}: {m['n_without_alert']} motores sin aviso; {m['at_failure_count']} avisos en el ciclo del fallo. "
                  f"Motor mostrado: {result['representative_unit']}.", "",
                  f"![Puntuación y alerta de {subset}](img/anomaly_{subset}.png)"]
    lines += ["", "## Aportes por sensor y límites", "",
              "contributions(X) devuelve por ciclo z_j · (Pz)_j, con z centrado y P la precisión "
              "regularizada, sin suavizar. Su suma es raw_score, la puntuación cruda del ciclo. "
              "No suma score: esa columna es la mediana temporal usada para alertar. "
              "Puede haber aportes negativos por las correlaciones: para colorear se recomienda "
              "una escala con colores distintos para valores positivos y negativos. Los sensores "
              "omitidos aportan cero. Para calcular score hay que proporcionar la historia desde "
              "el ciclo 1; los aportes crudos solo necesitan el ciclo actual. No se guarda estado "
              "entre llamadas.", "",
              "Los aportes indican sensores desviados, no diagnostican la pieza rota. "
              "Los primeros 30 ciclos son una suposición de salud, no una etiqueta comprobada. "
              "Un aviso con RUL > 125 es una posible falsa alarma, no una prueba: todos estos "
              "motores terminan fallando y faltan controles que permanezcan sanos. El cuantil "
              "no garantiza una tasa de falsas alarmas por motor; la dependencia temporal y "
              "el suavizado influyen en las rachas. Este detector no estima RUL. Los resultados "
              "de una simulación no establecen su utilidad en una instalación.", "",
              "El JSON guarda umbrales, reparto de motores y métricas por fold. Los parquet "
              "guardan unit, cycle, rul, fold, raw_score, score y alert; alert es el estado persistente "
              "desde la primera confirmación.", ""]
    return "\n".join(lines)


def main():
    results = {}
    for subset in ("FD001", "FD004"):
        train = load_train(subset)
        oof, folds = cross_validate(train)
        metrics = summarize(oof, folds)
        for f in folds:
            f["metrics"] = summarize(oof[oof.fold == f["fold"]], folds)
        groups = {}
        if subset == "FD004":
            shift = end_of_life_shift(train)
            for name, mask in (("s15 sube", shift.s15 > 0), ("s15 baja", shift.s15 <= 0)):
                groups[name] = summarize(oof[oof.unit.isin(shift.index[mask])], folds)
        unit = representative_unit(oof)
        robustness = robustness_check(oof, folds)
        results[subset] = {"metrics": metrics, "groups": groups, "folds": folds,
                           "robustness": robustness,
                           "representative_unit": unit}
        plot_unit(oof, folds, subset, unit)
        path = REPO_ROOT / "data" / "interim" / f"anomaly_{subset}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        oof.to_parquet(path, index=False)
        print(subset, json.dumps(metrics, ensure_ascii=False))
        print(subset, "robustez", {k: v for k, v in robustness.items() if k != "details"})
    config = vars(HealthyDetector()) | {"n_splits": 5, "source": "train, datos simulados",
                                       "smoothing": "mediana causal, ventana completa",
                                       "warmup": "NaN hasta reunir 5 ciclos consecutivos"}
    path = REPO_ROOT / "reports" / "anomaly.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"config": config, "subsets": results}, ensure_ascii=False,
                               indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (REPO_ROOT / "docs" / "anomalias.md").write_text(build_report(results), encoding="utf-8")


if __name__ == "__main__":
    main()
