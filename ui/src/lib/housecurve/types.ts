/**
 * Hand-written mirror of the house-curve API contract (plan "Wave B contract"). The generated
 * api-types replace this file once the service exposes the endpoints; keep every type here.
 */

export type HouseCurveMode = 'off' | 'advise' | 'on';
export type HouseCurveStatus = 'collecting' | 'candidate' | 'approved' | 'fallback';
export type DaySource = 'shadow' | 'ovenbird' | 'other';
export type Band = [number, number];
export type ParamSource = 'prior' | 'fit_other_controller' | 'fit_ovenbird';

export interface HouseCurveBands {
  h: Band;
  g: Band;
  sun: Band;
  c_cycle: Band;
}

export interface HouseCurveParams {
  h_w_per_k: number;
  g_w: number;
  sun_w_per_wm2: number;
  k_w_per_k: number;
  k_s_w_per_k: number;
  c_full_k: number;
  c_cycle_k: number;
  q_full_w: number;
  priors: string[];
  sources: Record<string, ParamSource>;
  bands: HouseCurveBands;
  candidate_id: string | null;
  approved_at: string | null;
  approved_by: string | null;
}

export interface HouseCurveCandidate extends HouseCurveParams {
  id: string;
  created_at: string;
  days_used: number;
  span_k: number;
  band_at_minus10_k: number;
  credible: boolean;
  reasons: string[];
}

export interface HouseCurveCurves {
  outside_c: number[];
  configured: number[];
  active: number[] | null;
  candidate: number[] | null;
  candidate_low: number[] | null;
  candidate_high: number[] | null;
  measured_range: Band;
}

export interface LossDay {
  date: string;
  outside_c: number;
  room_c: number;
  heat_w: number;
  sun_wm2: number;
  source: DaySource;
  excluded: string | null;
}

export interface HouseCurveLoss {
  points: LossDay[];
  line: { outside_c: number[]; loss_w: number[]; low_w: number[]; high_w: number[] };
  today: { outside_c: number; loss_w: number } | null;
}

export interface FloorRow {
  heat_w: number;
  water_minus_room_k: number;
  cycling_k: number;
}

export interface HouseCurveFloor {
  k_w_per_k: number;
  k_s_w_per_k: number;
  c_full_k: number;
  c_cycle_k: number;
  q_full_w: number;
  priors: string[];
  table: FloorRow[];
}

export interface HouseCurveNow {
  target_c: number | null;
  outside_measured_c: number | null;
  outside_effective_c: number | null;
  outside_source: string;
  sun_wm2: number | null;
  q_w: number | null;
  floor_k: number | null;
  cycling_k: number | null;
  house_curve_c: number | null;
  configured_curve_c: number | null;
  clamp: string | null;
  room_pi_k: number | null;
  setpoint_c: number | null;
}

export interface BacktestDay {
  date: string;
  asked_c: number;
  held_c: number;
  error_k: number;
}

export interface HouseCurveInsight {
  mode: HouseCurveMode;
  status: HouseCurveStatus;
  why_not: string[];
  active: HouseCurveParams | null;
  candidate: HouseCurveCandidate | null;
  previous: HouseCurveParams | null;
  curves: HouseCurveCurves;
  loss: HouseCurveLoss;
  floor: HouseCurveFloor;
  now: HouseCurveNow;
  backtest: BacktestDay[];
}

export interface ForecastHour {
  at: string;
  outside_forecast_c: number;
  outside_measured_c: number | null;
  outside_effective_c: number;
  sun_wm2: number;
  q_w: number;
  house_curve_c: number;
  configured_curve_c: number;
  correction_k: number;
  expected_setpoint_c: number;
  actual_setpoint_c: number | null;
}

export interface HouseCurveForecast {
  source: string;
  bias_k: number;
  hours: ForecastHour[];
}
