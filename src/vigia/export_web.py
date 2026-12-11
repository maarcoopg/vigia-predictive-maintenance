"""Exportación determinista de la flota simulada con predicciones por motor excluido."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from vigia.data.load import REPO_ROOT, load_train
from vigia.evaluation.splits import unit_kfold
from vigia.models.anomaly import HealthyDetector

SUBSETS = ('FD001', 'FD004')
PERCENTILES = (.05, .25, .45, .65, .85, .95)
STARTS = (.30, .45, .55, .65, .75, .85)
ZONES = ('fan', 'lpc', 'hpc', 'comb', 'hpt', 'lpt', 'bypass')
# Símbolos y unidades contrastados con la tabla 2 de Saxena et al. (2008).
# Las unidades describen la señal original; los valores exportados son z sin unidad.
_ROWS = [
 ('T2', 'Temperatura total de entrada al ventilador (°R)', 'fan'),
 ('T24', 'Temperatura total de salida del compresor de baja presión (°R)', 'lpc'),
 ('T30', 'Temperatura total de salida del compresor de alta presión (°R)', 'hpc'),
 ('T50', 'Temperatura total de salida de la turbina de baja presión (°R)', 'lpt'),
 ('P2', 'Presión de entrada al ventilador (psia)', 'fan'),
 ('P15', 'Presión total del conducto de derivación (psia)', 'bypass'),
 ('P30', 'Presión total de salida del compresor de alta presión (psia)', 'hpc'),
 ('Nf', 'Velocidad del ventilador (rpm)', 'fan'),
 ('Nc', 'Velocidad del núcleo (rpm)', 'hpc'),
 ('epr', 'Relación de presiones del motor (sin unidad)', 'lpt'),
 ('Ps30', 'Presión estática de salida del compresor de alta presión (psia)', 'hpc'),
 ('phi', 'Caudal de combustible dividido por Ps30 (pps/psi)', 'comb'),
 ('NRf', 'Velocidad corregida del ventilador (rpm)', 'fan'),
 ('NRc', 'Velocidad corregida del núcleo (rpm)', 'hpc'),
 ('BPR', 'Relación de derivación (sin unidad)', 'bypass'),
 ('farB', 'Relación combustible-aire del quemador (sin unidad)', 'comb'),
 ('htBleed', 'Entalpía del aire de sangrado (unidad no indicada)', 'hpt'),
 ('Nf_dmd', 'Velocidad demandada del ventilador (rpm)', 'fan'),
 ('PCNfR_dmd', 'Velocidad corregida demandada del ventilador (rpm)', 'fan'),
 ('W31', 'Caudal de sangrado para refrigerar la turbina de alta presión (lbm/s)', 'hpt'),
 ('W32', 'Caudal de sangrado para refrigerar la turbina de baja presión (lbm/s)', 'lpt'),
]
SENSORS = {f's{i}': dict(zip(('name', 'label', 'zone'), row))
           for i, row in enumerate(_ROWS, 1)}


def select_units(oof):
    """MAE contra objetivo con techo 125; empate por unit, índice más próximo.

    Percentil q: floor(q*(n-1)+0.5). maeRank es el rango efectivo / (n-1).
    """
    errors = (oof.lgbm - oof.rul_uncapped.clip(upper=125)).abs()
    ranked = errors.groupby(oof.unit).mean().rename('mae').reset_index()
    ranked = ranked.sort_values(['mae', 'unit']).reset_index(drop=True)
    n = len(ranked)
    if n < 6:
        raise ValueError('Se necesitan al menos seis motores.')
    positions = [int(np.floor(q * (n - 1) + .5)) for q in PERCENTILES]
    return [(int(ranked.iloc[p].unit), p / (n - 1)) for p in positions]


def zone_values(z):
    """Máximo absoluto, después mediana causal; al inicio usa ciclos disponibles.

    Una zona sin sensores variables vale cero (sin desviación observable).
    Se calcula antes de redondear los z destinados a la interfaz.
    """
    result = {}
    for zone in ZONES:
        cols = [s for s in z if SENSORS[s]['zone'] == zone]
        raw = z[cols].abs().max(axis=1) if cols else pd.Series(0., index=z.index)
        result[zone] = (raw.rolling(5, min_periods=1).median() / 6).clip(upper=1).tolist()
    return result


def aligned(frame, reference):
    if frame.duplicated(['unit', 'cycle']).any():
        raise ValueError('Ciclos duplicados.')
    frame = frame.set_index(['unit', 'cycle']).sort_index()
    keys = pd.MultiIndex.from_frame(reference[['unit', 'cycle']])
    if len(frame) != len(keys) or not frame.index.equals(keys):
        raise ValueError('Cobertura de ciclos incompleta.')
    return frame.reset_index()


def read_risk(path, reference):
    """Un archivo parcial no habilita riesgos, ni siquiera para motores completos."""
    if not path.exists():
        return None
    try:
        risk = aligned(pd.read_parquet(path), reference)
        cols = ['risk_15', 'risk_30', 'risk_50']
        values = risk[cols].to_numpy(dtype=float)
        if (not np.isfinite(values).all() or (values < 0).any()
                or (values > 1).any() or (np.diff(values, axis=1) < 0).any()
                or not np.array_equal(risk.fold, reference.fold)):
            return None
        return risk
    except (ValueError, KeyError, OSError):
        return None


def build_export(root=REPO_ROOT):
    root = Path(root)
    report = json.loads((root / 'reports/anomaly.json').read_text(encoding='utf-8'))
    fleet = {'schema': 1, 'source': 'NASA C-MAPSS (datos simulados)',
             'models': {'rul': 'lightgbm', 'risk': None}, 'sensors': {}, 'machines': []}
    files, used, risk_sources = {}, set(), []
    for subset in SUBSETS:
        train = load_train(subset).sort_values(['unit', 'cycle']).reset_index(drop=True)
        directory = root / 'data/interim'
        oof = aligned(pd.read_parquet(directory / f'oof_{subset}.parquet'), train)
        anomaly = aligned(pd.read_parquet(directory / f'anomaly_{subset}.parquet'), train)
        if not np.array_equal(oof.rul_uncapped, train.rul):
            raise ValueError('RUL sin recortar inconsistente.')
        selected = select_units(oof)
        wanted = {u for u, _ in selected}
        normalized = {}
        folds = {f['fold']: f for f in report['subsets'][subset]['folds']}
        for fold, (tr, va) in enumerate(unit_kfold(train.unit, n_splits=5, seed=42)):
            if not (oof.iloc[va].fold.eq(fold).all() and anomaly.iloc[va].fold.eq(fold).all()):
                raise ValueError('Folds incompatibles.')
            validation = train.iloc[va]
            if not wanted.intersection(validation.unit):
                continue
            config = {k: report['config'][k] for k in (
                'healthy_cycles', 'window', 'k', 'quantile', 'calibration_fraction', 'shrinkage', 'seed')}
            model = HealthyDetector(**config).fit(train.iloc[tr])
            if not np.isclose(model.threshold_, folds[fold]['threshold'], rtol=1e-10):
                raise ValueError('Umbral incompatible con el ajuste por fold.')
            for unit in sorted(wanted.intersection(validation.unit)):
                rows = validation[validation.unit.eq(unit)]
                normalized[unit] = model.normalizer_.normalize(rows)
        for i, (unit, rank) in enumerate(selected):
            rows = oof[oof.unit.eq(unit)]
            a = anomaly[anomaly.unit.eq(unit)]
            life = len(rows)
            if rows.cycle.tolist() != list(range(1, life + 1)):
                raise ValueError('Historia no consecutiva.')
            quantiles = rows[['lgbm_p10', 'lgbm', 'lgbm_p90']].to_numpy()
            if (not np.isfinite(quantiles).all() or (quantiles < 0).any()
                    or (quantiles > 125).any() or (np.diff(quantiles, axis=1) < 0).any()):
                raise ValueError('Cuantiles fuera de rango o cruzados.')
            if (not a.score.iloc[:4].isna().all() or not np.isfinite(a.score.iloc[4:]).all()
                    or (a.score.dropna() < 0).any() or not a.alert.isin([0, 1]).all()):
                raise ValueError('Anomalías inválidas.')
            identifier = f'{subset.lower()}-{unit}'
            filename = f'units/{identifier}.json'
            alert_cycles = a.loc[a.alert.astype(bool), 'cycle']
            fleet['machines'].append({'id': identifier, 'name': f'M-{len(files)+1:02d}',
                'subset': subset, 'unit': unit, 'life': life,
                'startCycle': max(1, int(life * STARTS[i])),
                'alertCycle': int(alert_cycles.iloc[0]) if len(alert_cycles) else None,
                'maeRank': rank, 'file': filename})
            z = normalized[unit]
            used.update(z.columns)
            files[filename] = {'id': identifier, 'cycles': rows.cycle.tolist(),
                'rul': rows.rul_uncapped.astype(int).tolist(),
                'p10': quantiles[:, 0].tolist(), 'p50': quantiles[:, 1].tolist(),
                'p90': quantiles[:, 2].tolist(),
                'risk15': None, 'risk30': None, 'risk50': None,
                'score': [None if pd.isna(v) else float(v) for v in a.score],
                'threshold': float(folds[int(rows.fold.iloc[0])]['threshold']),
                'alert': a.alert.astype(int).tolist(), 'zones': zone_values(z),
                'sensors': {s: z[s].round(2).tolist() for s in z}}
        risk_sources.append((subset, oof))
    # Leer al final: la generación de predicciones puede terminar durante el ajuste.
    complete = True
    for subset, oof in risk_sources:
        risk = read_risk(root / f'data/interim/oof_survival_{subset}.parquet', oof)
        complete = complete and risk is not None
        if risk is not None:
            for machine in fleet['machines']:
                if machine['subset'] == subset:
                    rows = risk[risk.unit.eq(machine['unit'])]
                    for h in (15, 30, 50):
                        files[machine['file']][f'risk{h}'] = rows[f'risk_{h}'].tolist()
    fleet['models']['risk'] = 'supervivencia' if complete else None
    fleet['sensors'] = {s: meta for s, meta in SENSORS.items() if s in used}
    return {'fleet.json': fleet, **files}


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')


def main():
    files = build_export()
    destination = REPO_ROOT / 'web/public/data'
    total = 0
    for name, value in files.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = encode(value)
        path.write_bytes(payload)
        total += len(payload)
    print(f'{len(files)} JSON, {total} bytes ({total / 1024:.2f} KiB)')
    for m in files['fleet.json']['machines']:
        print(f"{m['name']} {m['id']}: alerta {m['alertCycle']}")


if __name__ == '__main__':
    main()
