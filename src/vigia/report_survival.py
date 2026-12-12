"""Gráficas y documento de la red de supervivencia.

Lo llama ``vigia.run_survival``. Solo lee resultados ya guardados: no entrena.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # dibuja a archivo, sin abrir ventanas
import matplotlib.pyplot as plt
import pandas as pd

from vigia.data.load import REPO_ROOT
from vigia.data.profile import fmt_dec, fmt_int
from vigia.evaluation.metrics import summarize
from vigia.evaluation_compare import bootstrap_mean
from vigia.models.survival import CHANNELS_GRID, MAX_EPOCHS, SEEDS
from vigia.run_baselines import N_SPLITS, _pm
from vigia.run_lgbm import BINS, _ci, _join, _pct, _signed, _style, _verdict
from vigia.run_survival import HORIZON, JSON_PATH, LABELS, OOF_DIR

DOC_PATH = REPO_ROOT / "docs" / "supervivencia.md"
IMG_DIR = REPO_ROOT / "docs" / "img"

INK, MUTED = "#191919", "#666666"
NET, LGBM = "#7a3fc4", "#12805c"


def plot_risk(rows: pd.DataFrame, subset: str, path: Path) -> None:
    """Riesgo de fallo a 15, 30 y 50 ciclos a lo largo de la vida de un motor."""
    fig, ax = plt.subplots(figsize=(7.5, 4.6), dpi=150)
    last = rows["cycle"].max()
    start = rows.loc[rows["rul"] <= HORIZON, "cycle"].min()
    ax.axvspan(start, last, color="#eeeeee", lw=0, label=f"Le quedan {HORIZON} ciclos o menos")
    for h, color, width in ((50, "#cdb5ea", 1.4), (30, NET, 2.2), (15, "#3d1a6b", 1.4)):
        ax.plot(rows["cycle"], 100 * rows[f"risk_{h}"], color=color, lw=width,
                label=f"Red, fallo en {h} ciclos o menos")
    ax.plot(rows["cycle"], 100 * rows[f"lgbm_risk_{HORIZON}"], color=LGBM, lw=1.4, ls="--",
            label=f"LightGBM, fallo en {HORIZON} o menos")
    ax.set_title(f"{subset}, motor {rows['unit'].iloc[0]}: riesgo de fallo, ciclo a ciclo",
                 loc="left", color=INK, fontsize=12, pad=24)
    ax.text(0, 1.03, "Motor de error mediano. Los modelos no lo vieron al entrenar.",
            transform=ax.transAxes, color=MUTED, fontsize=9)
    ax.set_xlabel("Ciclo de uso", color=MUTED)
    ax.set_ylabel("Probabilidad de fallo (%)", color=MUTED)
    # Antes el riesgo es casi cero: se enseña el tramo final.
    ax.set_xlim(max(1, last - 130), last)
    ax.set_ylim(0, 103)
    ax.grid(axis="y", color="#dddddd", lw=0.8)
    _style(ax, MUTED)
    ax.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def plot_calibration(results: dict, path: Path) -> None:
    """Lo que dice cada modelo frente a lo que pasa."""
    fig, axes = plt.subplots(1, len(results), figsize=(9, 5), dpi=150, sharey=True)
    for ax, (subset, r) in zip(axes, results.items()):
        ax.plot([0, 100], [0, 100], color="#aaaaaa", lw=1, label="Calibración perfecta")
        for model, color, marker, label in (("lgbm", LGBM, "s", "LightGBM clasificador"),
                                            ("survival", NET, "o", "Red de supervivencia")):
            table = pd.DataFrame(r["risk"]["models"][model]["calibration"])
            ax.plot(100 * table["predicted"], 100 * table["observed"], color=color, lw=1.8,
                    marker=marker, ms=5, label=label)
        ax.set_title(subset, loc="left", color=INK, fontsize=11)
        ax.set_xlabel("El modelo dice (%)", color=MUTED)
        ax.set_xlim(0, 101)
        ax.set_ylim(0, 101)
        ax.set_aspect("equal")
        ax.grid(color="#e6e6e6", lw=0.8)
        _style(ax, MUTED)
    axes[0].set_ylabel("Fallan de verdad (%)", color=MUTED)
    axes[0].legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    fig.suptitle(f"Riesgo de fallo en {HORIZON} ciclos: lo que se dice y lo que pasa", x=0.01,
                 ha="left", color=INK, fontsize=12)
    fig.text(0.01, 0.905, "Motores no vistos al entrenar. Por debajo de la diagonal, el modelo "
             "exagera el riesgo; por encima, se queda corto.", color=MUTED, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    fig.savefig(path)
    plt.close(fig)


def _ci_nd(d: dict, nd: int) -> str:
    """Como ``_ci``, con más decimales para diferencias pequeñas."""
    return f"{_signed(d['mean'], nd)} [{_signed(d['lo'], nd)}; {_signed(d['hi'], nd)}]"


def _tie(d: dict) -> str:
    """Gana, pierde o no se puede decir, según el intervalo de la diferencia.

    Que el intervalo incluya el 0 no demuestra que sean iguales: solo que con
    estos motores no se distingue cuál es mejor.
    """
    if d["hi"] < 0:
        return "gana la red"
    return "gana LightGBM" if d["lo"] > 0 else "sin diferencia concluyente"


def build_report(results: dict) -> str:
    lines: list[str] = []
    w = lines.append

    w("# Red de supervivencia frente a LightGBM")
    w("")
    w("Documento generado por `python -m vigia.run_survival`. No editar a mano.")
    w("")
    w("> **Cifras de validación cruzada.** El test oficial se usó una sola vez, al final ([`examen.md`](examen.md)). Todos los números de aquí salen de validación cruzada "
      "con los motores de entrenamiento, con los mismos folds que "
      "[`lightgbm.md`](lightgbm.md). Los datos son simulaciones de la NASA (C-MAPSS).")
    w("")
    w("## En pocas palabras")
    w("")
    w("Los modelos anteriores responden con un número: «quedan 40 ciclos». Este responde con un "
      "riesgo: «hay un 70 % de probabilidad de que falle en los próximos 30 ciclos». Para "
      "decidir cuándo parar una máquina, esa segunda respuesta es más útil.")
    w("")
    w("Es una red neuronal pequeña que mira los últimos 30 ciclos de los sensores. Tres ideas "
      "para entenderla:")
    w("")
    w("- **Hazard (riesgo por tramo).** El futuro se divide en tramos de 5 ciclos. Para cada uno "
      "la red contesta: «si el motor llega vivo hasta aquí, ¿qué probabilidad hay de que falle "
      "en este tramo?». Ejemplo: con un 10 % en el primero y un 20 % en el segundo, la "
      "probabilidad de superar los dos es 0,9 x 0,8 = 72 %, y la de fallar en alguno, 28 %. "
      "Encadenando tramos sale el riesgo a cualquier plazo.")
    w("- **Censura.** A veces no se sabe cuándo falla algo, solo que en cierto momento seguía "
      "vivo. Aquí se aplica a los motores a los que les quedan 125 ciclos o más: a la red se le "
      "dice «aguanta al menos 125», no «le quedan 125». Es una decisión de diseño: el dataset sí "
      "contiene el dato exacto, pero un motor sano no da pistas para distinguir 130 de 250.")
    w("- **Calibración.** Un riesgo solo sirve si significa lo que dice. De todas las veces que "
      "el modelo dice «70 %», debería fallar el 70 %. Se comprueba contando.")
    w("")
    w("**¿Mejora a LightGBM?**")
    w("")
    w("Se parecen mucho. Ni gana en todo ni se puede decir que sea un modelo más preciso:")
    w("")
    w("| Subconjunto | Pregunta | Diferencia por motor, red menos LightGBM [IC95] | |")
    w("|---|---|---|---|")
    for subset, r in results.items():
        risk = r["risk"]["diff"]
        for label, d, nd in (
            ("Vida restante, error medio (MAE, ciclos)", r["vs_lgbm"]["mae"]["global"]["diff"], 2),
            ("Vida restante, errores grandes (RMSE, ciclos)", r["rmse_diff"], 2),
            (f"Riesgo a {HORIZON} ciclos (Brier)", risk["brier"], 4),
            (f"Riesgo a {HORIZON} ciclos (log-loss)", risk["log_loss"], 4),
        ):
            w(f"| {subset} | {label} | {_ci_nd(d, nd)} | {_tie(d)} |")
    w("")
    w("- **Vida restante: falla algo menos de media, pero sus errores grandes son peores.** La "
      "ventaja en MAE es de medio ciclo, y en FD001 el intervalo casi toca el 0. En los dos "
      "subconjuntos es peor que LightGBM con 60-89 ciclos reales por delante, justo cuando el "
      "desgaste empieza a notarse.")
    ties = [f"{n} de {len(SEEDS)} en {s}" for s, r in results.items()
            for n in [sum(x["vs_lgbm"]["hi"] >= 0 for x in r["seeds"])]]
    w("- **Parte de esa ventaja puede venir de promediar tres redes.** Por separado, las redes "
      f"que no mejoran con claridad a LightGBM son {_join(ties)}.")
    w(f"- **Riesgo a {HORIZON} ciclos: sin diferencia concluyente** con un LightGBM entrenado solo "
      "para esa pregunta. Los datos no permiten decir que la red acierte más, ni tampoco que "
      "sean equivalentes.")
    cover = {m: _join(f"{_pct(r['models'][m]['coverage'][-1]['coverage'])} en {s}"
                      for s, r in results.items()) for m in LABELS}
    w("- **Lo que sí aporta** es tener todo en un solo modelo coherente: riesgo a cualquier plazo, "
      "mediana e intervalo salen de la misma curva y no se contradicen, sin la corrección aparte "
      f"que necesita LightGBM. Sin contar los motores en el techo, el intervalo cubre el "
      f"{cover['survival']} (LightGBM corregido: {cover['lgbm']}). Además, cabe en un archivo "
      "pequeño, pensado para ejecutarse en un navegador.")
    w("")
    w("## Vida restante: la mediana frente a LightGBM")
    w("")
    w(f"Media ± desviación típica entre {N_SPLITS} folds. Cuanto más cerca de 0, mejor.")
    w("")
    w("| Subconjunto | Modelo | MAE | RMSE | NASA (media por fila) | Sesgo | MAE medio por motor |")
    w("|---|---|---|---|---|---|---|")
    for subset, r in results.items():
        for name, stats in r["models"].items():
            w(f"| {subset} | {LABELS[name]} | " + " | ".join(
                _pm(stats, m) for m in ("mae", "rmse", "nasa_mean", "bias", "mae_unit_mean"))
              + " |")
    w("")
    w("Motor a motor, por tramos de RUL real. Diferencia = red menos LightGBM; negativo = la red "
      "falla menos. El IC95 sale de sortear motores con repetición 10.000 veces.")
    w("")
    w("| Subconjunto | RUL real | LightGBM | Red | Diferencia [IC95] | Motores en que mejora | |")
    w("|---|---|---|---|---|---|---|")
    for subset, r in results.items():
        for name, c in r["vs_lgbm"]["mae"].items():
            w(f"| {subset} | {'Global' if name == 'global' else name} | {fmt_dec(c['ref'])} | "
              f"{fmt_dec(c['new'])} | {_ci(c['diff'])} | {_pct(c['units_better'])} | "
              f"{_verdict(c['diff'])} |")
    w("")
    w("En RMSE, calculado en cada motor, la red sale peor: " + _join(
        f"{_ci_nd(r['rmse_diff'], 2)} ciclos en {s}" for s, r in results.items())
      + ". Esta comparación se añadió después de ver que el RMSE y la puntuación NASA medios no "
        "mejoraban con el MAE; no estaba prevista de antemano y no ha cambiado el modelo.")
    w("")
    w("El intervalo no recoge la variación de volver a entrenar con otros motores, ni corrige por "
      "mirar varios tramos a la vez.")
    w("")
    w("### ¿Avisa tarde?")
    w("")
    w("Sesgo = predicha menos real. Positivo = el modelo cree que queda más de lo que queda.")
    w("")
    w("| Subconjunto | RUL real | LightGBM | Red | Cambio por motor [IC95] |")
    w("|---|---|---|---|---|")
    for subset, r in results.items():
        for i, name in enumerate(BINS):
            bias = [r["models"][m]["by_rul_bin"][i]["bias"] for m in LABELS]
            w(f"| {subset} | {name} | {_signed(bias[0])} | {_signed(bias[1])} | "
              f"{_ci(r['vs_lgbm']['bias'][name]['diff'])} |")
    w("")
    w("Con menos de 60 ciclos reales, los avisos más de 30 ciclos tarde son " + _join(
        f"el {fmt_dec(100 * r['models']['survival']['late30_near'])} % de las filas en {s} "
        f"(LightGBM, {fmt_dec(100 * r['models']['lgbm']['late30_near'])} %)"
        for s, r in results.items()) + ". El peor aviso tardío de la red es de " + _join(
        f"{fmt_dec(r['models']['survival']['worst_late'], 0)} ciclos en {s} (LightGBM, "
        f"{fmt_dec(r['models']['lgbm']['worst_late'], 0)})" for s, r in results.items()) + ".")
    w("")
    w("## Intervalo P10-P90")
    w("")
    w("Cobertura = porcentaje de filas en que la RUL real cae dentro; lo ideal es en torno al "
      "80 %. «Por debajo» es el fallo peligroso: quedaba menos vida que el P10. El intervalo de "
      "LightGBM lleva una corrección aparte (conformal, calculada con motores internos); el de la "
      "red sale tal cual de su curva de riesgo.")
    w("")
    w("| Subconjunto | RUL real | Cobertura LightGBM | Cobertura red | Por debajo de P10 "
      "(LightGBM / red) | Por encima de P90 (LightGBM / red) | Ancho en ciclos (LightGBM / red) |")
    w("|---|---|---|---|---|---|---|")
    for subset, r in results.items():
        for a, b in zip(r["models"]["lgbm"]["coverage"], r["models"]["survival"]["coverage"]):
            w(f"| {subset} | {'Global' if a['bin'] == 'global' else a['bin']} | "
              f"{_pct(a['coverage'])} | {_pct(b['coverage'])} | "
              f"{_pct(a['below_p10'])} / {_pct(b['below_p10'])} | "
              f"{_pct(a['above_p90'])} / {_pct(b['above_p90'])} | "
              f"{fmt_dec(a['width'], 0)} / {fmt_dec(b['width'], 0)} |")
    w("")
    w("La fila más fiable es «RUL<125». En la global cuentan también los motores sanos ("
      + _join(f"{_pct(r['share_censored'])} de las filas en {s}" for s, r in results.items())
      + "), en los que basta con que el P90 llegue al techo. Ahí la red se pasa del 80 %: su intervalo "
      "es algo más ancho de lo necesario. Entre 60 y 89 ciclos se queda algo corto y el fallo "
      "peligroso supera el 10 %, aunque menos que con LightGBM.")
    w("")
    w(f"## Riesgo de fallo en {HORIZON} ciclos")
    w("")
    w("El rival es un LightGBM clasificador entrenado **solo** para esta pregunta, con las mismas "
      "variables que el LightGBM de RUL, los mismos folds, hiperparámetros elegidos con motores "
      "internos y también tres semillas promediadas. Ninguno de los dos se recalibra después.")
    w("")
    w("- **Brier**: media de (probabilidad - lo que pasó)². **Log-loss**: parecida, pero castiga "
      "mucho más estar muy seguro y equivocarse. En las dos, menos es mejor.")
    w("- **Frecuencia media**: decir siempre el porcentaje global de filas que fallan en el plazo, "
      "sin mirar sensores. Es el suelo.")
    w("")
    w("| Subconjunto | Modelo | Brier | Log-loss |")
    w("|---|---|---|---|")
    for subset, r in results.items():
        risk = r["risk"]
        w(f"| {subset} | Frecuencia media ({_pct(risk['share_positive'])}) | "
          f"{fmt_dec(risk['base_brier'], 4)} | {fmt_dec(risk['base_log_loss'], 4)} |")
        for m, label in (("lgbm", "LightGBM clasificador"), ("survival", LABELS["survival"])):
            w(f"| {subset} | {label} | {fmt_dec(risk['models'][m]['brier'], 4)} | "
              f"{fmt_dec(risk['models'][m]['log_loss'], 4)} |")
    w("")
    w("Diferencia por motor, red menos clasificador (negativo = la red es mejor):")
    w("")
    w("| Subconjunto | Brier [IC95] | Log-loss [IC95] |")
    w("|---|---|---|")
    for subset, r in results.items():
        d = r["risk"]["diff"]
        w(f"| {subset} | {_ci_nd(d['brier'], 4)}: {_tie(d['brier'])} | "
          f"{_ci_nd(d['log_loss'], 4)}: {_tie(d['log_loss'])} |")
    w("")
    w("### Curva de calibración")
    w("")
    w("![Riesgo dicho frente a fallos observados](img/survival_calibracion.png)")
    w("")
    w("Los datos de la gráfica, con el número de filas de cada tramo:")
    w("")
    w("| Dice | " + " | ".join(f"{s}: LightGBM | {s}: red" for s in results) + " |")
    w("|---|" + "---|" * (2 * len(results)))
    tables = [{round(row["lo"], 1): row for row in r["risk"]["models"][m]["calibration"]}
              for r in results.values() for m in ("lgbm", "survival")]
    for g in range(10):
        cells = [f"{_pct(t[g / 10]['observed'])} ({fmt_int(t[g / 10]['n'])})"
                 if g / 10 in t else "sin filas" for t in tables]
        w(f"| {10 * g}-{10 * g + 10} % | " + " | ".join(cells) + " |")
    w("")
    w("Cada celda es el porcentaje que falla de verdad en el plazo. Las filas de un mismo motor se "
      "parecen mucho, así que los tramos centrales, con pocas filas, bailan bastante.")
    w("")
    w("## ¿Cuánto depende de la semilla?")
    w("")
    w("Una red arranca con pesos al azar y dos entrenamientos no acaban igual. El modelo publicado "
      f"promedia {len(SEEDS)} redes. Esto es lo que da cada una por separado (la configuración, "
      "elegida antes, es la misma):")
    w("")
    w("| Subconjunto | Red | MAE | RMSE | Brier | MAE frente a LightGBM [IC95] |")
    w("|---|---|---|---|---|---|")
    for subset, r in results.items():
        for s in r["seeds"]:
            w(f"| {subset} | Semilla {s['seed']} | {fmt_dec(s['mae'], 2)} | {fmt_dec(s['rmse'], 2)} "
              f"| {fmt_dec(s['brier'], 4)} | {_ci(s['vs_lgbm'])} |")
        pooled = r["pooled"]
        w(f"| {subset} | **Promedio de las {len(SEEDS)}** | {fmt_dec(pooled['mae'], 2)} | "
          f"{fmt_dec(pooled['rmse'], 2)} | {fmt_dec(r['risk']['models']['survival']['brier'], 4)} | "
          f"{_ci(r['vs_lgbm']['mae']['global']['diff'])} |")
    w("")
    w("Aquí el MAE y el RMSE se calculan con todas las filas juntas; arriba son la media de los "
      "folds. El LightGBM de RUL es un solo modelo, no un promedio: parte de la diferencia frente "
      "a él puede venir de promediar redes.")
    w("")
    w("## Un motor de ejemplo")
    w("")
    w("Se elige por regla: el motor de MAE mediano con la red.")
    for subset, r in results.items():
        u = r["representative_unit"]
        w("")
        w(f"![Riesgo de fallo del motor {u['unit']} de {subset}](img/survival_riesgo_{subset}.png)")
        w("")
        w(f"{subset}, motor {u['unit']}: {u['life_cycles']} ciclos de vida. MAE de "
          f"{fmt_dec(u['mae']['survival'])} con la red y {fmt_dec(u['mae']['lgbm'])} con LightGBM.")
    w("")
    w("## Cómo está hecho")
    w("")
    w("- **Entrada**: los últimos 30 ciclos de cada sensor, normalizados por régimen con los "
      "motores de entrenamiento. Al inicio de la vida se rellena por la izquierda y una máscara "
      "dice qué ciclos son relleno. La red no recibe la edad del motor, aunque en los primeros 30 "
      "ciclos la máscara la deja ver.")
    n = results["FD004"]["onnx"]
    w("- **Red**: convolucional temporal (TCN), cuatro capas causales con saltos de 1, 2, 4 y 8 "
      f"ciclos. {' o '.join(str(c) for c in CHANNELS_GRID)} canales; como mucho unos 54.000 "
      f"parámetros por red (el modelo final de FD004 tiene {fmt_int(n['n_parameters_per_net'])}).")
    w("- **Salida**: el hazard de 25 tramos (0-5, 6-10, ..., 121-124 ciclos). La pérdida es la "
      "verosimilitud de supervivencia discreta: cuánta probabilidad daba la red a lo que ocurrió. "
      "Mediana, P10, P90 y riesgos salen de la misma curva, así que no se cruzan. Más allá de 124 "
      "ciclos el modelo no dice nada.")
    chosen = {s: sorted((f["params"]["channels"], f["params"]["epochs"]) for f in r["folds"])
              for s, r in results.items()}
    w("- **Qué se elige y cómo**: solo el número de canales y el de épocas (parada temprana), con "
      "4 grupos internos de motores dentro de cada fold. Canales/épocas elegidos: " + "; ".join(
          f"en {s}, " + ", ".join(f"{c}/{e}" for c, e in ps) for s, ps in chosen.items())
      + ". El resto se fijó de antemano. Antes de evaluar solo se "
      "miraron las pérdidas internas del primer fold de cada subconjunto, para medir tiempos y comprobar que "
      f"{MAX_EPOCHS} épocas bastaban. **Tras ver la validación externa no se ha cambiado nada del modelo.**")
    w("- **Sin fugas**: hay tests que alteran los motores de validación, o el futuro de un motor, y "
      "comprueban que nada cambia.")
    w("")
    w("## Modelo para el navegador (ONNX)")
    w("")
    w("Entrenado con todos los motores de entrenamiento de cada subconjunto, con el mismo "
      "procedimiento. Incluye las tres redes y su promedio. El JSON que lo acompaña dice cómo "
      "normalizar los sensores.")
    w("")
    assert all(r["onnx"]["max_abs_diff_probability"] < 1e-5 for r in results.values())
    w("| Modelo | Tamaño | Configuración | Filas comprobadas | Diferencia máxima con PyTorch |")
    w("|---|---|---|---|---|")
    for r in results.values():
        o = r["onnx"]
        w(f"| [`{o['file']}`](../reports/models/{o['file']}) | {fmt_dec(o['size_kb'], 0)} KB | "
          f"{o['params']['channels']} canales, {o['params']['epochs']} épocas | "
          f"{fmt_int(o['rows_checked'])} | Menos de 0,00001 en "
          f"probabilidad; {fmt_dec(o['max_abs_diff_median'], 4)} ciclos en la mediana |")
    w("")
    w("Estos modelos **han visto todos los motores de train**: enseñarlos sobre esos motores daría "
      "una imagen demasiado buena. Para mostrar resultados hay que usar las predicciones "
      "*out-of-fold* (`data/interim/oof_survival_*.parquet`).")
    w("")
    w("## Limitaciones")
    w("")
    w("- El riesgo se refiere a motores como los de la simulación, que siempre acaban fallando. En "
      "una planta la mayoría de los equipos se para antes de la avería y habría que recalibrar.")
    w("- El fallo de un motor concreto no se puede comprobar como probabilidad: la calibración se "
      "cumple, si se cumple, en el conjunto.")
    w("- Las filas de un motor no son independientes: cuando el modelo se equivoca con uno, suele "
      "hacerlo durante muchos ciclos seguidos.")
    w("- Estos números no son comparables con los de los artículos, que suelen evaluar el último "
      "ciclo de cada motor del test oficial.")
    w("- C-MAPSS es una simulación. Nada de esto garantiza el mismo error en motores reales.")
    w("")
    return "\n".join(lines)


def write_report() -> None:
    results = json.loads(JSON_PATH.read_text(encoding="utf-8"))["subsets"]
    for subset, r in results.items():
        oof = pd.read_parquet(OOF_DIR / f"oof_survival_{subset}.parquet")
        # Se unen por motor y ciclo, no por posición: si un archivo cambiara de
        # orden, restar fila a fila compararía motores distintos sin avisar.
        keys = ["unit", "cycle", "rul", "fold"]
        lgbm = pd.read_parquet(OOF_DIR / f"oof_{subset}.parquet")[[*keys, "lgbm"]]
        both = oof.merge(lgbm, on=keys, validate="one_to_one")
        if not len(both) == len(oof) == len(lgbm):
            raise ValueError(f"Las predicciones de {subset} no casan: repite run_lgbm y run_survival.")
        rmse = [(((both[model] - both["rul"]) ** 2).groupby(both["unit"]).mean()) ** 0.5
                for model in ("survival", "lgbm")]
        r["rmse_diff"] = bootstrap_mean(rmse[0] - rmse[1])
        r["pooled"] = summarize(oof["rul"], oof["survival"])
        unit = r["representative_unit"]["unit"]
        plot_risk(oof[oof["unit"] == unit], subset, IMG_DIR / f"survival_riesgo_{subset}.png")
    plot_calibration(results, IMG_DIR / "survival_calibracion.png")
    DOC_PATH.write_text(build_report(results), encoding="utf-8")
    print(f"Escrito {DOC_PATH}\nEscrito {JSON_PATH}")
