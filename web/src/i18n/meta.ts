/** Datos de la página por idioma. index.html y en.html repiten estos textos para la vista previa al compartir; `npm test` comprueba que coinciden. */
export type Idioma = 'es' | 'en';
export const SITIO = 'https://vigia-motores.netlify.app';
export const META: Record<Idioma, {locale: string; titulo: string; descripcion: string; ogDescripcion: string; ogAlt: string}> = {
  es: {
    locale: 'es_ES',
    titulo: 'Vigía · Mantenimiento predictivo de motores de avión',
    descripcion: 'Sala de control que reproduce, ciclo a ciclo, motores de avión simulados por la NASA: vida restante estimada, intervalo, anomalías y sensores desviados sobre un turbofán en 3D.',
    ogDescripcion: 'Vida restante estimada, anomalías y sensores desviados sobre un turbofán en 3D. Replay de datos simulados por la NASA.',
    ogAlt: 'Panel de Vigía con la sección en 3D de un motor turbofán y su vida restante estimada.',
  },
  en: {
    locale: 'en_GB',
    titulo: 'Vigía · Predictive maintenance for aircraft engines',
    descripcion: 'A control room that replays, cycle by cycle, aircraft engines simulated by NASA: estimated remaining useful life, interval, anomalies and deviating sensors on a 3D turbofan.',
    ogDescripcion: 'Estimated remaining useful life, anomalies and deviating sensors on a 3D turbofan. A replay of data simulated by NASA.',
    ogAlt: 'Vigía dashboard showing a 3D cutaway of a turbofan engine and its estimated remaining useful life.',
  },
};
