"""Evalúa los modelos de referencia con validación cruzada por motor.

Uso (desde la raíz del repo, con el entorno activado):

    python -m vigia.run_baselines

Escribe ``docs/baselines.md``, ``reports/baselines.json`` y una gráfica por
subconjunto en ``docs/img/``. Es reproducible: misma semilla, mismo resultado.

El test oficial no se usa aquí: solo se lee ``load_train``.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # dibuja a archivo, sin abrir ventanas
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vigia.data.fault_modes import SUSPECT_SENSORS, end_of_life_shift, summarize_shift
from vigia.data.load import REPO_ROOT, load_train
from vigia.data.profile import fmt_dec, fmt_int
from vigia.evaluation.metrics import error_by_rul_bin, summarize
from vigia.evaluation.splits import RUL_CAP, assert_no_unit_overlap, cap_rul, unit_kfold
from vigia.features import FeatureBuilder
from vigia.models.baselines import BASELINES

SUBSETS = ("FD001", "FD004")
N_SPLITS = 5
SEED = 42

DOC_PATH = REPO_ROOT / "docs" / "baselines.md"
IMG_DIR = REPO_ROOT / "docs" / "img"
JSON_PATH = REPO_ROOT / "reports" / "baselines.json"

METRICS = ("mae", "rmse", "nasa_mean", "bias", "mae_unit_mean")
LABELS = {"constante": "Constante", "edad": "Edad (calendario)", "ridge": "Ridge (sensores)"}


def cross_validate(
    train: pd.DataFrame,
    models: Mapping[str, Callable] = BASELINES,
    n_splits: int = N_SPLITS,
    seed: int = SEED,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validación cruzada por motor.

    En cada fold se crea cada modelo desde cero y se ajusta solo con los
    motores de entrenamiento de ese fold. Devuelve:

    - una fila por fold y modelo con sus métricas;
    - las predicciones *out-of-fold*: cada fila la predice el modelo que NO
      vio ese motor.
    """
    X = train.drop(columns="rul").reset_index(drop=True)
    y = cap_rul(train["rul"])
    units = X["unit"].to_numpy()
    oof = X[["unit", "cycle"]].assign(rul=y, fold=-1, **{name: np.nan for name in models})

    rows = []
    for fold, (tr, va) in enumerate(unit_kfold(units, n_splits=n_splits, seed=seed)):
        assert_no_unit_overlap(units[tr], units[va])
        oof.loc[va, "fold"] = fold
        for name, make_model in models.items():
            model = make_model().fit(X.iloc[tr], y[tr])
            pred = model.predict(X.iloc[va])
            oof.loc[va, name] = pred
            rows.append({"fold": fold, "model": name, **summarize(y[va], pred, units[va])})
    return pd.DataFrame(rows), oof


def representative_unit(oof: pd.DataFrame, model: str = "ridge") -> int:
    """Motor "del montón": el que queda en medio al ordenar por MAE.

    Así la gráfica no enseña ni el mejor caso ni el peor, y no se elige a
    mano. Con un número par de motores se toma el central de menor error.
    """
    errors = (oof[model] - oof["rul"]).abs().groupby(oof["unit"]).mean()
    ranked = errors.sort_values(kind="stable")
    return int(ranked.index[(len(ranked) - 1) // 2])


def evaluate_subset(subset: str) -> dict:
    """Todo lo que se publica de un subconjunto, en un diccionario."""
    train = load_train(subset)
    folds, oof = cross_validate(train)
    by_model = folds.groupby("model")
    unit = representative_unit(oof)
    unit_rows = oof[oof["unit"] == unit]
    return {
        "n_units": int(train["unit"].nunique()),
        "n_rows": len(train),
        "share_rul_at_cap": float((train["rul"] >= RUL_CAP).mean()),
        "models": {
            name: {
                "mean": by_model.get_group(name)[list(METRICS)].mean().to_dict(),
                "std": by_model.get_group(name)[list(METRICS)].std().to_dict(),
                "folds": by_model.get_group(name).drop(columns="model").to_dict("records"),
                "by_rul_bin": error_by_rul_bin(oof["rul"], oof[name]).to_dict("records"),
            }
            for name in BASELINES
        },
        "representative_unit": {
            "unit": unit,
            "life_cycles": len(unit_rows),
            "mae_ridge": float((unit_rows["ridge"] - unit_rows["rul"]).abs().mean()),
        },
        "fault_modes": summarize_shift(end_of_life_shift(train)),
        "_plot": unit_rows,
    }


def plot_unit(rows: pd.DataFrame, subset: str, path: Path) -> None:
    """RUL real frente a predicha, ciclo a ciclo, de un motor."""
    ink, muted = "#191919", "#666666"
    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=150)
    ax.plot(rows["cycle"], rows["edad"], color="#f47230", lw=2, ls="--",
            label="Predicción por edad (calendario)")
    ax.plot(rows["cycle"], rows["ridge"], color="#257de0", lw=1.6,
            label="Predicción Ridge (sensores)")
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
    ax.tick_params(colors=muted, length=0)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc")
    ax.legend(loc="lower left", frameon=False, fontsize=9, labelcolor=ink)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def _pm(stats: dict, metric: str, nd: int = 1) -> str:
    # "+ 0.0" evita que un -0.04 redondeado salga como "-0,0".
    return f"{fmt_dec(round(stats['mean'][metric], nd) + 0.0, nd)} ± {fmt_dec(stats['std'][metric], nd)}"


def build_report(results: dict) -> str:
    defaults = FeatureBuilder()
    lines: list[str] = []
    w = lines.append

    w("# Modelos de referencia (baselines)")
    w("")
    w("Documento generado por `python -m vigia.run_baselines`. No editar a mano.")
    w("")
    w("> **Ningún modelo ha visto el test oficial.** Todos los números salen de validación "
      "cruzada con los motores de entrenamiento. Del test solo se ha descrito su contenido "
      "en [`datos.md`](datos.md) (motores, ciclos y reparto de la RUL); no se ha usado para "
      "entrenar, elegir ni evaluar nada. Se reserva para una única evaluación final.")
    w("")
    w("## Para qué sirve esta fase")
    w("")
    w("Antes de usar un modelo complejo hay que saber qué nota sacan los sencillos. Si un "
      "modelo posterior no los mejora con claridad, no merece la pena.")
    w("")
    w("- **Constante**: responde siempre la mediana de entrenamiento. Es el suelo.")
    w("- **Edad (calendario)**: vida típica (mediana) menos ciclos de uso, con mínimo 0. Es "
      "la lógica del mantenimiento preventivo por calendario: no mira sensores.")
    w("- **Ridge (sensores)**: regresión lineal regularizada sobre las variables de los "
      "sensores. No recibe la edad del motor.")
    w("")
    w("## Resultados")
    w("")
    w(f"Media ± desviación típica entre {N_SPLITS} folds. En todas las columnas, cuanto más "
      "cerca de 0, mejor.")
    w("")
    w("| Subconjunto | Modelo | MAE | RMSE | NASA (media por fila) | Sesgo | MAE medio por motor |")
    w("|---|---|---|---|---|---|---|")
    for subset, r in results.items():
        for name, stats in r["models"].items():
            w(f"| {subset} | {LABELS[name]} | {_pm(stats, 'mae')} | {_pm(stats, 'rmse')} | "
              f"{_pm(stats, 'nasa_mean')} | {_pm(stats, 'bias')} | "
              f"{_pm(stats, 'mae_unit_mean')} |")
    w("")
    w("- **MAE**: error medio en ciclos. **RMSE**: parecido, pero castiga más los fallos "
      "grandes.")
    w("- **NASA**: penalización que crece de forma exponencial y más deprisa si se avisa "
      "tarde. Unos pocos errores enormes disparan la media, así que sirve para ordenar "
      "modelos, no para leerla como ciclos.")
    w("- **Sesgo**: predicha menos real. Positivo = avisa tarde (peligroso); negativo = "
      "avisa pronto.")
    w("- **MAE medio por motor**: cada motor cuenta igual, viva mucho o poco.")
    w("")
    w("## Error según lo cerca que está el fallo")
    w("")
    w("Es la tabla más importante: en una planta lo que cuenta es acertar cuando queda poco. "
      "Cada celda es MAE (sesgo), en ciclos, juntando las predicciones de todos los folds.")
    for subset, r in results.items():
        w("")
        w(f"**{subset}**")
        w("")
        w("| RUL real | Filas | " + " | ".join(LABELS[m] for m in r["models"]) + " |")
        w("|---|---|" + "---|" * len(r["models"]))
        for i, row in enumerate(r["models"]["ridge"]["by_rul_bin"]):
            cells = []
            for stats in r["models"].values():
                b = stats["by_rul_bin"][i]
                cells.append(f"{fmt_dec(b['mae'])} ({'+' if b['bias'] > 0 else ''}"
                             f"{fmt_dec(b['bias'])})")
            w(f"| {row['bin']} | {fmt_int(row['n'])} | " + " | ".join(cells) + " |")
    w("")
    w("## Qué se puede concluir")
    w("")
    for subset, r in results.items():
        edad, ridge = (r["models"][m]["mean"]["mae"] for m in ("edad", "ridge"))
        near = r["models"]["ridge"]["by_rul_bin"][0]
        near_age = r["models"]["edad"]["by_rul_bin"][0]
        w(f"- **{subset}**: Ridge deja el MAE en {fmt_dec(ridge)} ciclos frente a "
          f"{fmt_dec(edad)} del calendario ({fmt_dec(100 * (1 - ridge / edad), 0)} % menos). "
          f"Cuando quedan menos de 30 ciclos, {fmt_dec(near['mae'])} frente a "
          f"{fmt_dec(near_age['mae'])}.")
    w("- Los sensores aportan información que la edad sola no da, incluso con un modelo "
      "lineal.")
    late = " y ".join(
        f"{fmt_dec(r['models']['ridge']['by_rul_bin'][1]['bias'], 0)} ciclos de más en {s}"
        for s, r in results.items())
    w(f"- **Ridge avisa tarde cuando el fallo se acerca.** Su sesgo global es casi 0, pero "
      f"engaña: se queda corto con los motores sanos y se pasa con los gastados. Con 30-59 "
      f"ciclos reales por delante predice de media {late}. Para decidir cuándo parar un "
      "motor, ese es el error peligroso, y es lo primero que debe mejorar el siguiente modelo.")
    w("- En FD004, con el motor sano (90-125), la constante gana a Ridge, porque su mediana "
      f"es justo {RUL_CAP}. No es mérito: falla por completo cuando el motor se gasta.")
    w("")
    w("### Cautelas")
    w("")
    caps = " y ".join(f"{fmt_dec(100 * r['share_rul_at_cap'], 0)} % en {s}"
                      for s, r in results.items())
    w(f"- La RUL está **recortada a {RUL_CAP}** también al evaluar. Muchas filas valen "
      f"exactamente {RUL_CAP} ({caps}), lo que abarata el error global: por eso hay que "
      "mirar los tramos. Cuando el motor está sano, el modelo solo dice «queda mucho».")
    w("- Estos números **no son comparables con los de los artículos**, que suelen evaluar "
      "solo el último ciclo de cada motor del test oficial.")
    w(f"- La desviación entre {N_SPLITS} folds da una idea de la variación, no es un "
      "intervalo de confianza: los folds comparten motores de entrenamiento.")
    w("- C-MAPSS es una simulación. Nada de esto garantiza el mismo error en motores reales.")
    w("")
    w("## Un motor de ejemplo")
    w("")
    w("Se elige por regla, no a mano: se ordenan los motores por el MAE de Ridge y se toma el "
      "del medio. Las predicciones son *out-of-fold*: las hace el modelo que no vio ese motor.")
    for subset, r in results.items():
        u = r["representative_unit"]
        w("")
        w(f"![RUL real y predicha del motor {u['unit']} de {subset}]"
          f"(img/baselines_{subset}.png)")
        w("")
        w(f"{subset}, motor {u['unit']}: {u['life_cycles']} ciclos de vida, MAE de Ridge "
          f"{fmt_dec(u['mae_ridge'])}.")
    w("")
    w("## Cómo se evita la fuga de datos")
    w("")
    w("Una fuga es que el modelo use, sin querer, información que no tendría en la realidad.")
    w("")
    w("1. **Se reparte por motores, no por filas.** Un motor está entero en entrenamiento o "
      "entero en validación.")
    w("2. **Todo se ajusta dentro de cada fold**, solo con sus motores de entrenamiento: "
      "medias y desviaciones por régimen, sensores descartados, vida típica y pesos.")
    w("3. **Las variables solo miran hacia atrás.** En el ciclo t se usan ciclos <= t.")
    w("4. Hay tests que lo comprueban: cambian el futuro de un motor, o los motores de "
      "validación, y exigen que no cambie nada de lo que no debe cambiar.")
    w("")
    w("## Variables de los sensores")
    w("")
    w("- **Régimen**: se redondean `op1`-`op3` (ver [`datos.md`](datos.md)) y cada sensor se "
      "normaliza con la media y la desviación de su régimen.")
    w("- **Sensores descartados**: los que son constantes dentro de todos los regímenes. Los "
      "«casi constantes» de `datos.md` se conservan, porque alguno sí se mueve con el "
      "desgaste (s16 en FD004, correlación -0,34).")
    w(f"- **Por cada sensor**: valor actual, media y pendiente de los últimos "
      f"{defaults.window} ciclos.")
    w(f"- **Inicio de vida**: la media usa los ciclos que haya; la pendiente vale 0 hasta "
      f"tener {defaults.min_slope_cycles}. No se descarta ninguna fila.")
    w(f"- La ventana ({defaults.window}) y el `alpha` de Ridge (1) se fijaron de antemano, sin "
      "buscar los que dan mejor nota.")
    w("")
    w("## ¿Dos modos de fallo en FD004?")
    w("")
    w("En `datos.md` quedó una duda: en FD004, s15, s20 y s21 no se correlacionan con la RUL y "
      "s7 y s12 cambian de signo. Para cada motor de entrenamiento se mide cuánto se mueve "
      "cada sensor entre sus primeros 30 ciclos y sus últimos 20 (en desviaciones típicas) y "
      "se separan los motores según si s15 sube o baja.")
    w("")
    w("| Subconjunto | Grupo | Motores | " + " | ".join(SUSPECT_SENSORS) + " |")
    w("|---|---|---|" + "---|" * len(SUSPECT_SENSORS))
    for subset, r in results.items():
        for way in ("sube", "baja"):
            means = r["fault_modes"][f"media_si_s15_{way}"]
            if means:
                w(f"| {subset} | s15 {way} | {r['fault_modes'][f'n_s15_{way}']} | "
                  + " | ".join(fmt_dec(means[s]) for s in SUSPECT_SENSORS) + " |")
    w("")
    w("**Los datos apoyan la hipótesis.** En FD001 (un modo de fallo) todos los motores se "
      "mueven en el mismo sentido. En FD004 hay dos grupos opuestos y ningún motor a medio "
      f"camino (el que menos, mueve s15 {fmt_dec(results['FD004']['fault_modes']['min_abs_s15'])} "
      "desviaciones). Al mezclarlos, las correlaciones se cancelan: esos sensores sí informan "
      "y no hay que descartarlos. El dataset no dice qué modo tiene cada motor, así que no se "
      "puede verificar cuál es el compresor y cuál el ventilador.")
    w("")
    w("Consecuencia: Ridge da un único peso a cada variable y no puede tratar los dos grupos "
      "de forma distinta. Un modelo no lineal (árboles) sí podría; se comprobará en la "
      "siguiente fase.")
    w("")
    return "\n".join(lines)


def _rounded(obj, nd: int = 4):
    """Redondea los decimales para que el JSON sea legible y estable."""
    if isinstance(obj, dict):
        return {k: _rounded(v, nd) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_rounded(v, nd) for v in obj]
    return round(obj, nd) if isinstance(obj, float) else obj


def main() -> None:
    results = {}
    for subset in SUBSETS:
        r = evaluate_subset(subset)
        plot_unit(r.pop("_plot"), subset, IMG_DIR / f"baselines_{subset}.png")
        results[subset] = r
        for name, stats in r["models"].items():
            print(f"{subset} {name:10s} MAE {stats['mean']['mae']:6.2f}  "
                  f"RMSE {stats['mean']['rmse']:6.2f}  NASA {stats['mean']['nasa_mean']:9.2f}")

    config = {"n_splits": N_SPLITS, "seed": SEED, "rul_cap": RUL_CAP,
              "evaluated_on": "validación cruzada por motor sobre train (test oficial sin usar)"}
    JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    JSON_PATH.write_text(
        json.dumps(_rounded({"config": config, "subsets": results}), ensure_ascii=False,
                   indent=2) + "\n", encoding="utf-8")
    DOC_PATH.write_text(build_report(results), encoding="utf-8")
    print(f"Escrito {DOC_PATH}\nEscrito {JSON_PATH}")


if __name__ == "__main__":
    main()
