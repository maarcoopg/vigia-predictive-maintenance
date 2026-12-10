"""Lectura del dataset NASA C-MAPSS (turbofanes simulados hasta el fallo).

Idea general, en sencillo:
- Cada archivo ``train_FD00x.txt`` tiene muchos motores. Cada motor se mide
  una vez por "ciclo" (un vuelo) desde que está nuevo hasta que falla.
- Cada archivo ``test_FD00x.txt`` tiene otros motores, pero su serie se corta
  ANTES del fallo. Cuántos ciclos les quedaban de verdad está en
  ``RUL_FD00x.txt`` (una línea por motor, en el mismo orden).
- RUL = Remaining Useful Life = ciclos que le quedan al motor hasta fallar.

Los archivos no traen cabecera: son 26 columnas de números separadas por
espacios. Aquí les damos nombre para poder trabajar con ellas.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

# Raíz del repositorio (este archivo está en src/vigia/data/load.py).
REPO_ROOT = Path(__file__).resolve().parents[3]

# Dónde esperamos encontrar los datos (ver README: no se redistribuyen).
RAW_DIR = REPO_ROOT / "data" / "raw"
ZIP_PATH = RAW_DIR / "nasa-cmaps.zip"
CMAPS_DIR = RAW_DIR / "CMaps"

# Huella (sha256) del zip de Kaggle "behrad3d/nasa-cmaps" con el que se ha
# trabajado. Si el archivo cambia aunque sea un byte, la huella cambia: así
# sabemos que todos usamos exactamente los mismos datos.
ZIP_SHA256 = "bb97bc5e283c38b869b227fcfda17772148113dd90b4d6fe0277864fd23e6c1a"

SUBSETS = ("FD001", "FD002", "FD003", "FD004")

# Nombres de las 26 columnas, en el orden del readme oficial:
# motor, ciclo, 3 ajustes de operación y 21 sensores.
OP_COLS = ["op1", "op2", "op3"]
SENSOR_COLS = [f"s{i}" for i in range(1, 22)]
COLUMNS = ["unit", "cycle", *OP_COLS, *SENSOR_COLS]


def sha256_of(path: Path, chunk_size: int = 1 << 20) -> str:
    """Calcula la huella sha256 de un archivo leyéndolo por trozos."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_zip(path: Path = ZIP_PATH, expected: str = ZIP_SHA256) -> None:
    """Comprueba que el zip descargado es exactamente el esperado.

    Lanza FileNotFoundError si no está y ValueError si la huella no coincide.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"No encuentro {path}. Descárgalo de Kaggle (ver README) y déjalo ahí."
        )
    actual = sha256_of(path)
    if actual != expected:
        raise ValueError(
            f"El sha256 de {path.name} no coincide.\n"
            f"  esperado: {expected}\n  obtenido: {actual}"
        )


def _check_subset(subset: str) -> str:
    subset = subset.upper()
    if subset not in SUBSETS:
        raise ValueError(f"Subconjunto desconocido: {subset}. Usa uno de {SUBSETS}.")
    return subset


def _read_table(path: Path) -> pd.DataFrame:
    """Lee un train/test: números separados por espacios, sin cabecera.

    Las líneas acaban con espacios sobrantes; ``sep=r"\\s+"`` los ignora.
    """
    df = pd.read_csv(path, sep=r"\s+", header=None, names=COLUMNS)
    df["unit"] = df["unit"].astype(int)
    df["cycle"] = df["cycle"].astype(int)
    return df


def load_train(subset: str = "FD001", data_dir: Path = CMAPS_DIR) -> pd.DataFrame:
    """Carga el entrenamiento y añade la columna ``rul``.

    En entrenamiento cada motor llega hasta el fallo, así que el último ciclo
    registrado es el del fallo. Por eso:
        rul = último ciclo del motor - ciclo actual
    Ejemplo: un motor que falla en el ciclo 192 tiene rul=191 en el ciclo 1 y
    rul=0 en el ciclo 192.
    """
    subset = _check_subset(subset)
    df = _read_table(data_dir / f"train_{subset}.txt")
    last_cycle = df.groupby("unit")["cycle"].transform("max")
    df["rul"] = (last_cycle - df["cycle"]).astype(int)
    return df


def load_test(subset: str = "FD001", data_dir: Path = CMAPS_DIR) -> pd.DataFrame:
    """Carga el test (series cortadas antes del fallo), sin columna de RUL.

    Para saber la RUL de cada fila hay que combinarlo con ``load_test_rul``
    (ver ``load_test_with_rul``).
    """
    subset = _check_subset(subset)
    return _read_table(data_dir / f"test_{subset}.txt")


def load_test_rul(subset: str = "FD001", data_dir: Path = CMAPS_DIR) -> pd.DataFrame:
    """RUL verdadera de cada motor de test en su ÚLTIMO ciclo observado.

    El archivo es una columna de números; la línea i corresponde al motor i.
    Devuelve un DataFrame con columnas ``unit`` y ``rul_final``.
    """
    subset = _check_subset(subset)
    s = pd.read_csv(
        data_dir / f"RUL_{subset}.txt", sep=r"\s+", header=None, names=["rul_final"]
    )["rul_final"].astype(int)
    return pd.DataFrame({"unit": range(1, len(s) + 1), "rul_final": s.to_numpy()})


def load_test_with_rul(subset: str = "FD001", data_dir: Path = CMAPS_DIR) -> pd.DataFrame:
    """Test con la RUL verdadera de cada fila.

    Si a un motor le quedaban ``rul_final`` ciclos en su último ciclo
    observado, en un ciclo anterior le quedaban más:
        rul = rul_final + (último ciclo observado - ciclo actual)
    """
    test = load_test(subset, data_dir)
    rul = load_test_rul(subset, data_dir)
    last_cycle = test.groupby("unit")["cycle"].transform("max")
    test = test.merge(rul, on="unit", how="left", validate="many_to_one")
    test["rul"] = (test["rul_final"] + last_cycle - test["cycle"]).astype(int)
    return test.drop(columns="rul_final")
