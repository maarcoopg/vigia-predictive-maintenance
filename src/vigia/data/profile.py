"""Perfilado del dataset C-MAPSS: genera ``docs/datos.md``.

Uso (desde la raíz del repo, con el entorno activado):

    python -m vigia.data.profile

Es reproducible: mismas entradas -> mismo documento. No hay azar.

Qué mira, en sencillo:
1. Cuántos motores hay en train y test de cada subconjunto.
2. Cuántos ciclos vive cada motor (mínimo, mediana, máximo).
3. Condiciones de operación: los 3 ajustes op1-op3 (altitud, Mach, empuje)
   toman unos pocos valores fijos. Cada combinación es un "régimen".
4. Sensores que no cambian (o casi): no aportan información y se pueden quitar.
   Ojo: hay que mirarlo DENTRO de cada régimen, porque en FD002/FD004 el cambio
   de régimen mueve los sensores aunque el motor no se desgaste.
5. Cómo se reparte la RUL verdadera del test.
6. Qué es el archivo ``x.txt`` que viene en el zip.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from vigia.data.load import (
    CMAPS_DIR,
    REPO_ROOT,
    SENSOR_COLS,
    SUBSETS,
    ZIP_PATH,
    load_test,
    load_test_rul,
    load_train,
    sha256_of,
    ZIP_SHA256,
)

DOC_PATH = REPO_ROOT / "docs" / "datos.md"

# Techo para recortar la RUL al medir la correlación (ver sección 4 del doc).
RUL_CAP = 125


def regime_labels(df: pd.DataFrame) -> pd.Series:
    """Asigna a cada fila su régimen de operación.

    Los ajustes traen ruido diminuto (p. ej. op1 = -0.0007 en lugar de 0), así
    que redondeamos: op1 a enteros, op2 a 2 decimales, op3 a enteros. Así las
    filas del mismo régimen caen en la misma "caja". Es un agrupamiento
    sencillo (clusters) sin necesidad de algoritmos complejos.
    """
    # "+ 0.0" convierte el -0.00 que sale al redondear -0.0004 en 0.00.
    key = (
        df["op1"].round(0).astype(int).astype(str)
        + " / "
        + (df["op2"].round(2) + 0.0).map("{:.2f}".format)
        + " / "
        + df["op3"].round(0).astype(int).astype(str)
    )
    return key


def cycles_per_unit(df: pd.DataFrame) -> pd.Series:
    return df.groupby("unit")["cycle"].max()


def sensor_variability(train: pd.DataFrame) -> pd.DataFrame:
    """Para cada sensor: cuántos valores toma dentro de un régimen y si sigue
    al desgaste.

    - ``max_valores_regimen``: el mayor número de valores distintos que toma
      el sensor dentro de un mismo régimen. Si es 1, el sensor solo depende
      del régimen (es "constante"): no dice nada del desgaste.
    - ``corr_rul``: correlación entre el sensor (normalizado dentro de su
      régimen) y la RUL recortada a ``RUL_CAP``. Cerca de 0 = no sigue al
      desgaste; cerca de -1 o +1 = sube o baja a medida que el motor se gasta.
      Es solo una guía rápida, no una selección de variables definitiva.
    """
    regimes = regime_labels(train)
    g = train.groupby(regimes)
    std = g[SENSOR_COLS].transform("std").replace(0, np.nan)
    z = (train[SENSOR_COLS] - g[SENSOR_COLS].transform("mean")) / std
    rul_capped = train["rul"].clip(upper=RUL_CAP)
    rows = []
    for s in SENSOR_COLS:
        max_uniq = int(g[s].nunique().max())
        corr = z[s].corr(rul_capped)
        if max_uniq == 1:
            verdict = "constante"
        elif max_uniq <= 2:
            verdict = "casi constante"
        else:
            verdict = "informativo"
        rows.append(
            {"sensor": s, "valores_totales": int(train[s].nunique()),
             "max_valores_regimen": max_uniq, "corr_rul": corr, "veredicto": verdict}
        )
    return pd.DataFrame(rows)


def identify_x_txt(data_dir: Path = CMAPS_DIR) -> str:
    """Compara x.txt con los RUL_FD00x.txt y describe qué es."""
    path = data_dir / "x.txt"
    if not path.exists():
        return "No hay `x.txt` en la carpeta de datos."
    x = pd.read_csv(path, header=None).iloc[:, 0].astype(int).to_numpy()
    for subset in SUBSETS:
        r = load_test_rul(subset, data_dir)["rul_final"].to_numpy()
        if len(x) == len(r) and (x == r).all():
            return f"`x.txt` es una copia exacta de `RUL_{subset}.txt`."
        if len(x) < len(r) and (x == r[: len(x)]).all():
            return (
                f"`x.txt` tiene {len(x)} números y coinciden uno a uno con las "
                f"{len(x)} primeras líneas de `RUL_{subset}.txt` (que tiene {len(r)}). "
                "Es una copia recortada que se coló en el zip de Kaggle: no "
                "aporta nada y se ignora."
            )
    return f"`x.txt` ({len(x)} números) no coincide con ningún `RUL_FD00x.txt`."


def fmt_int(x: float) -> str:
    """12345 -> '12.345' (separador de miles a la española)."""
    return f"{int(round(x)):,}".replace(",", ".")


def fmt_dec(x: float, nd: int = 1) -> str:
    """0.5 -> '0,5' (coma decimal a la española); NaN -> '-'."""
    if pd.isna(x):
        return "-"
    return f"{x:.{nd}f}".replace(".", ",")


def build_report(data_dir: Path = CMAPS_DIR) -> str:
    lines: list[str] = []
    w = lines.append

    w("# Qué hay en los datos (C-MAPSS)")
    w("")
    w("Documento generado por `python -m vigia.data.profile`. No editar a mano.")
    w("")
    w("Fuente: NASA C-MAPSS (Saxena y Goebel, 2008, NASA Prognostics Center of "
      "Excellence), copia de Kaggle `behrad3d/nasa-cmaps`. ")
    if ZIP_PATH.exists():
        ok = sha256_of(ZIP_PATH) == ZIP_SHA256
        w(f"Huella sha256 del zip: `{ZIP_SHA256}` "
          f"({'verificada' if ok else 'NO coincide'}).")
    w("")
    w("## En pocas palabras")
    w("")
    w("- Cada fila es **un motor en un ciclo** (un vuelo): 3 ajustes de operación "
      "(`op1`-`op3`) y 21 sensores (`s1`-`s21`).")
    w("- En **train** cada motor funciona hasta que falla. En **test** la serie se "
      "corta antes y `RUL_FD00x.txt` dice cuántos ciclos le quedaban.")
    w("- **RUL** (vida útil restante) = ciclos que le quedan al motor. Es lo que "
      "queremos predecir.")
    w("- En el proyecto usamos **FD001** (fácil: un régimen, un modo de fallo) y "
      "**FD004** (difícil: seis regímenes, dos modos de fallo). FD002 y FD003 se "
      "perfilan solo como referencia.")
    w("")

    # ---- 1 y 2: motores y ciclos ----
    w("## 1. Motores y ciclos por motor")
    w("")
    w("| Subconjunto | Motores train | Motores test | Filas train | Filas test | "
      "Ciclos train (mín / mediana / máx) | Ciclos test (mín / mediana / máx) |")
    w("|---|---|---|---|---|---|---|")
    cache: dict[str, tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]] = {}
    for subset in SUBSETS:
        tr = load_train(subset, data_dir)
        te = load_test(subset, data_dir)
        rul = load_test_rul(subset, data_dir)
        cache[subset] = (tr, te, rul)
        ct, ce = cycles_per_unit(tr), cycles_per_unit(te)
        w(f"| {subset} | {tr['unit'].nunique()} | {te['unit'].nunique()} | "
          f"{fmt_int(len(tr))} | {fmt_int(len(te))} | "
          f"{ct.min()} / {ct.median():.0f} / {ct.max()} | "
          f"{ce.min()} / {ce.median():.0f} / {ce.max()} |")
    w("")
    w("Cómo leerlo: en train, los ciclos de un motor son su **vida completa** "
      "(de nuevo a fallo). En test son solo **el trozo observado** antes de "
      "cortar, por eso son más cortos.")
    w("")

    # Comprobación de coherencia: líneas de RUL = motores de test.
    w("Comprobación: en los cuatro subconjuntos, el número de líneas de "
      "`RUL_FD00x.txt` coincide con el de motores de test: "
      + ", ".join(
          f"{s} {'sí' if len(cache[s][2]) == cache[s][1]['unit'].nunique() else 'NO'}"
          for s in SUBSETS)
      + ". Ojo: el `readme.txt` oficial dice que FD004 tiene 248 motores de train y "
      "249 de test, pero los archivos tienen 249 y 248 (están intercambiados en el "
      "readme). Mandan los archivos.")
    w("")

    # ---- 3: regímenes ----
    w("## 2. Condiciones de operación (regímenes)")
    w("")
    w("Los ajustes `op1` (altitud, en miles de pies), `op2` (número de Mach) y "
      "`op3` (empuje, TRA) solo toman unas pocas combinaciones. Redondeando el "
      "ruido, cada combinación es un **régimen**:")
    w("")
    for subset in SUBSETS:
        tr = cache[subset][0]
        reg = regime_labels(tr).value_counts(normalize=True).sort_index()
        parts = ", ".join(f"`{k}` ({fmt_dec(v * 100)} %)" for k, v in reg.items())
        n = len(reg)
        w(f"- **{subset}**: {n} {'régimen' if n == 1 else 'regímenes'} "
          f"(op1 / op2 / op3): {parts}.")
    w("")
    w("Por qué importa: en FD002/FD004 un sensor cambia mucho más al pasar de un "
      "régimen a otro que por el desgaste. Antes de modelar hay que **normalizar "
      "cada sensor dentro de su régimen** (restar la media y dividir por la "
      "desviación de ese régimen, calculadas solo con train).")
    w("")

    # ---- 4: sensores ----
    w("## 3. Sensores constantes o casi constantes")
    w("")
    w("Criterio (medido en train): un sensor es *constante* si dentro de cada "
      "régimen siempre marca el mismo valor (solo cambia cuando cambia el "
      "régimen, no con el desgaste); *casi constante* si dentro de un régimen "
      "no pasa de 2 valores distintos. Los demás son *informativos*.")
    w("")
    w("| Subconjunto | Constantes | Casi constantes | Informativos |")
    w("|---|---|---|---|")
    for subset in SUBSETS:
        v = sensor_variability(cache[subset][0])
        def names(kind: str) -> str:
            sel = v.loc[v["veredicto"] == kind, "sensor"].tolist()
            return ", ".join(sel) if sel else "-"
        w(f"| {subset} | {names('constante')} | {names('casi constante')} | "
          f"{(v['veredicto'] == 'informativo').sum()} sensores |")
    w("")
    w("Detalle por sensor en FD001 y FD004. *Valores/régimen* = máximo de "
      "valores distintos dentro de un régimen. *Corr. RUL* = correlación del "
      f"sensor (normalizado por régimen) con la RUL recortada a {RUL_CAP}: cuanto "
      "más lejos de 0, más claramente sigue al desgaste.")
    w("")
    w("| Sensor | FD001 valores/régimen | FD001 corr. RUL | FD004 valores/régimen | "
      "FD004 corr. RUL |")
    w("|---|---|---|---|---|")
    v1 = sensor_variability(cache["FD001"][0]).set_index("sensor")
    v4 = sensor_variability(cache["FD004"][0]).set_index("sensor")
    for s in SENSOR_COLS:
        w(f"| {s} | {v1.at[s, 'max_valores_regimen']} | {fmt_dec(v1.at[s, 'corr_rul'], 2)} | "
          f"{v4.at[s, 'max_valores_regimen']} | {fmt_dec(v4.at[s, 'corr_rul'], 2)} |")
    w("")
    w("Observación: en FD004 algunos sensores se comportan distinto que en "
      "FD001: s15, s20 y s21 casi no se correlacionan con la RUL, y s7 y s12 "
      "cambian de signo. Una explicación probable es "
      "que FD004 mezcla dos modos de fallo (compresor HPC y ventilador) que "
      "mueven esos sensores en sentidos distintos. La fase 1 lo comprueba y los "
      "datos lo apoyan (ver [`baselines.md`](baselines.md)): no se descartan.")
    w("")

    # ---- 5: RUL test ----
    w("## 4. RUL verdadera del test")
    w("")
    w("Cuántos ciclos les quedaban a los motores de test cuando se cortó su serie.")
    w("")
    w("| Subconjunto | Motores | Mín | P25 | Mediana | Media | P75 | Máx | "
      f"RUL ≤ 30 | RUL > {RUL_CAP} |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for subset in SUBSETS:
        r = cache[subset][2]["rul_final"]
        w(f"| {subset} | {len(r)} | {r.min()} | {r.quantile(0.25):.0f} | "
          f"{r.median():.0f} | {fmt_dec(r.mean())} | {r.quantile(0.75):.0f} | {r.max()} | "
          f"{(r <= 30).sum()} ({(r <= 30).mean() * 100:.0f} %) | "
          f"{(r > RUL_CAP).sum()} ({(r > RUL_CAP).mean() * 100:.0f} %) |")
    w("")
    w("Cómo leerlo: *RUL ≤ 30* son los motores que ya están cerca del fallo "
      "(donde una alarma tiene que acertar). *RUL > 125* son motores casi "
      "nuevos: ahí es normal **recortar la RUL** a un techo (~125), porque un "
      "motor sano no da pistas de cuánto le queda.")
    w("")

    # ---- 6: x.txt ----
    w("## 5. El archivo `x.txt`")
    w("")
    w(identify_x_txt(data_dir))
    w("")
    return "\n".join(lines)


def main() -> None:
    report = build_report()
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text(report, encoding="utf-8")
    print(f"Escrito {DOC_PATH}")


if __name__ == "__main__":
    main()
