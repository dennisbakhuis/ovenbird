type By = 'month' | 'year' | 'season';

const DAY = 86_400_000;
const round = (value: number, digits = 1) => Number(value.toFixed(digits));

interface MockDay {
  date: Date;
  outside: number;
  heat: number;
  electric: number;
  measured: boolean;
}

const key = (date: Date) => date.toISOString().slice(0, 10);
const seasonStart = (date: Date) =>
  date.getUTCMonth() >= 7 ? date.getUTCFullYear() : date.getUTCFullYear() - 1;
const seasonId = (start: number) => `${start}-${String((start + 1) % 100).padStart(2, '0')}`;
const seasonLabel = (start: number) => `${start}/${String((start + 1) % 100).padStart(2, '0')}`;

function idOf(date: Date, by: By): string {
  const year = date.getUTCFullYear();
  if (by === 'year') return String(year);
  if (by === 'month') return `${year}-${String(date.getUTCMonth() + 1).padStart(2, '0')}`;
  return seasonId(seasonStart(date));
}

function boundsOf(date: Date, by: By): [Date, Date] {
  const year = date.getUTCFullYear();
  if (by === 'year') return [new Date(Date.UTC(year, 0, 1)), new Date(Date.UTC(year, 11, 31))];
  if (by === 'month')
    return [
      new Date(Date.UTC(year, date.getUTCMonth(), 1)),
      new Date(Date.UTC(year, date.getUTCMonth() + 1, 0)),
    ];
  const start = seasonStart(date);
  return [new Date(Date.UTC(start, 7, 1)), new Date(Date.UTC(start + 1, 6, 31))];
}

function dayOfYear(date: Date): number {
  return Math.floor((date.getTime() - Date.UTC(date.getUTCFullYear(), 0, 0)) / DAY);
}

function outsideOf(date: Date): number {
  const wobble = ((date.getTime() / DAY) * 7919) % 5;
  return 10 - 9 * Math.cos((2 * Math.PI * (dayOfYear(date) - 15)) / 365) + (wobble - 2.5) * 0.8;
}

const hdd = (outside: number) => Math.max(0, 18 - outside);

function history(last: Date, firstMeasured: Date): MockDay[] {
  const days: MockDay[] = [];
  for (let t = last.getTime() - 1000 * DAY; t <= last.getTime(); t += DAY) {
    const date = new Date(t);
    const outside = outsideOf(date);
    const measured = date >= firstMeasured;
    const heat = measured ? 6 + 4.4 * hdd(outside) : 0;
    days.push({ date, outside, heat, electric: heat / (2.6 + 0.09 * outside), measured });
  }
  return days;
}

function normalOf(month: number): number {
  const mid = new Date(Date.UTC(2001, month, 15));
  return hdd(outsideOf(mid)) * 30 * 1.03;
}

/**
 * The `GET api/v1/insight/periods` body for the mock: a synthetic year and a half of daily
 * figures behind the periods, earlier history from the weather archive only, no grid.
 */
export function makePeriods(by: By, now: number, withGrid = false): Record<string, unknown> {
  const today = new Date(now);
  const last = new Date(Date.UTC(today.getFullYear(), today.getMonth(), today.getDate() - 1));
  const firstMeasured = new Date(last.getTime() - 520 * DAY);
  const days = history(last, firstMeasured);
  const groups = new Map<string, MockDay[]>();
  for (const day of days) {
    const id = idOf(day.date, by);
    groups.set(id, [...(groups.get(id) ?? []), day]);
  }
  const periods = [...groups.entries()].map(([id, group]) => {
    const first = group[0]!.date;
    const [from, to] = boundsOf(first, by);
    const measured = group.filter((d) => d.measured);
    const heat = measured.reduce((s, d) => s + d.heat, 0);
    const electric = measured.reduce((s, d) => s + d.electric, 0);
    const degree = group.reduce((s, d) => s + hdd(d.outside), 0);
    const normal = group.reduce((s, d) => s + normalOf(d.date.getUTCMonth()) / 30, 0);
    const measuredDegree = measured.reduce((s, d) => s + hdd(d.outside), 0);
    const season = by === 'season';
    const has = measured.length > 0;
    const solar = withGrid && has;
    return {
      id,
      label: season ? seasonLabel(seasonStart(first)) : id,
      from: key(from),
      to: key(to),
      days: group.length,
      data_days: measured.length,
      coverage: round(measured.length / group.length, 3),
      partial: to > last,
      heat_kwh: has ? round(heat) : null,
      electric_kwh: has ? round(electric) : null,
      cop: has ? round(heat / electric, 2) : null,
      scop: has && season ? round(heat / electric, 2) : null,
      outside_mean_c: round(group.reduce((s, d) => s + d.outside, 0) / group.length, 1),
      hdd: round(degree),
      hdd_days: group.length,
      archive_days: group.length - measured.length,
      hdd_normal: round(normal),
      kwh_per_hdd: has && measuredDegree > 1 ? round(heat / measuredDegree, 2) : null,
      starts: has ? Math.round(measured.length * 6.5) : null,
      defrosts: has ? Math.round(measured.length * 1.2) : null,
      grid_import_kwh: solar ? round(electric * 2.8) : null,
      grid_export_kwh: solar ? round(electric * 0.9) : null,
      pv_kwh: solar ? round(electric * 1.4) : null,
      hp_pv_kwh: solar ? round(electric * 0.12) : null,
      hp_pv_share: solar ? 0.12 : null,
      self_consumed_kwh: solar ? round(electric * 0.5) : null,
      self_consumption_share: solar ? round(0.5 / 1.4, 3) : null,
      grid_estimated: false,
    };
  });
  const points = days
    .filter((d) => d.measured)
    .map((d) => ({
      date: key(d.date),
      season: seasonId(seasonStart(d.date)),
      hdd: round(hdd(d.outside), 2),
      heat_kwh: round(d.heat, 2),
      electric_kwh: round(d.electric, 2),
      outside_mean_c: round(d.outside, 2),
    }));
  const current = seasonStart(last);
  const curves = [current - 1, current].map((start) => {
    const first = Date.UTC(start, 7, 1);
    let cumulativeHdd = 0;
    let cumulativeHeat = 0;
    const rows: [number, number, number][] = [];
    for (
      let n = 0;
      first + n * DAY <= Math.min(last.getTime(), Date.UTC(start + 1, 6, 31));
      n += 1
    ) {
      const date = new Date(first + n * DAY);
      const outside = outsideOf(date);
      cumulativeHdd += hdd(outside);
      cumulativeHeat += date >= firstMeasured ? 6 + 4.4 * hdd(outside) : 0;
      rows.push([n, round(cumulativeHdd), round(cumulativeHeat)]);
    }
    return {
      id: seasonId(start),
      label: seasonLabel(start),
      has_heat: rows.some((r) => r[2] > 0),
      points: rows,
    };
  });
  return {
    by,
    timezone: 'Europe/Amsterdam',
    hdd_base_c: 18,
    hdd_weighted: false,
    periods,
    points,
    curves,
    archive: { enabled: true, days: 13_000, first: '1991-01-01', last: key(last), normals: true },
  };
}
