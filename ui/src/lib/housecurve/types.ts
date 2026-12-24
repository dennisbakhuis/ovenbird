/**
 * The house-curve API types: aliases of the generated contract (`api-types.gen.ts`, from the
 * service's response models). Nothing is declared by hand here; regenerate with
 * `make api-schema` when the service changes.
 */
import type { Schemas } from '$lib/core/types';

export type HouseCurveInsight = Schemas['HouseCurve'];
export type HouseCurveMode = HouseCurveInsight['mode'];
export type HouseCurveStatus = HouseCurveInsight['status'];
export type HouseCurveParams = Schemas['HouseCurveParams'];
export type HouseCurveCandidate = Schemas['HouseCurveCandidate'];
export type CandidateStatus = HouseCurveCandidate['status'];
export type HouseCurveBands = Schemas['HouseCurveBands'];
export type ParamSource = HouseCurveParams['sources'][string];
export type HouseCurveCurves = Schemas['HouseCurveCurves'];
export type HouseCurveLoss = Schemas['HouseCurveLoss'];
export type LossLine = Schemas['HouseCurveLossLine'];
export type LossDay = Schemas['HouseCurveLossPoint'];
export type LossToday = Schemas['HouseCurveLossToday'];
export type DaySource = LossDay['source'];
export type HouseCurveFloor = Schemas['HouseCurveFloor'];
export type FloorRow = Schemas['HouseCurveFloorRow'];
export type HouseCurveNow = Schemas['HouseCurveNow'];
export type BacktestDay = Schemas['HouseCurveBacktestDay'];
export type HouseCurveForecast = Schemas['HouseCurveForecast'];
export type ForecastHour = Schemas['HouseCurveForecastHour'];
export type ForecastSource = HouseCurveForecast['source'];
export type HouseCurveActive = Schemas['HouseCurveActive'];
export type HouseCurveRefit = Schemas['HouseCurveRefit'];
export type Band = [number, number];
