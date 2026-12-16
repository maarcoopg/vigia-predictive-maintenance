import type {ReactNode} from 'react';
import type {Conjunto, Estrategia} from '../lib/ahorro';
import type {ClaseEvento, Estado, Prioridad} from '../lib/estado';
import type {Zona} from '../motor/perfil';

type N = ReactNode;
/** Textos en español. Mandan sobre la forma del diccionario: en.tsx tiene que tener las mismas claves o no compila. */
export const es = {
  comun: {
    cargando: 'Cargando las series de los motores',
    falloTitulo: 'No se han podido cargar los datos', falloTexto: 'Comprueba la conexión y vuelve a intentarlo.', reintentar: 'Reintentar',
    saltar: 'Ir al contenido',
    perdidaTitulo: 'Esta página no existe', perdidaTexto: 'La dirección no corresponde a ninguna máquina ni sección.', verPlanta: 'Ver la planta',
    mostrarReal: 'Mostrar la vida real',
    /** Nombre accesible del botón de idioma, escrito en el idioma al que lleva. */
    otroIdioma: 'EN, read this page in English',
  },
  titulos: {alarmas: 'Alarmas', como: 'Cómo funciona', ahorro: 'Ahorro', perdida: 'Página no encontrada'},
  nav: {
    secciones: 'Secciones', planta: 'Planta', alarmas: 'Alarmas', ahorro: 'Ahorro', como: 'Cómo funciona', comoCorto: 'Método',
    sinReconocer: ', sin reconocer: ',
  },
  zona: {
    fan: {largo: 'Fan', corto: 'Fan'},
    bypass: {largo: 'Conducto de derivación', corto: 'Derivación'},
    lpc: {largo: 'Compresor de baja presión', corto: 'Compresor baja'},
    hpc: {largo: 'Compresor de alta presión', corto: 'Compresor alta'},
    comb: {largo: 'Cámara de combustión', corto: 'Combustión'},
    hpt: {largo: 'Turbina de alta presión', corto: 'Turbina alta'},
    lpt: {largo: 'Turbina de baja presión', corto: 'Turbina baja'},
  } satisfies Record<Zona, {largo: string; corto: string}>,
  nivel: {0: 'dentro de lo normal', 1: 'sensores desviados', 2: 'sensores muy desviados'},
  estado: {alta: 'Prioridad alta', vigilancia: 'Vigilancia', normal: 'Normal', fin: 'Serie terminada'} satisfies Record<Estado, string>,
  prioridad: {alta: 'Alta', media: 'Media', baja: 'Baja', fin: 'Fin'} satisfies Record<Prioridad, string>,
  evento: {
    anomalia: {texto: 'Anomalía sostenida', detalle: 'La puntuación supera el umbral durante 5 ciclos seguidos'},
    rul60: {texto: 'Vida restante por debajo de 60 ciclos', detalle: 'Estimación central del modelo, 3 ciclos seguidos'},
    rul30: {texto: 'Vida restante por debajo de 30 ciclos', detalle: 'Estimación central del modelo, 3 ciclos seguidos'},
    zona: {texto: 'Sensores desviados', detalle: 'Más de 3 σ durante 5 ciclos seguidos'},
    fin: {texto: 'Fin de la serie', detalle: 'El motor simulado llega al fallo en este ciclo'},
  } satisfies Record<ClaseEvento, {texto: string; detalle: string}>,

  /** Traducciones a lenguaje llano de los números grandes de la pantalla. */
  frases: {
    vidaMucha: 'Le queda mucha vida: más de 120 vuelos. Con tanto margen el modelo no afina más.',
    vida: (p50: string, p10: string, p90: string) => `Unos ${p50} vuelos más antes de fallar. En 8 de cada 10 casos como este, la vida real cae entre ${p10} y ${p90}.`,
    riesgoNulo: 'Prácticamente ningún motor en esta situación fallaría en los próximos 30 vuelos.',
    riesgoTotal: 'Casi todos los motores en esta situación fallarían en los próximos 30 vuelos.',
    riesgo: (n: number) => `De cada 100 motores en esta situación, ${n === 1 ? 'uno fallaría' : `unos ${n} fallarían`} en los próximos 30 vuelos.`,
    desviacion: {
      0: 'Sus sensores se mueven dentro de lo habitual en un motor sano.',
      1: 'Algún sensor se sale de lo habitual: conviene vigilar esta zona.',
      2: 'Algún sensor está muy lejos de lo habitual: es la zona que más ha cambiado.',
    },
  },

  /** Vocabulario de la pantalla explicado sin jerga. Lo usan los botones «?» que acompañan a cada término. */
  glosario: {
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
  },
  ayuda: (titulo: string) => `Qué significa: ${titulo}`,

  guia: {
    titulo: 'Cómo leer esta pantalla', cerrar: 'Cerrar la guía',
    color: <><b>El color avisa.</b> Gris es normal; ámbar, sensores que se apartan de lo habitual; rojo, muy apartados.</>,
    zona: <><b>Pulsa una zona del motor</b> o su rótulo de abajo para ver sus sensores. «Separar módulos» abre el motor.</>,
    ficha: <><b>Abre la ficha de una máquina</b> y activa «Mostrar la vida real» para comprobar si el modelo acertó.</>,
    como: 'Cómo funciona por dentro', entendido: 'Entendido',
  },

  panel: {
    titulo: (zona: string) => `Sensores: ${zona}`, cerrar: 'Cerrar los sensores de la zona',
    sinSensores: 'En esta máquina los sensores de la zona no varían y se han descartado.',
    nota: 'Cada gráfica es un sensor: 0 es su valor habitual en esta condición de vuelo. La cifra de la zona es la de su sensor más desviado, suavizada con los últimos 5 vuelos. Señala dónde mirar, no identifica una pieza averiada.',
  },

  grafica: {
    ciclo: (c: number) => `Ciclo ${c}`,
    rango: (lo: string, hi: string) => `${lo} a ${hi}`,
  },

  barra: {
    control: 'Control del replay', aviso: 'Replay de datos simulados por la NASA',
    pausar: 'Pausar el replay', reproducir: 'Reproducir el replay', reiniciar: 'Volver al inicio del replay',
    posicion: 'Posición del replay, en ciclos', valor: (t: number, max: number) => `${t} de ${max} ciclos`,
    motor: (nombre: string, ciclo: number, t: number): N => <><b>{nombre} · vuelo {ciclo}</b> reloj de la flota +{t}</>,
    flota: (t: number, max: number): N => <><b>+{t}</b> de {max} vuelos del reloj de la flota</>,
    velocidad: 'Velocidad del replay', porSegundo: (v: number) => `${v} ${v === 1 ? 'ciclo' : 'ciclos'} por segundo`,
    porSegundoLeido: (v: number) => `, ${v} ciclos por segundo`,
  },
  pie: 'Datos: NASA C-MAPSS, simulación de motores turbofán llevados hasta el fallo (Saxena y Goebel, 2008). Ninguna lectura procede de un motor en servicio y ninguna conclusión vale como criterio de mantenimiento.',

  escenario: {
    motor: 'Motor en corte', seccion: 'Sección del motor por zonas', preparando: 'Preparando el motor',
    montar: 'Volver a montar', separar: 'Separar módulos', desviacion: 'Desviación de los sensores por zona', zonas: 'Zonas del motor',
  },

  planta: {
    antetitulo: 'Simulación de la NASA · replay acelerado',
    titulo: '¿Cuándo fallará cada motor, y con cuánta seguridad?',
    entrada: (n: number) => `${n} motores de avión, desde su primer vuelo hasta la avería. En cada ciclo (un vuelo) el modelo estima cuánto le queda a cada uno y con qué margen.`,
    enPantalla: (nombre: string, fin: boolean): N => <>En pantalla, <b>{nombre}</b>: {fin ? 'última serie de la flota en terminar' : 'la más urgente de la flota'}</>,
    resta: 'ciclos de vida restante',
    mucha: 'Mucha vida por delante: el modelo no afina por encima de 120.',
    margen: (lo: string, hi: string) => `En 8 de cada 10 casos como este, la vida real queda entre ${lo} y ${hi} vuelos.`,
    abrir: (nombre: string) => `Abrir ficha de ${nombre}`,
    flota: 'Estado de la flota',
    resumen: (alta: number, vigilancia: number, normal: number, fin: number) =>
      `${alta} en prioridad alta, ${vigilancia} en vigilancia, ${normal} en estado normal y ${fin} con la serie terminada. Pulsa una fila para abrir su ficha.`,
    ordenar: 'Ordenar por', orden: {urgencia: 'Urgencia', nombre: 'Máquina', vida: 'Vida restante'},
    cabeza: {estado: 'Estado', maquina: 'Máquina', desviacion: 'Desviación por zona', vida: 'Vida restante'},
    nota: (techo: number, conjuntos: string[]) => `Cómo leer cada fila: la barra es el margen de duda del modelo (en 8 de cada 10 casos la vida real cae dentro) y la raya gruesa, su estimación. El dibujo del motor se tiñe por zonas cuando sus sensores se apartan de lo normal. Por encima de ${techo} ciclos el modelo no distingue un motor de otro. Las máquinas salen de los conjuntos ${conjuntos.join(' y ')} y se eligieron por regla, incluidas las que el modelo predice peor.`,
    ciclo: (c: number) => `ciclo ${c}`, falloEn: (c: number) => `fallo en el ciclo ${c}`,
    entre: (lo: string, hi: string) => `entre ${lo} y ${hi}`,
    /** En la fila de la flota hay muy poco ancho. */
    entreCorto: (lo: string, hi: string) => `entre ${lo} y ${hi}`,
  },

  maquina: {
    volver: 'Planta', anterior: (n: string) => `Máquina anterior, ${n}`, siguiente: (n: string) => `Máquina siguiente, ${n}`,
    serie: (unidad: number, conjunto: string, ciclo: number) => `Motor ${unidad} del conjunto ${conjunto} · ciclo ${ciclo}`,
    cierre: (life: number) => `El motor simulado ha llegado al fallo en el ciclo ${life}. La serie termina aquí.`,
    resta: 'ciclos de vida restante', puesto: (p: number, n: number) => ` · puesto ${p} de ${n} en urgencia`,
    enRealidad: 'Le quedan en realidad',
    estimacion: 'Estimación', vidaReal: 'Vida real', intervalo: 'Intervalo', puntuacion: 'Puntuación',
    vidaTitulo: 'Vida restante estimada',
    vidaResumen: 'Cuántos vuelos le quedan, según el modelo, en cada momento de la vida del motor. La franja es el margen de duda.',
    leyendaCentral: 'Estimación central', leyendaIntervalo: 'Intervalo del 10 al 90 %',
    graficaVida: 'Vida restante estimada en ciclos', entra: (v: number) => `Entra en el replay, vuelo ${v}`,
    ejeX: 'Ciclos de vuelo de la máquina', ejeXLog: 'Ciclos de vuelo de la máquina. Escala vertical logarítmica',
    acierta: '¿Acierta el modelo?',
    sobreTecho: (quedan: string, techo: number) => `Quedan ${quedan} y el modelo no responde más de ${techo}, así que aquí no se puede medir su error exacto.`,
    techoBien: 'Dice que queda mucha vida, y es cierto.', techoPronto: (p50: string) => `Estima ${p50}: avisa antes de lo necesario.`,
    errorMinimo: 'La estimación queda a menos de 1 ciclo de la vida real.',
    errorCerca: (ciclos: string) => `La estimación queda a ${ciclos} de la vida real.`,
    errorTarde: (ciclos: string) => `La estimación se pasa por ${ciclos}. Es el error que más importa: avisa más tarde de lo debido.`,
    errorPronto: (ciclos: string) => `La estimación se queda corta por ${ciclos}. Avisa antes de lo necesario.`,
    dentro: 'La vida real cae dentro del intervalo.', fuera: 'La vida real queda fuera del intervalo.',
    leerla: 'Cómo leerla',
    leer1: 'La línea azul baja a medida que el motor se desgasta. En cada vuelo el modelo solo sabe lo ocurrido hasta entonces, y nunca vio este motor al entrenarse.',
    leer2: (techo: number) => `Con mucha vida por delante el modelo se queda en ${techo}: un motor sano no da pistas para afinar más. Activa «Mostrar la vida real» para comprobar si acierta.`,
    tabla: 'Ver los últimos ciclos en una tabla', col: {ciclo: 'Ciclo', bajo: 'Bajo (10 %)', alto: 'Alto (90 %)', anomalia: 'Anomalía'},
    anomaliaTitulo: 'Puntuación de anomalía',
    anomaliaResumen: 'Cuánto se parece el motor a uno recién estrenado. Si la línea cruza la raya del umbral y se queda encima, salta el aviso.',
    umbral: (u: string) => `Umbral ${u}`, alerta: (c: number) => `Alerta, ciclo ${c}`,
    alertaDesde: (c: number) => `Alerta activa desde el ciclo ${c}`, sinAlerta: 'Sin alerta',
    conAlertaTexto: 'Los sensores llevan al menos 5 vuelos seguidos lejos de los de un motor nuevo: algo ha cambiado y conviene revisarlo.',
    sinAlertaTexto: 'Los sensores siguen pareciéndose a los de un motor nuevo, o solo se han alejado en picos sueltos.',
    alertaNota: 'Avisa cuando la puntuación supera el umbral durante 5 vuelos seguidos. No dice cuánto queda: para eso está la estimación de vida.',
    salto: (ciclos: string): N => <>Saltó con <b>{ciclos}</b> de vida real por delante.</>,
    sensoresTitulo: 'Sensores por zona',
    sensoresResumen: 'Cada gráfica es un sensor, en la misma escala: 0 es su valor habitual y cuanto más se aleja la línea, más raro es lo que mide. La cifra de cada zona es su sensor más desviado',
    riesgoTitulo: 'Probabilidad de fallo en 30 ciclos', riesgoLeido: (p: string) => `Probabilidad de fallo en los próximos 30 ciclos: ${p}`,
    riesgoOtros: (p15: string, p50: string) => `En 15 ciclos, ${p15}. En 50 ciclos, ${p50}.`,
  },

  alarmas: {
    titulo: 'Registro de alarmas',
    resumen: (n: number, t: number, ayuda: N): N => <>Cada vez que un motor cruza un límite queda anotado aquí: {n} avisos hasta el ciclo {t} del replay, y la lista crece a medida que avanza. Alta: quedan 30 vuelos o menos. Media: menos de 60, o anomalía sostenida{ayuda}. Baja: una zona con sensores desviados.</>,
    filtrar: 'Filtrar por prioridad', filtro: {todas: 'Todas', alta: 'Alta', media: 'Media', baja: 'Baja', fin: 'Fin de serie'},
    maquina: 'Máquina', todasMaquinas: 'Todas',
    reconocerVarias: (n: number) => `Reconocer ${n || ''} pendientes`,
    vacio: 'Todavía no hay avisos de este tipo. Deja correr el replay o cambia el filtro.',
    alIniciar: 'Al iniciar', ciclo: (c: number) => `ciclo ${c}`, quedaban: (ciclos: string): N => <>quedaban <b>{ciclos}</b></>,
    reconocer: 'Reconocer', reconocerUna: (texto: string, nombre: string) => `Reconocer: ${texto}, ${nombre}`, reconocida: 'Reconocida',
    nota: '«Reconocer» equivale a decir «visto»: quita el aviso de la cuenta de pendientes. Con «Mostrar la vida real» se ve cuántos vuelos le quedaban de verdad al motor cuando saltó cada aviso. Los avisos de zona señalan sensores desviados, no una pieza averiada; los que ya estaban activos al arrancar el replay figuran como «Al iniciar».',
  },

  ahorro: {
    antetitulo: 'Ahorro', titulo: 'Cuánto ahorra el mantenimiento predictivo',
    fallo: 'No se han podido cargar los costes.', cargando: 'Cargando la comparación de costes',
    nombre: {correctivo: 'Volar hasta el fallo', calendario: 'Calendario', anomalias: 'Anomalías', predictivo: 'Predictivo', oraculo: 'Oráculo'} satisfies Record<Estrategia, string>,
    explica: {
      correctivo: {
        titulo: 'Correctivo', para: 'Volar hasta el fallo.',
        texto: 'No se toca el motor hasta que falla en servicio. Se aprovecha toda su vida, pero cada motor acaba en avería: es la referencia más cara.',
      },
      calendario: {
        titulo: 'Calendario', para: 'Retirar a una edad fija.',
        texto: 'Todos los motores se retiran al cumplir el mismo número de vuelos, elegido para gastar lo mínimo. Unos se retiran con mucha vida por delante y otros fallan antes de llegar.',
      },
      predictivo: {
        titulo: 'Predictivo', para: 'Retirar cuando el riesgo lo pide.',
        texto: 'La red neuronal vigila el riesgo de fallo de cada motor. Cuando pasa de un umbral, se programa la retirada con la antelación elegida. Si el aviso llega tarde, se paga el fallo.',
      },
      anomalias: {
        titulo: 'Anomalías', para: 'Retirar al primer aviso del detector.',
        texto: 'La misma regla, pero con el detector de anomalías, que sabe que algo ha cambiado y no cuánto queda. Unas veces avisa pronto y tira vida; otras, tarde.',
      },
      oraculo: {
        titulo: 'Oráculo', para: 'Imposible: sabe el futuro.',
        texto: 'Retira cada motor justo en su último vuelo seguro: ni un fallo ni un vuelo tirado. Ninguna estrategia real puede gastar menos; es el techo del ahorro.',
      },
    } satisfies Record<Estrategia, {titulo: string; para: string; texto: string}>,
    plazo: (d: number): string => (d <= 15 ? '≈ 3 días' : d <= 30 ? '≈ 1 semana' : '≈ 10-12 días'),
    conjunto: {FD004: 'difícil, 249 motores', FD001: 'sencillo, 100 motores'} satisfies Record<Conjunto, string>,
    escenario: (conjunto: string, d: number, r: string) => `Ahorro · ${conjunto}, ${d} vuelos de antelación, fallo ${r} veces más caro`,
    menos: 'menos', mas: 'más',
    titular: (fallo: N, masFallo: string, calendario: N, masCalendario: string): N => <>El predictivo gasta <em>un {fallo}&nbsp;% {masFallo}</em> que volar hasta el fallo y <em>un {calendario}&nbsp;% {masCalendario}</em> que revisar por calendario</>,
    frase: (fallo: string, masFallo: string, calendario: string, masCalendario: string) => `El predictivo gasta un ${fallo} % ${masFallo} que volar hasta el fallo y un ${calendario} % ${masCalendario} que revisar por calendario.`,
    fallos: (predictivo: string, calendario: string, correctivo: string): N => <>Fallos en servicio: <b>{predictivo}</b> de los motores con el predictivo, frente al <b>{calendario}</b> con calendario y el {correctivo} volando hasta el fallo.</>,
    aviso: 'Los costes son supuestos ilustrativos basados en órdenes de magnitud publicados del sector, no datos de ninguna aerolínea ni empresa; los motores son simulados (NASA C-MAPSS) y el resultado depende sobre todo del cociente entre el coste de un fallo y el de una retirada planificada.',
    supuestos: 'Supuestos',
    cuesta: (r: string): N => <>Un fallo cuesta <b>{r}</b> veces una retirada planificada</>,
    veces: (r: string) => `${r} veces`, avion: 'Avión ≈ 2', planta: 'Planta ≈ 5',
    euros: (plan: string, fallo: string) => `Retirada planificada ≈ ${plan}, fallo ≈ ${fallo}`,
    antelacion: 'Antelación para organizar la retirada', vuelos: (n: number) => `${n} vuelos`, motores: 'Motores simulados',
    estrategias: 'Las cinco estrategias',
    estrategiasTexto: 'Cada motor simulado vuela desde nuevo hasta su primera retirada o su fallo, y paga una sola intervención: una retirada planificada o un fallo en servicio. Se compara lo que cuesta cada vuelo útil, así que retirar demasiado pronto también sale caro: se paga lo mismo por menos vuelos.',
    decide: 'El supuesto que lo decide todo',
    decide1: <>El <b>cociente</b> dice cuántas veces cuesta más un fallo en servicio que una retirada planificada. Si fallar fuera tan barato como planificar, daría igual esperar al fallo; cuanto más caro es fallar, más vale anticiparse. Para un motor de avión de pasillo único, una retirada planificada ronda los 2 M € y un fallo en servicio, unas dos veces más: de ahí el valor por defecto, 2. En una planta, donde una avería puede parar la línea entera, el cociente suele ser mayor.</>,
    decide2: <>La <b>antelación</b> es el margen que hace falta para organizar la retirada: 30 vuelos son alrededor de una semana para un avión que vuela de 4 a 6 veces al día. Cuanto más margen se pide, antes tiene que avisar el modelo y más vida se tira. El umbral de aviso y la edad del calendario se eligen para cada supuesto con unos motores y se comprueban con otros distintos.</>,
    limite1: 'No se muestran euros por vuelo: los motores simulados fallan tras unos 200 vuelos y uno real dura más de 10.000, así que esa cifra saldría unas 50 veces más alta de lo real. Los porcentajes no dependen de esa escala.',
    limite2: <>Los motores son <b>simulados</b> y los costes, supuestos. Sirve para comparar estrategias, no para presupuestar una flota.</>,
    comoSeCalcula: 'Cómo se calculan las predicciones',
    coste: (ayuda: N): N => <><b>Coste de cada vuelo útil</b>, con el oráculo{ayuda} = 100. Menos es mejor.</>,
    oraculoNota: 'imposible: sabe el futuro, es el techo', fallan: (p: string) => `fallan ${p}`,
    planificadas: 'Retiradas planificadas', enServicio: 'Fallos en servicio',
    frenteFallo: 'Ahorro frente a volar hasta el fallo', frenteCalendario: 'Ahorro frente a calendario',
    tabla: {
      titulo: 'Comparación de estrategias en el escenario elegido', estrategia: 'Estrategia', coste: 'Coste relativo, oráculo = 100',
      fallan: 'Motores que fallan en servicio', tirados: 'Vuelos tirados de media', oraculo: ' (imposible, es el techo)',
    },
    curva: {
      correctivo: 'Frente a volar hasta el fallo', calendario: 'Frente a calendario',
      pie: <><b>Ahorro del predictivo según el cociente.</b> Por encima de 0, gasta menos.</>,
      gana: (lo: string, hi: string) => `Gana en todos los cocientes probados, de ${lo} a ${hi}.`, noSiempre: 'Hay cocientes en los que no compensa.',
      eje: 'Eje horizontal: cuántas veces cuesta más un fallo (escala logarítmica)',
      tabla: 'Ahorro del predictivo según el cociente de costes', cuesta: 'Un fallo cuesta (veces una retirada)',
    },
  },

  como: {
    antetitulo: 'Cómo funciona', titulo: 'Una pregunta: cuándo va a fallar este motor, y con cuánta seguridad',
    entrada: 'Vigía es una demostración de mantenimiento predictivo: en vez de revisar los motores por calendario, se lee lo que dicen sus sensores para anticipar el fallo y programar la parada a tiempo. Esta página explica de dónde salen los números, cómo se han comprobado y qué no se puede concluir de ellos.',
    datos: 'Los datos',
    datos1: <>Los motores no son reales: salen de <b>C-MAPSS</b>, un simulador de la NASA que hace funcionar motores turbofán de avión desde nuevos hasta que fallan. En cada <b>ciclo</b>, que equivale a un vuelo, se registran 21 sensores: temperaturas, presiones, velocidades de giro y caudales.</>,
    datos2: <>Se usan dos conjuntos: <b>FD001</b>, el sencillo (100 motores, una sola condición de vuelo), y <b>FD004</b>, el difícil (249 motores, seis condiciones de vuelo y dos formas distintas de fallar). La web reproduce en acelerado 12 de esos motores, elegidos por una regla fija que incluye también aquellos en los que el modelo se equivoca más.</>,
    piezas: 'Tres piezas',
    pieza: {
      red: {
        titulo: 'Red neuronal de supervivencia', para: 'Da la vida restante y el riesgo de fallo.',
        texto: 'Mira los últimos 30 vuelos de los sensores y, en lugar de un único número, calcula la probabilidad de que el motor falle en cada tramo del futuro. De esa curva salen la vida restante, su margen de duda (el intervalo del 10 al 90 %) y la probabilidad de fallo en 15, 30 y 50 vuelos.',
      },
      detector: {
        titulo: 'Detector de anomalías', para: 'Avisa cuando el motor deja de parecer nuevo.',
        texto: 'Funciona aparte: compara todos los sensores con los de motores recién estrenados y avisa si se alejan durante 5 vuelos seguidos, para que un pico suelto no dispare la alarma. No estima cuánto queda ni qué pieza falla.',
      },
      colores: {
        titulo: 'Colores por zona', para: 'Señala dónde mirar en el motor.',
        texto: 'Cada sensor pertenece a una zona del motor (fan, compresores, cámara de combustión, turbinas). La zona toma el color de su sensor más desviado: gris si está dentro de lo normal, ámbar desde 3 σ y rojo desde 4,5 σ. Indica qué zona ha cambiado, no qué pieza está rota.',
      },
    },
    resultados: 'Resultados',
    resultadosTexto: 'Todas las cifras se han medido con motores que el modelo no vio al entrenarse. El punto de partida es el mantenimiento por calendario, que solo tiene en cuenta la edad del motor; la red neuronal reduce su error a menos de la mitad en FD001 y a menos de un tercio en FD004.',
    barras: <>Error medio al estimar la vida restante, en ciclos. <b>Menos es mejor.</b></>,
    modelo: {calendario: 'Calendario', lineal: 'Regresión lineal', arboles: 'Árboles de decisión', red: 'Red de supervivencia'},
    conjunto: {
      fd001: '100 motores, una sola condición de vuelo y un modo de fallo',
      fd004: '249 motores, seis condiciones de vuelo y dos modos de fallo',
    },
    tabla: 'Error medio en ciclos por modelo y conjunto de datos', colModelo: 'Modelo',
    hallazgo1: <><b>Frente a los árboles de decisión, empate técnico.</b> La red se equivoca de media medio ciclo menos, pero sus errores grandes son algo peores, y en el riesgo a 30 ciclos no hay una diferencia concluyente. Lo que aporta es un único modelo coherente que da vida restante, intervalo y riesgo a la vez.</>,
    hallazgo2: <><b>Sus porcentajes significan lo que dicen.</b> Cuando la red da un riesgo de alrededor del 80 %, el motor falla en ese plazo alrededor del 80 % de las veces. Es lo que se llama un modelo calibrado.</>,
    hallazgo3: <><b>El detector avisa antes del fallo en 99 de 100 motores (FD001) y en 249 de 249 (FD004)</b>, con una antelación típica (mediana) de 41 y 59 ciclos. En FD001, un tercio de esos avisos llega con menos de 20 ciclos de margen.</>,
    cuantoAhorra: <><b>¿Y cuánto ahorra?</b> Traducidos a costes, los avisos se comparan con volar hasta el fallo y con revisar por calendario, con supuestos que se pueden cambiar.</>,
    verAhorro: 'Ver el ahorro',
    limites: 'Límites',
    limite1: <>Los datos son <b>simulados</b>. Ninguna lectura procede de un motor en servicio.</>,
    limite2: 'Todo se ha validado con motores que el modelo no vio, y el conjunto de prueba oficial de la NASA se usó una sola vez, al final, con las predicciones congeladas antes de ver las respuestas. En ese examen LightGBM quedó algo por delante de la red.',
    limite3: 'No es un criterio de mantenimiento real. En una flota de verdad la mayoría de los motores se revisan antes de averiarse y habría que volver a calibrar el modelo.',
    limite4: 'El ahorro se calcula con costes supuestos, no con datos de ninguna aerolínea ni empresa: depende sobre todo de cuánto más cuesta un fallo que una retirada planificada.',
    volver: 'Volver a la planta',
  },
};
export type Textos = typeof es;
export type Termino = keyof Textos['glosario'];
