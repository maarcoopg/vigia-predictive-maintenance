"""Examen oficial en dos fases. Predecir nunca importa el lector de respuestas."""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from vigia.data.load import CMAPS_DIR, REPO_ROOT, load_test, load_train, sha256_of
from vigia.evaluation.metrics import brier, interval_coverage, log_loss, mae, nasa_score, rmse
from vigia.evaluation_compare import bootstrap_mean

SUBSETS = ("FD001", "FD004")
FROZEN_COMMIT = "0f3e55b"  # commit publicado con las predicciones, antes de puntuar
MODELS = {"survival": "Red", "lgbm": "LightGBM", "mezcla": "Mezcla"}
PROTOCOL = {
    "models": MODELS, "mixture_weights": {"survival": 0.5, "lgbm": 0.5},
    "targets": ["uncapped", "cap125"],
    "metrics": ["rmse", "mae", "bias", "phm08_sum", "worst_late"],
    "worst_late_definition": "max(0, max(pred - real))",
    "bootstrap": {"n_boot": 10000, "seed": 42, "level": 0.95,
                  "comparisons": ["survival-lgbm", "mezcla-lgbm"],
                  "losses": ["absolute", "squared"], "unit": "motor"},
    "risk": {"horizon": 30, "models": ["risk_30", "lgbm_risk_30"],
             "metrics": ["brier", "log_loss", "n_positive"]},
    "intervals": {"models": ["survival", "lgbm"], "target": "cap125",
                  "metrics": ["coverage", "mean_width"]},
}


def utc():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def git_commit(root):
    """Lee HEAD y su ref (también refs empaquetadas), sin ejecutar git."""
    git = root / ".git"
    if git.is_file():
        git = (root / git.read_text().strip().removeprefix("gitdir: ")).resolve()
    head = (git / "HEAD").read_text().strip()
    if not head.startswith("ref: "):
        return head
    ref = head[5:]
    common = git
    if (git / "commondir").exists():
        common = (git / (git / "commondir").read_text().strip()).resolve()
    for base in (git, common):
        if (base / ref).exists():
            return (base / ref).read_text().strip()
    for line in (common / "packed-refs").read_text().splitlines():
        if line.endswith(" " + ref):
            return line.split()[0]
    raise ValueError("No se pudo resolver HEAD")


def predict_subset(train, test):
    from vigia.models.survival import SurvivalRul, interval_from_cdf, risk_at
    from vigia.models.lgbm import LightGBMRul
    from vigia.models.lgbm_risk import LightGBMRisk

    X, y = train.drop(columns="rul").reset_index(drop=True), train.rul.to_numpy()
    test = test.sort_values(["unit", "cycle"]).reset_index(drop=True)
    print("  Entrenando SurvivalRul", flush=True)
    net = SurvivalRul().fit(X, y)
    cdf = net.predict_cdf(test)
    interval = interval_from_cdf(cdf, index=test.index)
    out = test[["unit", "cycle"]].rename(columns={"cycle": "n_cycles"}).copy()
    for target, source in (("survival", "p50"), ("survival_p10", "p10"),
                           ("survival_p90", "p90")):
        out[target] = interval[source]
    for horizon in (15, 30, 50):
        out[f"risk_{horizon}"] = risk_at(cdf, horizon)
    print("  Entrenando LightGBMRul (selección y calibración)", flush=True)
    lgbm = LightGBMRul().fit(X, y)
    interval = lgbm.predict_interval(test, calibrated=True)
    for target, source in (("lgbm", "p50"), ("lgbm_p10", "p10"), ("lgbm_p90", "p90")):
        out[target] = interval[source]
    print("  Entrenando LightGBMRisk a 30 ciclos", flush=True)
    risk = LightGBMRisk(horizon=30).fit(X, y)
    out["lgbm_risk_30"] = risk.predict_risk(test)
    out["mezcla"] = (out.survival + out.lgbm) / 2
    return out.groupby("unit", sort=True).tail(1).reset_index(drop=True)


def predecir(root=REPO_ROOT, data_dir=CMAPS_DIR):
    directory = root / "reports" / "test"
    directory.mkdir(parents=True, exist_ok=True)
    if any((directory / f).exists() for f in ("congelado.json", "resultado.json", "evaluacion_iniciada.json")):
        raise FileExistsError("Ya hay una congelación o evaluación; no se sobrescribe.")
    started = time.perf_counter()
    frozen = {"created_utc": utc(), "commit": git_commit(root), "protocol": PROTOCOL,
              "versions": {p: version(p) for p in ("numpy", "pandas", "lightgbm", "torch")},
              "files": {}, "cv": {}}
    for subset in SUBSETS:
        print(subset, flush=True)
        raw = data_dir / f"test_{subset}.txt"
        before = sha256_of(raw)
        predictions = predict_subset(load_train(subset, data_dir), load_test(subset, data_dir))
        if sha256_of(raw) != before:
            raise ValueError("El test cambió durante la predicción")
        path = directory / f"predicciones_{subset}.csv"
        predictions.to_csv(path, index=False)
        frozen["files"][subset] = {"csv": path.name, "sha256": sha256_of(path),
                                   "test_file": raw.name, "test_sha256": before,
                                   "n_units": len(predictions)}
    for name in ("survival", "lgbm"):
        path = root / "reports" / f"{name}.json"
        if path.exists():
            report = json.loads(path.read_text(encoding="utf-8"))
            frozen["cv"][name] = {s: report["subsets"][s]["models"][name]["mean"] for s in SUBSETS}
    frozen["elapsed_seconds"] = time.perf_counter() - started
    frozen["completed_utc"] = utc()
    write_json(directory / "congelado.json", frozen)
    print(f"Congelado en {frozen['elapsed_seconds']:.1f} segundos", flush=True)


def evaluate(predictions, truth):
    joined = predictions.merge(truth, on="unit", how="outer", validate="1:1", indicator=True)
    if not joined["_merge"].eq("both").all():
        raise ValueError("Los motores de predicciones y respuestas no coinciden")
    real = joined.rul_final.to_numpy(dtype=float)
    result = {"n_units": len(joined), "targets": {}}
    for target, y in (("uncapped", real), ("cap125", np.minimum(real, 125))):
        metrics, differences = {}, {}
        for model in MODELS:
            p = joined[model].to_numpy()
            err = p - y
            metrics[model] = {"rmse": rmse(y, p), "mae": mae(y, p), "bias": float(err.mean()),
                              "phm08_sum": nasa_score(y, p, reduce="sum"),
                              "worst_late": float(max(0, err.max()))}
        for model in ("survival", "mezcla"):
            a, b = joined[model].to_numpy() - y, joined.lgbm.to_numpy() - y
            differences[model + "-lgbm"] = {
                "absolute": bootstrap_mean(np.abs(a) - np.abs(b), n_boot=10000, seed=42),
                "squared": bootstrap_mean(a ** 2 - b ** 2, n_boot=10000, seed=42)}
        result["targets"][target] = {"metrics": metrics, "differences": differences}
    label = real <= 30
    result["risk"] = {"n_positive": int(label.sum()), "models": {
        m: {"brier": brier(label, joined[m]), "log_loss": log_loss(label, joined[m])}
        for m in ("risk_30", "lgbm_risk_30")}}
    result["intervals"] = {m: {
        "coverage": interval_coverage(np.minimum(real, 125), joined[m + "_p10"], joined[m + "_p90"]),
        "mean_width": float((joined[m + "_p90"] - joined[m + "_p10"]).mean())}
        for m in ("survival", "lgbm")}
    return result


def build_report(result):
    from vigia.run_costs import es

    frozen = result["frozen"]
    lines = ["# Examen final C-MAPSS", "",
             "En las dos fases de este programa, las predicciones se generaron y guardaron "
             "antes de leer las respuestas para puntuar. "
             "La mezcla tiene peso fijo 50/50 y no tiene intervalo propio.", "",
             "Son datos simulados por la NASA. En el test solo cuenta el último ciclo de cada motor. "
             "Las cifras no son comparables 1:1 con la CV, que evalúa todos los ciclos y recorta la RUL a 125. "
             "Las referencias de CV son medias entre folds, tomadas de reports/survival.json y reports/lgbm.json.", "",
             "## En pocas palabras", "",
             "Diferencias por motor frente a LightGBM, con la RUL sin recortar (tabla principal):", ""]
    for subset, r in result["subsets"].items():
        for pair, losses in r["targets"]["uncapped"]["differences"].items():
            name = MODELS[pair.removesuffix("-lgbm")]
            parts = []
            for loss, d in losses.items():
                what = "error medio" if loss == "absolute" else "errores grandes"
                verdict = ("gana LightGBM" if d["lo"] > 0 else f"gana {name}" if d["hi"] < 0
                           else "sin diferencia concluyente")
                parts.append(f"{what}: {verdict}")
            lines.append(f"- **{subset}, {name} frente a LightGBM** — " + "; ".join(parts) + ".")
    lines += ["", "Ningún modelo se cambió después de ver estas cifras.", ""]
    for target, title in (("uncapped", "Tabla principal: RUL sin recortar"), ("cap125", "Tabla secundaria: RUL recortada a 125")):
        lines += [f"## {title}", "", "| Subconjunto | Motores | Modelo | RMSE | MAE | Sesgo | PHM08 suma | Peor aviso tardío | CV RMSE | CV MAE |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for subset, r in result["subsets"].items():
            for m, stats in r["targets"][target]["metrics"].items():
                cv = frozen["cv"].get(m, {}).get(subset, {})
                vals = [es(stats[k], 2) for k in PROTOCOL["metrics"]]
                vals += [es(cv[k], 2) if k in cv else "—" for k in ("rmse", "mae")]
                lines.append(f"| {subset} | {r['n_units']} | {MODELS[m]} | " + " | ".join(vals) + " |")
        lines += ["", "Sesgo = predicción − respuesta. Peor aviso tardío = máximo error positivo (0 si ninguno).", "",
                  "| Subconjunto | Diferencia frente a LightGBM | Error | Media [IC95] |",
                  "|---|---|---|---|"]
        for subset, r in result["subsets"].items():
            for pair, losses in r["targets"][target]["differences"].items():
                for loss, d in losses.items():
                    label = "absoluto" if loss == "absolute" else "cuadrático"
                    comparison = MODELS[pair.removesuffix("-lgbm")] + " − LightGBM"
                    lines.append(f"| {subset} | {comparison} | {label} | {es(d['mean'], 2)} [{es(d['lo'], 2)}; {es(d['hi'], 2)}] |")
        lines += ["", "IC95 percentil: bootstrap emparejado por motor, 10.000 réplicas, semilla 42. "
                  "Negativo favorece al primer modelo. No recoge la variación de volver a entrenar ni corrige comparaciones múltiples.", ""]
    lines += ["## Riesgo a 30 ciclos", "", "Etiqueta: RUL sin recortar ≤ 30.", "",
              "| Subconjunto | Positivos | Modelo | Brier | Log-loss |", "|---|---|---|---|---|"]
    for s, r in result["subsets"].items():
        for m, d in r["risk"]["models"].items():
            name = "Red" if m == "risk_30" else "LightGBM"
            lines.append(f"| {s} | {r['risk']['n_positive']} | {name} | {es(d['brier'], 4)} | {es(d['log_loss'], 4)} |")
    lines += ["", "## Intervalos P10–P90", "", "Los intervalos están limitados a 125 ciclos. "
              "Se evalúan contra RUL recortada a 125; el techo puede aumentar la cobertura. "
              "No garantizan cobertura para cada motor ni para motores fuera de esta simulación.", "",
              "| Subconjunto | Modelo | Cobertura (%) | Ancho medio |", "|---|---|---|---|"]
    for s, r in result["subsets"].items():
        for m, d in r["intervals"].items():
            lines.append(f"| {s} | {MODELS[m]} | {es(100*d['coverage'], 2)} | {es(d['mean_width'], 2)} |")
    lines += ["", "## Congelación", "",
              f"Código de partida: commit `{frozen['commit']}`. El programa y las predicciones se "
              f"guardaron y publicaron juntos en el commit `{FROZEN_COMMIT}` antes de puntuar.",
              f"Fecha UTC: {frozen['completed_utc']}. SHA256:", ""]
    for f in frozen["files"].values():
        lines += [f"- `{f['csv']}`: `{f['sha256']}`", f"- `{f['test_file']}`: `{f['test_sha256']}`"]
    lines += ["", "Versiones: " + ", ".join(f"{k} {v}" for k, v in frozen["versions"].items()) + ".", ""]
    for incident in frozen.get("incidents", []):
        lines += ["Incidencia del procedimiento: " + incident, ""]
    return "\n".join(lines)


def puntuar(root=REPO_ROOT, solo_informe=False):
    directory = root / "reports" / "test"
    path = directory / "resultado.json"
    if solo_informe:
        result = json.loads(path.read_text(encoding="utf-8"))
    else:
        if path.exists():
            raise FileExistsError("Ya existe resultado.json: evaluación única")
        frozen = json.loads((directory / "congelado.json").read_text(encoding="utf-8"))
        if frozen["protocol"] != PROTOCOL or set(frozen["files"]) != set(SUBSETS):
            raise ValueError("El protocolo no coincide con la congelación")
        predictions = {}
        for s in SUBSETS:
            f = frozen["files"][s]
            csv = directory / f"predicciones_{s}.csv"
            if sha256_of(csv) != f["sha256"]:
                raise ValueError(f"SHA256 cambiado: {csv.name}")
            predictions[s] = pd.read_csv(csv)
        # Reserva exclusiva antes de abrir respuestas: también evita repetir tras un fallo.
        with (directory / "evaluacion_iniciada.json").open("x", encoding="utf-8") as lock:
            json.dump({"started_utc": utc()}, lock)
        from vigia.data.load import load_test_rul

        result = {"frozen": frozen, "evaluated_utc": utc(), "subsets": {
            s: evaluate(predictions[s], load_test_rul(s)) for s in SUBSETS}}
        with path.open("x", encoding="utf-8") as out:
            json.dump(result, out, ensure_ascii=False, indent=2, allow_nan=False)
    doc = root / "docs" / "examen.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(build_report(result), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="phase", required=True)
    commands.add_parser("predecir")
    score = commands.add_parser("puntuar")
    score.add_argument("--solo-informe", action="store_true")
    args = parser.parse_args()
    if args.phase == "predecir":
        predecir()
    else:
        puntuar(solo_informe=args.solo_informe)


if __name__ == "__main__":
    main()
