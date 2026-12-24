import { HOUSE_CURVE_SCENARIOS, type HouseCurveScenario } from './housecurve.ts';

export const SCENARIO_COOKIE = 'ovenbird_mock';
export const CLOCK_COOKIE = 'ovenbird_clock';

/**
 * Largest clock shift the `ovenbird_clock` cookie accepts: one day.
 */
export const MAX_SHIFT_MIN = 1440;

export type PumpPhase = 'idle' | 'heating' | 'defrost' | 'dhw';

export type PumpScenario = PumpPhase | 'off-panel' | 'off-stove';

/**
 * The pump phase a `pump` scenario forces in the snapshot: the two switched-off scenarios show an
 * idle pump.
 */
export function pumpPhaseOf(pump: PumpScenario): PumpPhase {
  return pump === 'off-panel' || pump === 'off-stove' ? 'idle' : pump;
}

/**
 * Per-browser overrides of the mock data, set with the `ovenbird_mock` cookie so parallel
 * Playwright contexts do not affect each other. Value: `key:value` pairs joined by dots, e.g.
 * `pump:defrost.weather:stale`.
 *
 * - `pump`: heating | idle | defrost | dhw (forces the snapshot and the last 15 min of history)
 *   | off-panel (the pump is switched off at the wall panel: the last 15 min of decisions refuse with
 *   `pump_off_panel` and the info alarm is active) | off-stove (ovenbird switched the pump off for
 *   a wood-stove episode, which `pump:off-stove` also starts unless `stove` says otherwise)
 * - `deice`: 1 | 2 (the pump is the known WH-MXC12J9E8: `pump/settings` names its profile and a
 *   defrost in the snapshot carries that deice mode; without it the model is unknown and a defrost
 *   has no mode). In mode 2 a defrost has no water flow and 25.5 °C return water, as by design.
 *   Combine with `pump:defrost` to show one now.
 * - `quiet`: on | off (forces the quiet level in the snapshot)
 * - `dhw`: none (the pump has no hot-water tank: it reports `main/DHW_Installed` 0, runs no
 *   scheduled hot-water runs and the config says `hot_water.installed` false; `pump:dhw` still
 *   forces a run, to show it while hot water is hidden)
 * - `weather`: off | stale
 * - `pumpsettings`: missing (GET pump/settings answers 404)
 * - `pro`: on (pro mode is on, `pump_pro_enabled` stored true, and the pump is a J-series that
 *   reports the backup heater's delay and deltas: the seven pro rows are writable and force
 *   defrost is offered) | error (the same, and the pump reports error H76, so error reset is
 *   offered too)
 * - `alarms`: none | critical
 * - `room`: stale (room sensor not fresh for 2.5 h) | old (held so long that ovenbird trusts it
 *   at 45 %) | untrusted (cooling authority 0)
 * - `clock`: behind (the service clock runs four days behind the browser, as the simulator does)
 * - `mode`: shadow (configured Shadow: another controller writes the pump, which runs 2 K above what
 *   ovenbird would send; never live, so no go-live snapshot) | paused (an auto installation
 *   paused by hand; the pump kept 1 K more)
 * - `hold`: latched (the third foreign-writer hold, latched until an administrator releases it)
 *   | timed (the second hold, 35 min left, also after the default hold was released)
 *   | none (the default hold already released, whatever other browsers did to the shared one)
 * - `simulation`: on (the `simulation` config field is true; default false in the mock)
 * - `schedule`: week (the time schedule is on with a weekday and weekend setback, a quiet night and
 *   a conditional afternoon target) | power (also may switch the pump: a night power-off, in progress,
 *   and the wall panel overrode it) | paused (a setback in effect that the wood stove pauses; the stove
 *   is active too)
 * - `stove`: active (wood-stove mode detected automatically 80 min ago) | manual (started by hand
 *   30 min ago, until 3.5 h from now) | waiting (no episode; the detection waits after an
 *   episode that reached its longest time) | disabled (wood-stove mode switched off)
 * - `house`: facts (house facts already stored in the configuration: build period and occupants)
 * - `basics`: collecting | provisional | off | error (`GET insight/basics`: no figure yet, a figure with
 *   the wide band, the feature switched off (the stored setting too), or a 500); default: credible
 * - `periods`: grid (`GET insight/periods` carries grid and solar figures) | missing (404, an older
 *   backend); default: heat and degree days only
 * - `boost`: active (a +1 K boost begun 30 min ago, 90 min left)
 * - `away`: active (set 5 h ago, ends in two days, comfort again 6 h before) | returning (inside the
 *   return lead: the comfort target applies again, 3 h to the end)
 * - `summer`: on (the summer switch is stored on and holds heating off, slow outside mean 19.4 °C)
 *   | warming (stored on, still collecting the outside mean)
 * - `dayshift`: idle | boost | setback | recovery | blocked (the phase of the sun day shift, stored
 *   as `shadow`: the offset is only recorded) | shadow (same as boost) | on (stored `on` with the
 *   experimental acknowledgement: the boost is applied)
 * - `notify`: off (ntfy not configured) | failing (the last test failed, dead-man unhealthy)
 *   | mixed (ntfy works, Telegram fails with an error, a Home Assistant notify service never sent)
 *   | legacy (an older service: the status has no `channels`, `configured` or
 *   `failing_channels`) | env (the Telegram token and chat id come from the environment, so
 *   `PUT config/notify` answers `locked` for them); default: ntfy configured, tested, dead-man
 *   alive. Telegram and the Home Assistant service also follow what the browser saved with
 *   `PUT config/notify`, per scenario cookie
 * - `snapshot`: none (no go-live snapshot recorded yet)
 * - `envelope`: recorded (the envelope rule was seen acting, not yet confirmed by an admin) |
 *   proven (seen acting and confirmed) | none (not declared installed); default: declared, not
 *   seen acting yet. `POST trial/envelope-proof` confirms or clears it per scenario cookie
 * - `heishamon`: warn (the HeishaMon board reads the pump badly: 9.4 % failed reads in the last hour,
 *   a burst of 8 reconnects, low heap and offline notices; the alarms `heishamon_read_errors`,
 *   `heishamon_reconnects` and `heishamon_low_heap` are active, the history shows the last six hours)
 *   | unknown (the board has sent no `stats` yet and its settings page is unreachable)
 * - `newapi`: missing (every endpoint added in UI wave 3 answers 404, as an older service does)
 * - `archive`: empty (the yearly archive holds no month yet) | error (its last step failed)
 * - `auth`: off (`GET auth/me` reports a service without authentication: admin via open access)
 * - `role`: read | operate (`GET auth/me` reports that role, and the admin-only actions below answer
 *   403; read also refuses the operate actions) | viewer (as for a login without the admin role:
 *   the admin-only data actions, `POST history/compact`, `GET export/archive` and
 *   the yearly archive's downloads and `POST archive/delete`,
 *   and the operate actions `POST replay` and `POST replay/{id}/cancel`,
 *   answer 403, and `GET auth/me` answers 404 as an older service does, so the UI has to learn the
 *   role from the refusal); default: admin
 * - `keys`: none | expired | revoked (`GET auth/keys` lists no keys, or one more that has expired,
 *   or one more that was revoked; default: two active keys, the second an operate key for an AI
 *   assistant). Keys made or revoked by the browser are kept per scenario cookie
 * - `tokens`: set (both environment tokens are set in `GET system/access` and `auth/keys`) | unset
 *   (neither); default: the operate token only
 * - `mqtt`: env (the broker's host, port, user name and password come from the environment, so
 *   they are locked) | commands (commands to the pump are on, so `PUT config/mqtt` answers 409
 *   `commands_enabled`); the broker connection itself is kept per scenario cookie
 * - `outside`: sensor (the heating curve uses the chosen outside sensor
 *   `ha/sensor.garden_temperature`) | stale (it is chosen but stale: the curve falls back to the
 *   pump's sensor and `outside_sensor_stale` is active)
 * - `apply`: seconds (0 … 600) the mock makes a browser wait between two applies (`PUT config`,
 *   `POST config/rollback`), answering 429 with `retry_after` as the service does; overrides
 *   the `OVENBIRD_MOCK_APPLY_SPACING_S` environment variable (default 60 s, the service's rule)
 * - `applies`: applies (0 … 100) the mock takes per day before it answers 429 without
 *   `retry_after`; overrides `OVENBIRD_MOCK_APPLY_DAY_LIMIT` (default 30). 0 for either is no limit
 * - `tag`: any short word ([a-z0-9], up to 12): keeps a test's own wood-stove requests, releases,
 *   the pause a release leaves and the pump settings it writes apart from other browsers (the
 *   mock stores them per scenario cookie)
 *
 * The configuration (stored values, versions) is kept per scenario cookie, so a test that applies
 * a change never moves the version of another browser; without a cookie it is shared.
 *
 * A second cookie, `ovenbird_clock`, holds a number of minutes (0 … 1440) by which the service
 * clock runs behind the browser. It moves the mock through its 6-hour decision cycle and the
 * day, so a test can pin a cycle minute or the suite can run at another time of day.
 */
export interface Scenario {
  pump?: PumpScenario;
  deice?: '1' | '2';
  quiet?: 'on' | 'off';
  dhw?: 'none';
  weather?: 'off' | 'stale';
  pumpsettings?: 'missing';
  pro?: 'on' | 'error';
  alarms?: 'none' | 'critical';
  room?: 'stale' | 'old' | 'untrusted';
  clock?: 'behind';
  mode?: 'shadow' | 'paused';
  hold?: 'latched' | 'timed' | 'none';
  simulation?: 'on';
  stove?: 'active' | 'manual' | 'waiting' | 'disabled';
  schedule?: 'week' | 'power' | 'paused';
  house?: 'facts';
  basics?: 'collecting' | 'provisional' | 'off' | 'error';
  periods?: 'grid' | 'missing';
  boost?: 'active';
  away?: 'active' | 'returning';
  summer?: 'on' | 'warming';
  dayshift?: 'idle' | 'boost' | 'setback' | 'recovery' | 'blocked' | 'shadow' | 'on';
  notify?: 'off' | 'failing' | 'mixed' | 'legacy' | 'env';
  snapshot?: 'none';
  envelope?: 'recorded' | 'proven' | 'none';
  heishamon?: 'warn' | 'unknown';
  newapi?: 'missing';
  archive?: 'empty' | 'error';
  role?: 'viewer' | 'read' | 'operate';
  auth?: 'off';
  keys?: 'none' | 'expired' | 'revoked';
  tokens?: 'set' | 'unset';
  mqtt?: 'env' | 'commands';
  outside?: 'sensor' | 'stale';
  'house-curve'?: HouseCurveScenario;
  tag?: string;
  shiftMin?: number;
  apply?: number;
  applies?: number;
}

export const SCENARIO_OPTIONS: {
  [K in Exclude<keyof Scenario, 'shiftMin' | 'tag' | 'apply' | 'applies'>]-?: readonly NonNullable<
    Scenario[K]
  >[];
} = {
  pump: ['idle', 'heating', 'defrost', 'dhw', 'off-panel', 'off-stove'],
  deice: ['1', '2'],
  quiet: ['on', 'off'],
  dhw: ['none'],
  weather: ['off', 'stale'],
  pumpsettings: ['missing'],
  pro: ['on', 'error'],
  alarms: ['none', 'critical'],
  room: ['stale', 'old', 'untrusted'],
  clock: ['behind'],
  mode: ['shadow', 'paused'],
  hold: ['latched', 'timed', 'none'],
  simulation: ['on'],
  stove: ['active', 'manual', 'waiting', 'disabled'],
  schedule: ['week', 'power', 'paused'],
  house: ['facts'],
  basics: ['collecting', 'provisional', 'off', 'error'],
  periods: ['grid', 'missing'],
  boost: ['active'],
  away: ['active', 'returning'],
  summer: ['on', 'warming'],
  dayshift: ['idle', 'boost', 'setback', 'recovery', 'blocked', 'shadow', 'on'],
  notify: ['off', 'failing', 'mixed', 'legacy', 'env'],
  snapshot: ['none'],
  envelope: ['recorded', 'proven', 'none'],
  heishamon: ['warn', 'unknown'],
  newapi: ['missing'],
  archive: ['empty', 'error'],
  role: ['viewer', 'read', 'operate'],
  auth: ['off'],
  keys: ['none', 'expired', 'revoked'],
  tokens: ['set', 'unset'],
  mqtt: ['env', 'commands'],
  outside: ['sensor', 'stale'],
  'house-curve': HOUSE_CURVE_SCENARIOS,
};

const CLOCK_OFFSET_MS: Record<NonNullable<Scenario['clock']>, number> = {
  behind: -4 * 86_400_000,
};

/**
 * The mock service's current time for a scenario: the real time, shifted for `clock:behind`.
 */
export function scenarioNow(scenario: Scenario, realMs: number): number {
  const offset = scenario.clock ? CLOCK_OFFSET_MS[scenario.clock] : 0;
  return realMs + offset - (scenario.shiftMin ?? 0) * 60_000;
}

function cookieValue(cookie: string, name: string): string | null {
  const entry = cookie
    .split(';')
    .map((part) => part.trim())
    .find((part) => part.startsWith(`${name}=`));
  return entry ? decodeURIComponent(entry.slice(name.length + 1)) : null;
}

/**
 * Minutes the service clock runs behind, from the `ovenbird_clock` cookie value.
 */
export function parseShift(value: string | null): number | null {
  if (value === null || !/^\d{1,4}$/.test(value)) return null;
  const minutes = Number(value);
  return minutes <= MAX_SHIFT_MIN ? minutes : null;
}

/**
 * The raw `ovenbird_mock` cookie value, '' without one: the key under which the mock keeps a
 * browser's own wood-stove requests.
 */
export function scenarioKey(cookie: string | undefined | null): string {
  return cookie ? (cookieValue(cookie, SCENARIO_COOKIE) ?? '') : '';
}

/**
 * Parse the scenario out of a Cookie header or `document.cookie`.
 */
export function parseScenario(cookie: string | undefined | null): Scenario {
  const scenario: Record<string, string | number> = {};
  if (!cookie) return scenario;
  const shift = parseShift(cookieValue(cookie, CLOCK_COOKIE));
  if (shift !== null) scenario['shiftMin'] = shift;
  const value = cookieValue(cookie, SCENARIO_COOKIE);
  if (value === null) return scenario as Scenario;
  for (const pair of value.split('.')) {
    const [key, option] = pair.split(':');
    if (key === 'tag' && option && /^[a-z0-9]{1,12}$/.test(option)) {
      scenario['tag'] = option;
      continue;
    }
    if ((key === 'apply' || key === 'applies') && option && /^\d{1,3}$/.test(option)) {
      const amount = Number(option);
      if (amount <= (key === 'apply' ? 600 : 100)) scenario[key] = amount;
      continue;
    }
    if (!key || !option || !(key in SCENARIO_OPTIONS)) continue;
    const allowed = SCENARIO_OPTIONS[key as keyof typeof SCENARIO_OPTIONS] as readonly string[];
    if (allowed.includes(option)) scenario[key] = option;
  }
  if (scenario['pump'] === 'off-stove' && scenario['stove'] === undefined)
    scenario['stove'] = 'active';
  if (scenario['schedule'] === 'paused' && scenario['stove'] === undefined)
    scenario['stove'] = 'active';
  return scenario as Scenario;
}

/**
 * Whether the scenario's caller lacks the admin role.
 */
export function notAdmin(scenario: Scenario): boolean {
  return scenario.role !== undefined;
}

/**
 * Whether the scenario's caller lacks the operate role (a viewer or a read-only token).
 */
export function cannotOperate(scenario: Scenario): boolean {
  return scenario.role === 'viewer' || scenario.role === 'read';
}
