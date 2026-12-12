/**
 * Vocabulario de la pantalla explicado sin jerga. Lo usan los botones «?» que acompañan a cada término.
 */
export const GLOSARIO = {
  ciclo: {
    titulo: 'Ciclo',
    texto: 'Un vuelo completo: arranque, despegue, crucero y aterrizaje. La edad y la vida de cada motor se cuentan en ciclos.',
  },
  vida: {
    titulo: 'Vida restante',
    texto: 'Cuántos vuelos estima el modelo que aguantará el motor antes de fallar. Por encima de 120 solo sabe decir «mucha»: un motor sano no da pistas para afinar más.',
  },
  intervalo: {
    titulo: 'Intervalo del 10 al 90 %',
    texto: 'El margen de duda de la estimación. En 8 de cada 10 casos la vida real cae entre esos dos valores. Cuanto más estrecho, más seguro está el modelo.',
  },
  sigma: {
    titulo: 'σ, desviación',
    texto: 'Mide cuánto se aparta un sensor de su valor habitual en un motor sano, en múltiplos de su variación normal. Por debajo de 3 σ se considera normal; desde 3 σ la zona se marca en ámbar y desde 4,5 σ, en rojo.',
  },
  anomalia: {
    titulo: 'Anomalía',
    texto: 'Un detector aparte compara todos los sensores con los de motores recién estrenados. Si se alejan durante 5 vuelos seguidos, avisa. No dice cuánto queda ni qué pieza falla: dice que algo ha cambiado.',
  },
  riesgo: {
    titulo: 'Probabilidad de fallo en 30 ciclos',
    texto: 'De cada 100 motores en esta misma situación, cuántos fallarían en los próximos 30 vuelos. Está comprobado con motores que el modelo no vio: cuando dice un 80 %, fallan alrededor del 80 %.',
  },
  replay: {
    titulo: 'Replay',
    texto: 'Las series ya existen: la web las reproduce en acelerado, un vuelo por segundo o más rápido, como si llegaran en directo. En cada momento el modelo solo conoce lo ocurrido hasta ese vuelo.',
  },
  reloj: {
    titulo: 'Reloj de la flota',
    texto: 'Las 12 máquinas avanzan a la vez, un vuelo por cada paso del reloj. Pero cada una se incorporó en un momento distinto de su vida, unas casi nuevas y otras cerca del fallo, como en una planta real. Por eso el vuelo de cada motor no coincide con el reloj: en la ficha se ven los dos.',
  },
  estado: {
    titulo: 'Estado de cada motor',
    texto: 'Prioridad alta: la estimación baja de 30 vuelos. Vigilancia: baja de 60 o el detector ha visto una anomalía sostenida. Normal: ninguna de las dos.',
  },
  cociente: {
    titulo: 'Cociente de costes',
    texto: 'Cuántas veces cuesta más un fallo en servicio que una retirada planificada del mismo motor. El fallo suma la avería mayor, el avión parado sin aviso, los vuelos cancelados y la logística de urgencia. En aviación ronda 2; en una planta, donde una avería para la línea entera, puede ser 5 o mucho más.',
  },
  antelacion: {
    titulo: 'Antelación',
    texto: 'Los vuelos que hacen falta entre el aviso y la retirada para organizarla: motor de repuesto, taller y hueco en la programación. Si el aviso llega con menos margen, el motor falla antes y se paga el fallo.',
  },
  oraculo: {
    titulo: 'Oráculo',
    texto: 'Una estrategia imposible que conoce el futuro: retira cada motor justo en su último vuelo seguro. No sirve para usarla, sino como referencia: marca el mínimo que se podría gastar.',
  },
} as const;
export type Termino = keyof typeof GLOSARIO;
