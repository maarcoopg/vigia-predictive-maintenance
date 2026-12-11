"""Red neuronal temporal que responde con un riesgo de fallo, no con un número.

Mira los últimos 30 ciclos de sensores de un motor y reparte el futuro en
tramos de 5 ciclos. Para cada tramo estima el **hazard**: si el motor llega
vivo hasta ahí, ¿qué probabilidad hay de que falle dentro de ese tramo?

Encadenando esos riesgos sale todo lo demás, siempre coherente:

- P(fallo en <= h ciclos), para cualquier h hasta 124;
- la mediana (predicción central) y los bordes P10 y P90, que no pueden
  cruzarse porque salen de la misma curva.

Se usa igual que los demás modelos:

    model.fit(X, rul)            # X: filas crudas de motores de entrenamiento
    model.predict(X)             # mediana, en [0, 125]
    model.predict_interval(X)    # tabla con p10, p50 y p90
    model.predict_risk(X, 30)    # P(fallo en <= 30 ciclos)

**Censura.** Cuando a un motor le quedan 125 ciclos o más, al modelo solo se
le dice "sobrevive al menos 125". Ridge y LightGBM, en cambio, aprenden que
le quedan exactamente 125, que no es verdad.

Necesita PyTorch (``pip install -e .[survival]``).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as F

from vigia.data.load import SENSOR_COLS
from vigia.data.profile import regime_labels
from vigia.evaluation.splits import RUL_CAP, unit_kfold
from vigia.features import FeatureBuilder
from vigia.models.baselines import _Baseline

# Último ciclo (incluido) de cada tramo: 0-5, 6-10, ..., 116-120, 121-124.
# Así 15, 30 y 50 caen justo en un borde. De 125 en adelante no se distingue.
EDGES = np.array([*range(5, RUL_CAP, 5), RUL_CAP - 1])
N_BINS = len(EDGES)

# Rejilla: ancho de la red. Se elige dentro de fit, junto con las épocas.
CHANNELS_GRID = (32, 64)
SEEDS = (42, 43, 44)

# Fijados de antemano, sin probar alternativas.
DILATIONS = (1, 2, 4, 8)  # con núcleo 3, la red alcanza a ver 31 ciclos
KERNEL = 3
DROPOUT = 0.1
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-4
BATCH_SIZE = 256
# Dos ciclos seguidos de un motor son casi iguales: en cada época se visita
# una cuarta parte de las filas, distinta cada vez.
EPOCH_FRACTION = 0.25
MAX_EPOCHS = 80
PATIENCE = 10
Z_CLIP = 8.0  # frena valores absurdos de un sensor


# ---------- la pérdida y la curva de riesgo ----------


def bins_survived(rul) -> np.ndarray:
    """Tramos completos que supera cada fila.

    Es también el número del tramo en que falla. Si vale ``N_BINS``, no se le
    ha visto fallar dentro de la ventana de 125 ciclos: fila censurada.
    """
    return np.searchsorted(EDGES, np.asarray(rul), side="left")


def survival_nll(logits: torch.Tensor, survived: torch.Tensor) -> torch.Tensor:
    """Pérdida de cada fila: menos el logaritmo de la probabilidad de lo visto.

    - Si falla en el tramo k: superó los anteriores y cayó en k.
      ``-[log h_k + suma de log(1 - h_j) para j < k]``
    - Si está censurada: superó todos. ``-suma de log(1 - h_j)``.
    """
    n_bins = logits.shape[1]
    steps = torch.arange(n_bins, device=logits.device)
    passed = steps < survived[:, None]
    failed = steps == survived[:, None]
    # log(1 - sigmoid(x)) = logsigmoid(-x), sin problemas de redondeo.
    return -(F.logsigmoid(-logits) * passed + F.logsigmoid(logits) * failed).sum(dim=1)


def cdf_from_logits(logits: torch.Tensor) -> torch.Tensor:
    """P(fallo hasta el final de cada tramo) = 1 - P(superarlos todos)."""
    return 1 - torch.exp(torch.cumsum(F.logsigmoid(-logits), dim=1))


_KNOTS = np.array([-1, *EDGES], dtype=float)


def risk_at(cdf: np.ndarray, h: float) -> np.ndarray:
    """P(RUL <= h). Dentro de un tramo se reparte por igual entre sus ciclos."""
    if not 0 <= h <= EDGES[-1]:
        raise ValueError(f"h debe estar entre 0 y {EDGES[-1]}: más allá no se ha modelado.")
    full = np.hstack([np.zeros((len(cdf), 1)), cdf])
    j = int(np.searchsorted(_KNOTS, h, side="left"))
    weight = (h - _KNOTS[j - 1]) / (_KNOTS[j] - _KNOTS[j - 1])
    return full[:, j - 1] + weight * (full[:, j] - full[:, j - 1])


def quantile_at(cdf: np.ndarray, q: float) -> np.ndarray:
    """Ciclo en que el riesgo acumulado llega a ``q``; 125 si no llega antes."""
    full = np.hstack([np.zeros((len(cdf), 1)), cdf])
    reached = full >= q
    j = np.maximum(reached.argmax(axis=1), 1)
    rows = np.arange(len(cdf))
    lo, hi = full[rows, j - 1], full[rows, j]
    width = np.where(hi > lo, hi - lo, 1.0)
    value = _KNOTS[j - 1] + (q - lo) / width * (_KNOTS[j] - _KNOTS[j - 1])
    return np.where(reached.any(axis=1), np.clip(value, 0, RUL_CAP), float(RUL_CAP))


# ---------- la red ----------


class TCN(nn.Module):
    """Red convolucional temporal: filtros que recorren la ventana.

    Cada capa es causal (el ciclo t solo mezcla ciclos <= t) y salta cada vez
    más ciclos, de modo que con cuatro capas se abarca toda la ventana. Al
    final se juntan el último ciclo y la media de los ciclos con datos.
    """

    def __init__(self, n_sensors: int, channels: int, dropout: float = DROPOUT):
        super().__init__()
        # Un canal más: la máscara, que dice qué ciclos son relleno.
        self.enter = nn.Conv1d(n_sensors + 1, channels, 1)
        self.convs = nn.ModuleList(
            nn.Conv1d(channels, channels, KERNEL, dilation=d) for d in DILATIONS
        )
        self.dropout = nn.Dropout(dropout)
        self.head = nn.Linear(2 * channels, N_BINS)

    def sequence(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        """Lo que calcula la red en cada ciclo de la ventana."""
        real = mask.unsqueeze(1)
        h = self.enter(torch.cat([x.clamp(-Z_CLIP, Z_CLIP) * real, real], dim=1))
        for conv, d in zip(self.convs, DILATIONS):
            # Relleno solo por la izquierda: por eso no se ve el futuro.
            h = h + self.dropout(F.relu(conv(F.pad(h, ((KERNEL - 1) * d, 0)))))
        return h

    def forward(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        """``x``: (filas, sensores, ciclos). ``mask``: (filas, ciclos), 1 = dato real."""
        h = self.sequence(x, mask)
        real = mask.unsqueeze(1)
        mean = (h * real).sum(dim=2) / real.sum(dim=2)
        return self.head(torch.cat([h[:, :, -1], mean], dim=1))


class Ensemble(nn.Module):
    """Varias redes iguales con distinta semilla: se promedian sus riesgos."""

    def __init__(self, nets: Sequence[TCN]):
        super().__init__()
        self.nets = nn.ModuleList(nets)

    def forward(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        return torch.stack([cdf_from_logits(net(x, mask)) for net in self.nets]).mean(dim=0)


# ---------- de filas a ventanas ----------


class Windows:
    """Los últimos ``window`` ciclos de cada fila, con relleno a la izquierda.

    No copia las ventanas: guarda los sensores una vez y, para cada fila, qué
    posiciones forman su ventana.
    """

    def __init__(self, features: FeatureBuilder, X: pd.DataFrame, window: int):
        if X[[*SENSOR_COLS, "op1", "op2", "op3"]].isna().any().any():
            raise ValueError("Hay valores vacíos en los sensores o en los ajustes.")
        if X.duplicated(["unit", "cycle"]).any():
            raise ValueError("Hay ciclos repetidos dentro de un motor.")
        n = len(X)
        order = np.lexsort((X["cycle"].to_numpy(), X["unit"].to_numpy()))
        ordered = X.iloc[order]
        z = features.normalize(ordered).to_numpy(dtype=np.float32)
        # La última fila, de ceros, es el relleno.
        self.z = torch.from_numpy(np.vstack([z, np.zeros((1, z.shape[1]), np.float32)]))
        age = ordered.groupby("unit").cumcount().to_numpy()
        back = np.arange(window - 1, -1, -1)
        index = np.where(age[:, None] >= back, np.arange(n)[:, None] - back, n)
        # En el mismo orden en que llegaron las filas.
        self.index = torch.empty((n, window), dtype=torch.long)
        self.index[torch.from_numpy(order)] = torch.from_numpy(index)

    def __len__(self) -> int:
        return len(self.index)

    def batch(self, rows) -> tuple[torch.Tensor, torch.Tensor]:
        index = self.index[rows]
        return self.z[index].transpose(1, 2), (index < len(self.z) - 1).float()


@contextmanager
def _reproducible(threads: int):
    """Hilos fijos, sin tocar el estado de torch de quien llama."""
    before = torch.get_num_threads()
    torch.set_num_threads(threads)
    try:
        with torch.random.fork_rng(devices=[]):
            yield
    finally:
        torch.set_num_threads(before)


class _Trainer:
    """Una red en entrenamiento, época a época."""

    def __init__(self, data: Windows, survived: np.ndarray, channels: int, seed: int):
        self.data = data
        self.survived = torch.from_numpy(survived)
        torch.manual_seed(seed)
        self.net = TCN(data.z.shape[1], channels)
        self.optimizer = torch.optim.AdamW(
            self.net.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY
        )
        self.rng = np.random.default_rng(seed)

    def epoch(self) -> None:
        self.net.train()
        n = len(self.data)
        chosen = self.rng.permutation(n)[: max(int(n * EPOCH_FRACTION), 1)]
        for start in range(0, len(chosen), BATCH_SIZE):
            rows = torch.from_numpy(chosen[start : start + BATCH_SIZE])
            loss = survival_nll(self.net(*self.data.batch(rows)), self.survived[rows]).mean()
            self.optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(self.net.parameters(), 1.0)
            self.optimizer.step()


@torch.no_grad()
def _apply(module: nn.Module, data: Windows) -> torch.Tensor:
    module.eval()
    return torch.cat([
        module(*data.batch(slice(start, start + 4096))) for start in range(0, len(data), 4096)
    ])


class SurvivalRul(_Baseline):
    """Red temporal con salida de supervivencia, ajustada por dentro por motor.

    Dentro de ``fit`` los motores recibidos se reparten en ``n_inner`` grupos.
    Con ellos se eligen el ancho de la red y el número de épocas (parada
    temprana): los que dan menor pérdida en motores no vistos. Después se
    entrena con todos los motores, una red por semilla.
    """

    def __init__(
        self,
        channels_grid: Sequence[int] = CHANNELS_GRID,
        seeds: Sequence[int] = SEEDS,
        n_inner: int = 4,
        max_epochs: int = MAX_EPOCHS,
        patience: int = PATIENCE,
        window: int = 30,
        seed: int = 42,
        num_threads: int = 2,
    ):
        # El techo no se puede cambiar: los tramos dependen de él.
        super().__init__(RUL_CAP)
        self.channels_grid = tuple(channels_grid)
        self.seeds = tuple(seeds)
        self.n_inner = n_inner
        self.max_epochs = max_epochs
        self.patience = patience
        self.window = window
        self.seed = seed
        self.num_threads = num_threads

    # ---------- entrenamiento ----------

    def _fit(self, X, y):
        survived = bins_survived(y)
        with _reproducible(self.num_threads):
            self._choose_params(X, survived)
            self.features_ = FeatureBuilder(window=self.window).fit(X)
            data = Windows(self.features_, X, self.window)
            nets = []
            for seed in self.seeds:
                trainer = _Trainer(data, survived, self.params_["channels"], seed)
                for _ in range(self.params_["epochs"]):
                    trainer.epoch()
                nets.append(trainer.net)
            self.model_ = Ensemble(nets).eval()

    def _choose_params(self, X, survived) -> None:
        # Las medias por régimen también se reajustan en cada grupo interno.
        inner = []
        for tr, va in unit_kfold(X["unit"], n_splits=self.n_inner, seed=self.seed):
            features = FeatureBuilder(window=self.window).fit(X.iloc[tr])
            inner.append((Windows(features, X.iloc[tr], self.window), survived[tr],
                          Windows(features, X.iloc[va], self.window),
                          torch.from_numpy(survived[va])))

        self.inner_curves_ = {}
        for channels in self.channels_grid:
            trainers = [_Trainer(data, target, channels, self.seed)
                        for data, target, _, _ in inner]
            curve: list[float] = []
            # Todas avanzan a la vez y se para cuando la media deja de bajar.
            while len(curve) < self.max_epochs:
                total = 0.0
                for trainer, (_, _, data, target) in zip(trainers, inner):
                    trainer.epoch()
                    total += survival_nll(_apply(trainer.net, data), target).double().sum().item()
                curve.append(total / len(X))
                if len(curve) - 1 - int(np.argmin(curve)) >= self.patience:
                    break
            self.inner_curves_[channels] = curve
        # A igualdad de pérdida gana la red más pequeña.
        best = min(self.inner_curves_, key=lambda c: min(self.inner_curves_[c]))
        self.params_ = {"channels": best,
                        "epochs": int(np.argmin(self.inner_curves_[best])) + 1}

    # ---------- predicción ----------

    def predict_cdf(self, X: pd.DataFrame, member: int | None = None) -> np.ndarray:
        """P(fallo hasta el final de cada tramo): una fila por ciclo.

        Con ``member`` responde solo una de las redes, para ver cuánto cambia
        el resultado con la semilla.
        """
        module = self.model_ if member is None else Ensemble([self.model_.nets[member]])
        with _reproducible(self.num_threads):
            cdf = _apply(module, Windows(self.features_, X, self.window))
        return cdf.numpy().astype(float)

    def _predict(self, X):
        return quantile_at(self.predict_cdf(X), 0.5)

    def predict_interval(self, X: pd.DataFrame) -> pd.DataFrame:
        """Tabla con ``p10``, ``p50`` y ``p90``. ``p50`` es igual que ``predict``."""
        return interval_from_cdf(self.predict_cdf(X), X.index)

    def predict_risk(self, X: pd.DataFrame, h: float) -> np.ndarray:
        """P(al motor le quedan ``h`` ciclos o menos)."""
        return risk_at(self.predict_cdf(X), h)

    @property
    def n_parameters(self) -> int:
        """Pesos de UNA red (hay una por semilla)."""
        return sum(p.numel() for p in self.model_.nets[0].parameters())


def interval_from_cdf(cdf: np.ndarray, index=None) -> pd.DataFrame:
    return pd.DataFrame({name: quantile_at(cdf, q)
                         for name, q in (("p10", 0.1), ("p50", 0.5), ("p90", 0.9))}, index=index)


# ---------- exportación ----------


def export_onnx(model: SurvivalRul, onnx_path: Path, json_path: Path) -> None:
    """Guarda las redes en ONNX y, aparte, cómo preparar sus entradas.

    Entradas: ``x`` (filas, sensores, ciclos), ya normalizada y con ceros en
    el relleno, y ``mask`` (filas, ciclos). Salida ``cdf``: P(fallo hasta el
    final de cada tramo).
    """
    features = model.features_
    sensors = features.sensors_
    onnx_path.parent.mkdir(parents=True, exist_ok=True)
    example = (torch.zeros(2, len(sensors), model.window), torch.ones(2, model.window))
    torch.onnx.export(
        model.model_, example, str(onnx_path), input_names=["x", "mask"], output_names=["cdf"],
        dynamic_axes={name: {0: "filas"} for name in ("x", "mask", "cdf")}, dynamo=False,
    )

    def table(values: pd.DataFrame) -> dict:
        return {str(regime): [None if np.isnan(v) else float(v) for v in row]
                for regime, row in zip(values.index, values[sensors].to_numpy())}

    json_path.write_text(json.dumps({
        "sensors": sensors,
        "window": model.window,
        "regime_rule": "op1 redondeado a entero, op2 a 2 decimales y op3 a entero",
        "normalization": "z = (valor - mean) / std del régimen; si std es null, z = 0",
        "mean": table(features.mean_),
        "std": table(features.std_),
        "padding": "a la izquierda, con x = 0 y mask = 0",
        "bin_last_cycle": EDGES.tolist(),
        "output": "cdf[j] = P(RUL <= bin_last_cycle[j]); interpolar en línea recta desde "
                  "cdf = 0 en -1. Un cuantil que no se alcanza vale rul_cap.",
        "rul_cap": RUL_CAP,
        "params": model.params_,
        "seeds": list(model.seeds),
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def normalized_windows(model: SurvivalRul, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Las entradas ``x`` y ``mask`` que espera el modelo exportado."""
    x, mask = Windows(model.features_, X, model.window).batch(slice(None))
    return x.numpy(), mask.numpy()
