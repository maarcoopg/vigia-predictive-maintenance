"""Ejemplos manuales y aislamiento de la selección económica."""
import json

import numpy as np
import pandas as pd
import pytest

from vigia.costs import (preparar, simular_motor, candidatos, evaluar,
                         coste_por_vuelo, bootstrap_ahorro)
from vigia.run_costs import encode, cruces


def motor(vida=40, unit=1, fold=0, aviso=20):
    ciclos = np.arange(1, vida + 1)
    return pd.DataFrame({'unit': unit, 'cycle': ciclos, 'fold': fold,
                         'rul_uncapped': vida - ciclos, 'alert': (ciclos == aviso).astype(int),
                         **{f'risk_{d}': np.where(ciclos >= aviso, .8, .1) for d in (15, 30, 50)}})


@pytest.mark.parametrize('estrategia,opciones,vuelos,fallo,disparo,tirados', [
    ('correctivo', {}, 40, True, None, 0),
    ('oraculo', {}, 40, False, None, 0),
    ('calendario', {'edad': 30}, 30, False, None, 10),
    ('calendario', {'edad': 40}, 40, False, None, 0),
    ('calendario', {'edad': 45}, 40, True, None, 0),
    ('predictivo', {'d': 15}, 35, False, 20, 5),
    ('predictivo', {'d': 30}, 40, True, 20, 0),
    ('predictivo', {'d': 15, 'tau': .9}, 40, True, None, 0),
    ('anomalias', {'d': 15}, 35, False, 20, 5),
    ('anomalias', {'d': 30}, 40, True, 20, 0),
])
def test_estrategias(estrategia, opciones, vuelos, fallo, disparo, tirados):
    resultado = simular_motor(motor(), estrategia, **opciones)
    assert (resultado['vuelos'], resultado['fallo'], resultado['disparo'], resultado['vuelos_tirados']) == (vuelos, fallo, disparo, tirados)
    assert resultado['retirada'] == vuelos
    assert coste_por_vuelo([resultado], r=5, c_plan=100) == (500 if fallo else 100) / vuelos


@pytest.mark.parametrize('estrategia', ['predictivo', 'anomalias'])
def test_borde_y_sin_aviso(estrategia):
    resultado = simular_motor(motor(aviso=25), estrategia, d=15)
    assert resultado['vuelos'] == 40
    assert resultado['fallo'] is False
    assert resultado['vuelos_tirados'] == 0
    resultado = simular_motor(motor(aviso=100), estrategia, d=15)
    assert resultado['fallo'] is True
    assert resultado['disparo'] is None


def test_primer_aviso_y_cociente_de_sumas():
    m = motor()
    m.loc[m.cycle == 2, 'risk_15'] = .8
    a = simular_motor(m.sample(frac=1, random_state=1), 'predictivo', d=15)
    b = simular_motor(motor(unit=2), 'correctivo')
    assert a['disparo'] == 2
    assert coste_por_vuelo([a, b], 5, 100) == 600 / 57
    assert coste_por_vuelo([a, b], 5, 100) != (100 / 17 + 500 / 40) / 2


def flota():
    return pd.concat([motor(40, 1, 0, 20), motor(60, 2, 1, 25),
                      motor(50, 3, 1, 30)], ignore_index=True)


def test_seleccion_excluye_fold_propio():
    datos = flota()
    opciones = dict(edades=[20, 40, 55], umbrales=[.1, .5, .9])
    original = evaluar(candidatos(datos, 15, **opciones), 5)
    # Cambia por completo vida y riesgos del fold reservado.
    cambio = pd.concat([motor(100, 1, 0, 1), datos[datos.fold != 0]], ignore_index=True)
    nuevo = evaluar(candidatos(cambio, 15, **opciones), 5)
    for estrategia in ('calendario', 'predictivo'):
        assert original['parametros'][estrategia]['0'] == nuevo['parametros'][estrategia]['0']
    # En los otros folds, N=40: dos intervenciones / 80 vuelos.
    assert original['parametros']['calendario']['0'] == 40
    # τ=.5: retiradas 40 y 45; τ=.1 desperdicia vida y τ=.9 no avisa.
    assert original['parametros']['predictivo']['0'] == .5


def test_determinismo_y_escala():
    datos = flota()
    opciones = dict(edades=[20, 40, 55], umbrales=[.1, .5, .9])
    a = evaluar(candidatos(datos, 15, **opciones), 5, 100)
    b = evaluar(candidatos(datos.sample(frac=1, random_state=4), 15, **opciones), 5, 200)
    assert a['parametros'] == b['parametros']
    for estrategia in a['resumen']:
        assert b['resumen'][estrategia]['euros_por_1000_vuelos'] == 2 * a['resumen'][estrategia]['euros_por_1000_vuelos']
    filas, ref = a['motores']['predictivo'], a['motores']['correctivo']
    assert bootstrap_ahorro(filas, ref, 100) == bootstrap_ahorro(filas, ref, 100)
    assert bootstrap_ahorro(ref, ref, 100) == {'lo': 0., 'hi': 0.}
    assert encode(a) == encode(evaluar(candidatos(datos, 15, **opciones), 5, 100))
    assert json.loads(encode(a))['r'] == 5
    with pytest.raises(ValueError):
        encode({'x': float('nan')})


def test_validacion():
    s = flota().drop(columns='alert')
    a = flota()[['unit', 'cycle', 'fold', 'alert']]
    assert len(preparar(s, a)) == len(s)
    with pytest.raises(ValueError):
        preparar(s, a.iloc[1:])
    incorrecto = s.copy()
    incorrecto.loc[0, 'rul_uncapped'] = 1
    with pytest.raises(ValueError):
        preparar(incorrecto, a)
    incorrecto = a.copy()
    incorrecto.loc[0, 'fold'] = 2
    with pytest.raises(ValueError):
        preparar(s, incorrecto)


def test_cruce_no_monotono():
    rejilla = [{'r': r, 'resumen': {'predictivo': {'ahorro_pct': {'calendario': a}}}}
               for r, a in [(2, -1), (3, 1), (4, -1), (5, 2)]]
    assert cruces(rejilla, 'calendario') == {'primero': 3, 'sostenido_hasta_100': 5}


def test_umbral_cruzado_usa_solo_el_origen():
    """τ sale del subconjunto de origen aunque el destino prefiriese otro."""
    from vigia.costs import umbral_cruzado
    m = lambda u, fallo, vuelos: {'unit': u, 'fold': 0, 'fallo': fallo, 'vuelos': vuelos}
    origen = {'predictivo': [(.1, [m(1, False, 90)]), (.5, [m(1, True, 100)])]}
    destino = {'predictivo': [(.1, [m(2, True, 100)]), (.5, [m(2, False, 99)])]}
    evaluado = {'motores': {'correctivo': [m(2, True, 100)], 'calendario': [m(2, False, 50)]}}
    x = umbral_cruzado(origen, destino, 2, evaluado)
    assert x['tau'] == .1 and x['tasa_fallos'] == 1.0
    assert x['ahorro_pct']['correctivo'] == 0
