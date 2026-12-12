"""Genera el informe económico y los datos compactos para la web."""
from __future__ import annotations

import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

from vigia.costs import (C_PLAN, R_DEFAULT, HORIZONTES, RATIOS, EDADES, UMBRALES,
                         preparar, candidatos, evaluar, bootstrap_ahorro, umbral_cruzado)
from vigia.data.load import REPO_ROOT


def encode(valor):
    """JSON compacto, determinista y sin valores no finitos."""
    return json.dumps(valor, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')


def es(x, nd=1):
    """Número en formato español: 2.000.000 y 44,5."""
    return f'{x:,.{nd}f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def cruces(rejilla, base):
    """Primer punto favorable y comienzo del tramo favorable hasta el final."""
    gana = [p['resumen']['predictivo']['ahorro_pct'][base] > 0 for p in rejilla]
    primero = next((p['r'] for p, ok in zip(rejilla, gana) if ok), None)
    sostenido = next((p['r'] for i, p in enumerate(rejilla) if all(gana[i:])), None)
    return {'primero': primero, 'sostenido_hasta_100': sostenido}


def generar(root=REPO_ROOT):
    """Lee solo predicciones existentes y escribe los resultados derivados."""
    config = {'c_plan': C_PLAN, 'r_default': R_DEFAULT, 'd': list(HORIZONTES),
              'ratios': RATIOS.tolist(), 'edades': EDADES.tolist(), 'umbrales': UMBRALES.tolist(),
              'n_boot': 10000, 'seed': 42}
    informe = {'config': config, 'subsets': {}}
    web = {'schema': 1, 'source': 'NASA C-MAPSS (datos simulados)',
           'config': config, 'subsets': {}}
    lineas = ['# Ahorro en mantenimiento', '',
        'Documento generado por `python -m vigia.run_costs`. No editar a mano.', '',
        '> Datos SIMULADOS de NASA C-MAPSS. El test oficial no se utiliza.', '',
        '## Qué se simula', '',
        'Cada motor funciona desde nuevo hasta su primera retirada o fallo. Un ciclo equivale a un vuelo. '
        'El fallo ocurre después del último ciclo L: retirar exactamente en L es seguro. '
        'Cada motor paga una sola intervención. El coste de la flota es la suma de costes dividida por '
        'la suma de vuelos usados, no la media de costes por vuelo de cada motor.', '',
        '- Correctivo: usar toda la vida y pagar el fallo.',
        '- Calendario: retirar a la edad N; si el motor no llega, pagar el fallo.',
        '- Predictivo: el primer riesgo a d ciclos que alcanza τ dispara una retirada d vuelos después. '
        'Si quedan menos de d vuelos, el aviso llega tarde y se paga el fallo.',
        '- Anomalías: la misma regla de espera, con el primer aviso del detector.',
        '- Oráculo: conoce el futuro, retira en L y paga una intervención planificada. Es una cota inferior.', '',
        f'Escenario por defecto: retirada planificada C_plan = {es(C_PLAN, 0)} € y fallo en servicio '
        f'{es(R_DEFAULT, 0)} veces más caro (C_fallo = {es(C_PLAN * R_DEFAULT, 0)} €), órdenes de magnitud publicados '
        'para un turbofán de pasillo único. Son supuestos ilustrativos, no datos de ninguna aerolínea. '
        f'El resultado depende sobre todo de r = C_fallo / C_plan: se exploran {len(RATIOS)} valores entre '
        f'{es(RATIOS[0])} y {es(RATIOS[-1], 0)} para d = {", ".join(map(str, HORIZONTES))} vuelos. '
        'd es el tiempo necesario para planificar la retirada; 30 vuelos son alrededor de una semana para un avión '
        'que vuela 4-6 veces al día.', '',
        '> **Por qué no se dan euros por vuelo.** Los motores simulados fallan tras unos 200 vuelos; uno real dura '
        'más de 10.000. Dividir el coste de una retirada entre la vida simulada daría un coste por vuelo unas 50 veces '
        'mayor que el real. Por eso se comparan las estrategias en porcentaje. Aun así, los porcentajes son de esta '
        'simulación y no se trasladan tal cual a motores reales: con vidas 50 veces más largas y la misma antelación '
        'de 30 vuelos, el aviso sería proporcionalmente mucho más holgado y el reparto de costes, distinto.', '',
        '## Cómo se eligen las decisiones', '',
        'Para cada fold y cada ratio se minimiza el coste por vuelo en los motores de los otros folds. '
        'Solo entonces se aplica N o τ a los motores del fold reservado. La rejilla fija de N va de '
        f'{EDADES[0]} a {EDADES[-1]} vuelos en pasos de {EDADES[1] - EDADES[0]}; τ va de {es(UMBRALES[0], 4)} a '
        f'{es(UMBRALES[-1], 2)} ({len(UMBRALES)} valores, más finos por debajo de 0,02). '
        'En empate se elige el menor valor. El calendario se ajusta igual para todos los plazos d. '
        'Ninguna vida ni resultado del fold reservado participa directamente en esa elección.', '',
        'Los IC95 usan 10.000 sorteos de motores con repetición, emparejados entre estrategias, '
        'con semilla 42. En cada sorteo se recalculan ambos cocientes de sumas y su ahorro porcentual. '
        'Son intervalos condicionados a las políticas elegidas: no se vuelven a entrenar modelos ni a '
        'seleccionar parámetros dentro del bootstrap.', '',
        '## Escenario por defecto', '',
        'Ahorro positivo significa gastar menos. «Coste relativo» es el coste por vuelo con el oráculo = 100. '
        'Los vuelos tirados son la vida no utilizada tras una retirada planificada, con cero para los fallos; '
        'la media incluye todos los motores.', '',
        '| Subconjunto | d | Estrategia | Coste relativo | Fallos % | Vuelos tirados medios | Ahorro correctivo % [IC95] | Ahorro calendario % [IC95] |',
        '|---|---:|---|---:|---:|---:|---|---|']
    parametros, puntos, caches, defectos = [], [], {}, {}
    (root / 'docs/img').mkdir(parents=True, exist_ok=True)
    for subset in ('FD001', 'FD004'):
        origen = root / 'data/interim'
        datos = preparar(pd.read_parquet(origen / f'oof_survival_{subset}.parquet'),
                         pd.read_parquet(origen / f'anomaly_{subset}.parquet'))
        informe['subsets'][subset], web['subsets'][subset] = {}, {}
        fig, ejes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
        for d in HORIZONTES:
            cache = candidatos(datos, d)
            caches[subset, d] = cache
            defecto = evaluar(cache, R_DEFAULT)
            for estrategia, resumen in defecto['resumen'].items():
                resumen['ic95_ahorro_pct'] = {base: bootstrap_ahorro(
                    defecto['motores'][estrategia], defecto['motores'][base])
                    for base in ('correctivo', 'calendario')}
                intervalos = []
                for base in ('correctivo', 'calendario'):
                    ic = resumen['ic95_ahorro_pct'][base]
                    intervalos.append(f"{es(resumen['ahorro_pct'][base])} [{es(ic['lo'])}; {es(ic['hi'])}]")
                relativo = 100 * resumen['euros_por_1000_vuelos'] / defecto['resumen']['oraculo']['euros_por_1000_vuelos']
                lineas.append(f"| {subset} | {d} | {estrategia} | {es(relativo, 0)} | "
                              f"{es(100 * resumen['tasa_fallos'])} | {es(resumen['vuelos_tirados_medios'])} | "
                              + ' | '.join(intervalos) + ' |')
            rejilla = []
            for r in RATIOS:
                punto = evaluar(cache, float(r), c_plan=1)
                punto.pop('motores')
                for resumen in punto['resumen'].values():
                    resumen.pop('euros_por_1000_vuelos')  # aquí los costes van en unidades de C_plan
                rejilla.append(punto)
            cruce = {base: cruces(rejilla, base) for base in ('correctivo', 'calendario')}
            defectos[subset, d] = defecto
            informe['subsets'][subset][str(d)] = {'defecto': defecto, 'rejilla': rejilla, 'cruces': cruce}
            web['subsets'][subset][str(d)] = [
                {'r': p['r'], 'parametros': p['parametros'], 'estrategias': {
                    e: {k: v for k, v in s.items() if k in ('coste_por_vuelo_normalizado',
                        'tasa_fallos', 'vuelos_tirados_medios')}
                    for e, s in p['resumen'].items()}} for p in rejilla]
            for fold, n in defecto['parametros']['calendario'].items():
                parametros.append(f"| {subset} | {d} | {fold} | {n} | {es(defecto['parametros']['predictivo'][fold], 4 if defecto['parametros']['predictivo'][fold] < .02 else 2)} |")
            for eje, base in zip(ejes, ('correctivo', 'calendario')):
                eje.plot(RATIOS, [p['resumen']['predictivo']['ahorro_pct'][base] for p in rejilla],
                         marker='.', label=f'd = {d}')
                c = cruce[base]
                formato = lambda x: 'ninguno' if x is None else es(x, 2)
                puntos.append(f"| {subset} | {d} | {base} | {formato(c['primero'])} | {formato(c['sostenido_hasta_100'])} |")
        for eje, base in zip(ejes, ('correctivo', 'calendario')):
            eje.set(xscale='log', xlabel='Ratio de coste fallo / planificado', title=f'Frente a {base}')
            eje.axhline(0, color='black', linewidth=.8)
            eje.grid(alpha=.25)
            eje.legend()
        ejes[0].set_ylabel('Ahorro predictivo (%)')
        fig.suptitle(f'{subset} · datos simulados')
        fig.tight_layout()
        fig.savefig(root / f'docs/img/ahorro_{subset}.png', dpi=150)
        plt.close(fig)
        print(f'{subset}: {datos.unit.nunique()} motores procesados')
    cruzado = ['', '## Comprobación sin fuga indirecta', '',
               'Al elegir τ con los otros folds se usan predicciones de modelos que sí vieron el fold evaluado al '
               'entrenarse: es una fuga indirecta. Para medir cuánto pesa, τ se elige con el otro subconjunto '
               '(sus modelos nunca vieron estos motores) y se aplica sin retocar. El calendario no cambia.', '',
               '| Subconjunto evaluado | d | τ elegido en | τ | Ahorro frente a correctivo %: por folds / cruzado | '
               'Ahorro frente a calendario %: por folds / cruzado | Fallos %: por folds / cruzado |',
               '|---|---:|---|---:|---|---|---|']
    informe['cruzado'] = {}
    for destino, origen in (('FD001', 'FD004'), ('FD004', 'FD001')):
        for d in HORIZONTES:
            x = umbral_cruzado(caches[origen, d], caches[destino, d], R_DEFAULT, defectos[destino, d])
            base = defectos[destino, d]['resumen']['predictivo']
            informe['cruzado'][f'{destino}_{d}'] = dict(x, origen=origen)
            cruzado.append(f"| {destino} | {d} | {origen} | {es(x['tau'], 4 if x['tau'] < .02 else 2)} | "
                           f"{es(base['ahorro_pct']['correctivo'])} / {es(x['ahorro_pct']['correctivo'])} | "
                           f"{es(base['ahorro_pct']['calendario'])} / {es(x['ahorro_pct']['calendario'])} | "
                           f"{es(100 * base['tasa_fallos'])} / {es(100 * x['tasa_fallos'])} |")
    lineas += cruzado
    lineas += ['', '## Parámetros elegidos por fold', '',
               '| Subconjunto | d | Fold | N | τ |', '|---|---:|---:|---:|---:|', *parametros, '',
               '## Punto de cruce', '',
               'Se muestran el primer ratio favorable observado y el inicio del tramo que sigue siendo '
               f'favorable hasta r = {es(RATIOS[-1], 0)}. No se interpola: la rejilla y la selección discreta pueden '
               'producir cambios de sentido. «Ninguno» significa que no aparece en la rejilla, '
               f'no que sea imposible fuera de ella. Si el primer punto es {es(RATIOS[0])}, el cruce podría estar por debajo.', '',
               f'| Subconjunto | d | Referencia | Primer r favorable | Favorable desde r hasta {es(RATIOS[-1], 0)} |',
               '|---|---:|---|---:|---:|', *puntos, '',
               '![Ahorro FD001](img/ahorro_FD001.png)', '', '![Ahorro FD004](img/ahorro_FD004.png)', '',
               '## Uso y limitaciones', '',
               'La exportación web contiene costes por vuelo en unidades de C_plan, fallos, vida desperdiciada '
               'y parámetros por fold para cada ratio. La vista puede elegir el r más cercano y multiplicar '
               f'por C_plan. El escenario por defecto (r = {es(R_DEFAULT, 0)}) se calcula aparte y no tiene por qué '
               'coincidir con una fila de la rejilla.', '',
               'En C-MAPSS el «fallo» es el final de la simulación (un umbral de degradación), no una rotura con '
               'daños. Falsos avisos y avisos tardíos no se cuentan por separado: se reflejan en los vuelos tirados '
               'y en la tasa de fallos.', '',
               'Es una simulación económica de una sola vida por motor, sin recambios sucesivos, disponibilidad '
               'de taller, descuento temporal, combustible, ingresos ni costes separados por falsas alarmas. '
               'El fallo y la intervención tienen costes constantes hipotéticos. No es una estimación '
               'de ahorro operativo garantizado ni una recomendación de seguridad.', '',
               'Las predicciones ya existentes son fuera de muestra, pero esta selección sobre sus folds '
               'no sustituye una validación anidada completa: los modelos que produjeron las predicciones '
               'de otros folds se entrenaron con motores del fold reservado (ver la comprobación cruzada). El detector ya se '
               'modificó tras observar validación. Los IC no incluyen esa incertidumbre ni la del ajuste '
               'de políticas. Todos los motores acaban fallando y no representan una flota operativa completa. '
               'El oráculo usa información futura únicamente como referencia ideal.', '']
    (root / 'reports').mkdir(exist_ok=True)
    (root / 'reports/costs.json').write_bytes(encode(informe))
    (root / 'web/public/data').mkdir(parents=True, exist_ok=True)
    (root / 'web/public/data/costs.json').write_bytes(encode(web))
    (root / 'docs/ahorro.md').write_text('\n'.join(lineas), encoding='utf-8')


if __name__ == '__main__':
    generar()
