import type {Zona} from '../motor/perfil';

export type Sensor = {name: string; label: string; zone: Zona; unit?: string};
export type MaquinaRef = {
  id: string; name: string; subset: string; unit: number; life: number;
  startCycle: number; alertCycle: number | null; maeRank: number; file: string;
};
export type Flota = {
  schema: number; source: string; models: {rul: string; risk: string | null};
  sensors: Record<string, Sensor>; machines: MaquinaRef[];
};
export type Serie = (number | null)[];
export type Unidad = {
  id: string; cycles: number[]; rul: number[]; p10: number[]; p50: number[]; p90: number[];
  risk15: number[] | null; risk30: number[] | null; risk50: number[] | null;
  score: Serie; threshold: number; alert: (0 | 1 | boolean)[];
  zones: Record<Zona, Serie>; sensors: Record<string, Serie>;
};
export type Maquina = MaquinaRef & {datos: Unidad};
