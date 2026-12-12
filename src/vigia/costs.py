"""Simulación de mantenimiento con predicciones fuera de muestra."""
from __future__ import annotations

import numpy as np
import pandas as pd

C_PLAN = 2_000_000  # retirada planificada de un turbofán de pasillo único, orden de magnitud del sector
R_DEFAULT = 2  # un fallo en servicio cuesta unas dos veces una retirada planificada
HORIZONTES = (15, 30, 50)
RATIOS = np.unique(np.r_[np.geomspace(1.5, 100, 25), 2, 5])  # incluye los ejemplos de avión (2) y de planta (5)
UMBRALES = np.concatenate([[.0025, .005, .01, .015], np.arange(2, 99, 2) / 100])
EDADES = np.arange(10, 1001, 5)


def preparar(supervivencia, anomalias):
    """Valida historias completas y alinea las dos fuentes por motor y ciclo."""
    claves = ['unit', 'cycle']
    s = supervivencia.sort_values(claves).reset_index(drop=True).copy()
    a = anomalias.sort_values(claves).reset_index(drop=True)
    if s.empty or s.duplicated(claves).any() or a.duplicated(claves).any():
        raise ValueError('Historias vacías o ciclos duplicados.')
    if not s[claves + ['fold']].equals(a[claves + ['fold']]):
        raise ValueError('Cobertura o folds incompatibles.')
    columnas = claves + ['fold', 'rul_uncapped'] + [f'risk_{d}' for d in HORIZONTES]
    if not np.isfinite(s[columnas].to_numpy(dtype=float)).all():
        raise ValueError('Valores no finitos.')
    if not a.alert.isin([0, 1]).all():
        raise ValueError('Alertas inválidas.')
    riesgos = s[[f'risk_{d}' for d in HORIZONTES]].to_numpy()
    if ((riesgos < 0) | (riesgos > 1)).any():
        raise ValueError('Riesgos fuera de rango.')
    for _, motor in s.groupby('unit'):
        vida = int(motor.cycle.max())
        if (motor.fold.nunique() != 1 or
                motor.cycle.tolist() != list(range(1, vida + 1)) or
                not np.array_equal(motor.rul_uncapped, vida - motor.cycle)):
            raise ValueError('Vida, ciclos o fold inconsistentes.')
    if s.fold.nunique() < 2:
        raise ValueError('Se necesitan al menos dos folds.')
    s['alert'] = a.alert.to_numpy()
    return s


def simular_motor(motor, estrategia, d=30, tau=.5, edad=100):
    """Devuelve la retirada efectiva; un aviso tardío acaba en fallo."""
    motor = motor.sort_values('cycle')
    vida = int(motor.cycle.max())
    disparo = None
    if estrategia == 'correctivo':
        retirada, fallo = vida, True
    elif estrategia == 'oraculo':
        retirada, fallo = vida, False
    elif estrategia == 'calendario':
        if edad <= 0:
            raise ValueError('La edad debe ser positiva.')
        retirada, fallo = min(int(edad), vida), edad > vida
    elif estrategia in ('predictivo', 'anomalias'):
        if d <= 0:
            raise ValueError('La antelación debe ser positiva.')
        avisos = motor[motor[f'risk_{d}'].ge(tau) if estrategia == 'predictivo'
                       else motor.alert.eq(1)]
        disparo = int(avisos.cycle.iloc[0]) if len(avisos) else None
        fallo = disparo is None or float(avisos.rul_uncapped.iloc[0]) < d
        retirada = vida if fallo else disparo + d
    else:
        raise ValueError('Estrategia desconocida.')
    return {'unit': int(motor.unit.iloc[0]), 'fold': int(motor.fold.iloc[0]),
            'vida': vida, 'disparo': disparo, 'retirada': retirada,
            'fallo': bool(fallo), 'vuelos': retirada,
            'vuelos_tirados': 0 if fallo else vida - retirada}


def candidatos(datos, d, edades=EDADES, umbrales=UMBRALES):
    """Precalcula decisiones independientes de los costes para cada candidato."""
    motores = [m for _, m in datos.groupby('unit', sort=True)]
    resultado = {}
    for estrategia, valores in [('correctivo', [None]), ('oraculo', [None]),
                                ('anomalias', [None]), ('calendario', sorted(set(edades))),
                                ('predictivo', sorted(set(umbrales)))]:
        resultado[estrategia] = []
        for valor in valores:
            opciones = {'edad': valor} if estrategia == 'calendario' else (
                {'tau': valor} if estrategia == 'predictivo' else {})
            registros = [simular_motor(m, estrategia, d=d, **opciones) for m in motores]
            resultado[estrategia].append((None if valor is None else float(valor), registros))
    return resultado


def coste_por_vuelo(registros, r, c_plan=1):
    """Cociente de sumas, sin promediar cocientes individuales."""
    return c_plan * sum(r if m['fallo'] else 1 for m in registros) / sum(m['vuelos'] for m in registros)


def evaluar(cache, r, c_plan=C_PLAN):
    """Elige cada parámetro usando exclusivamente los otros folds."""
    if not np.isfinite([r, c_plan]).all() or r <= 0 or c_plan <= 0:
        raise ValueError('Los costes deben ser positivos y finitos.')
    salida, parametros = {}, {}
    for estrategia, opciones in cache.items():
        folds = sorted({m['fold'] for m in opciones[0][1]})
        registros, elegidos = [], {}
        for fold in folds:
            costes = [coste_por_vuelo([m for m in filas if m['fold'] != fold], r)
                      for _, filas in opciones]
            indice = int(np.argmin(costes))
            valor, filas = opciones[indice]
            if valor is not None:
                elegidos[str(fold)] = int(valor) if estrategia == 'calendario' else valor
            registros.extend(dict(m, coste=c_plan * (r if m['fallo'] else 1))
                             for m in filas if m['fold'] == fold)
        registros.sort(key=lambda m: m['unit'])
        parametros[estrategia] = elegidos
        salida[estrategia] = registros
    resumen = {}
    for estrategia, registros in salida.items():
        coste = coste_por_vuelo(registros, r, c_plan)
        resumen[estrategia] = {
            'coste_por_vuelo_normalizado': coste / c_plan,
            'euros_por_1000_vuelos': 1000 * coste,
            'tasa_fallos': float(np.mean([m['fallo'] for m in registros])),
            'vuelos_tirados_medios': float(np.mean([m['vuelos_tirados'] for m in registros])),
            'ahorro_pct': {base: 100 * (1 - coste / coste_por_vuelo(salida[base], r, c_plan))
                           for base in ('correctivo', 'calendario')}}
    return {'r': float(r), 'parametros': parametros, 'resumen': resumen, 'motores': salida}


def umbral_cruzado(cache_origen, cache_destino, r, evaluado):
    """Comprobación sin fuga indirecta: τ se elige con OTRO conjunto de motores.

    Las predicciones de un fold salen de modelos que vieron los demás folds, así
    que elegir τ con ellas deja pasar información indirecta del fold evaluado. Los
    modelos de un subconjunto nunca vieron motores del otro: si el ahorro apenas
    cambia al elegir τ allí, esa fuga no mueve el resultado. El calendario se
    mantiene como en ``evaluado`` (sus edades solo usan vidas de otros folds).
    """
    costes = [coste_por_vuelo(filas, r) for _, filas in cache_origen['predictivo']]
    tau, _ = cache_origen['predictivo'][int(np.argmin(costes))]
    filas = dict(cache_destino['predictivo'])[tau]
    coste = coste_por_vuelo(filas, r)
    return {'tau': tau, 'tasa_fallos': float(np.mean([m['fallo'] for m in filas])),
            'ahorro_pct': {base: 100 * (1 - coste / coste_por_vuelo(evaluado['motores'][base], r))
                           for base in ('correctivo', 'calendario')}}


def bootstrap_ahorro(registros, referencia, n_boot=10_000, seed=42):
    """IC95 emparejado del ahorro de flota, con políticas ya seleccionadas."""
    if [m['unit'] for m in registros] != [m['unit'] for m in referencia]:
        raise ValueError('Los motores deben estar emparejados.')
    if not registros or n_boot < 1:
        raise ValueError('Se necesitan motores y remuestreos.')
    a = np.array([[m['coste'], m['vuelos']] for m in registros])
    b = np.array([[m['coste'], m['vuelos']] for m in referencia])
    rng = np.random.default_rng(seed)
    ahorro = np.empty(n_boot)
    for i in range(n_boot):
        indices = rng.integers(0, len(a), len(a))
        ca, va = a[indices].sum(axis=0)
        cb, vb = b[indices].sum(axis=0)
        ahorro[i] = 100 * (1 - (ca / va) / (cb / vb))
    lo, hi = np.quantile(ahorro, [.025, .975])
    return {'lo': float(lo), 'hi': float(hi)}
