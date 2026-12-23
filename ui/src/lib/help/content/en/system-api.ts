import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'system/api',
  title: 'The API',
  lead: 'Everything this app shows and does goes through a documented HTTP API. Scripts, dashboards and other tools can use it with an API key.',
  art: 'system',
  sections: [
    {
      id: 'base',
      kind: 'see',
      title: 'Address and version',
      body: 'The API lives under `api/v1/` on the same address as this page, for example `http://ovenbird.local:8080/api/v1/snapshot`. Paths are relative, so it works behind a path prefix such as Home Assistant ingress. Bodies are JSON, times are ISO 8601 in UTC and ages are in seconds. The version in the path only changes for an incompatible change.',
      target: 'system/api.base',
    },
    {
      id: 'auth',
      kind: 'do',
      title: 'Authenticate with a key',
      body: 'Make an [[api-key|API key]] and send it as a [[bearer-token|bearer token]] with every request:',
      steps: [
        'Make a key on the [API keys](#/advanced/access/keys) tab and copy it.',
        'Send it in the header `Authorization: Bearer ovb_…`.',
        'Try a read call: `curl -H "Authorization: Bearer $KEY" http://ovenbird.local:8080/api/v1/snapshot`.',
      ],
      target: 'system/api.auth',
    },
    {
      id: 'roles',
      kind: 'know',
      title: 'Which role a call needs',
      body: 'Every `GET` needs read, except a few that reveal private data and need administrator: the audit log, the settings export, the signal list for settings, the diagnostics, the archive downloads, the list of keys and the board’s own settings. Calls that change the daily running (pause and resume, boost, away, stove, a test notification, checking a settings change, replays) need operate. Everything else that changes something needs administrator. The endpoint reference shows the lowest role per endpoint; a role that is too low gets 403.',
    },
    {
      id: 'changing',
      kind: 'know',
      title: 'Rules for requests that change something',
      body: 'Every request that is not a `GET` must pass these checks, or it is refused:\n\n- a body of at most 64 kB;\n- a JSON body (an object, `{}` when there is nothing to send) with `Content-Type: application/json`;\n- the header `X-Ovenbird-Request: 1`. A web page on another site cannot add it without a permission that ovenbird never gives, which is what keeps foreign pages from acting for you;\n- if the request has an `Origin` header (a browser sends one), it must be ovenbird’s own address or an allowed origin. Scripts that are not a browser send none.\n\nExample: `curl -X POST -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" -H "X-Ovenbird-Request: 1" -d \'{}\' http://ovenbird.local:8080/api/v1/control/pause`. A refused change is written to the audit log.',
      target: 'system/api.changing',
    },
    {
      id: 'examples',
      kind: 'see',
      title: 'Useful calls',
      body: '- `GET api/v1/snapshot`: the state right now: temperatures, setpoints, compressor, mode.\n- `GET api/v1/decisions/latest`: the latest decision and why.\n- `GET api/v1/history?signals=<id>,<id>&from=<time>&to=<time>&step=900`: chosen signals over a range.\n- `GET api/v1/insight/daily?days=7`: energy, heat and COP per day.\n- `GET api/v1/alarms`: active alarms and the journal.\n- `GET api/v1/health`: needs no login; whether the service is up.\n\nTimes are ISO 8601, for example `2026-12-23T10:00:00Z`. The reference tab lists every endpoint with its parameters.',
    },
    {
      id: 'reference',
      kind: 'see',
      title: 'Endpoint reference and OpenAPI',
      body: 'The reference on the API tab lists every endpoint of this ovenbird, grouped by the first part of its path, with the lowest role, parameters and request body. Search by path, method or text. It is built from the [[openapi|OpenAPI]] document, which you can download as `openapi.json` (or fetch with `GET api/v1/openapi.json`) and feed to a client generator or an assistant. The role per endpoint is not in the OpenAPI document itself; the reference adds it from the API documentation.',
      target: 'system/api.reference',
    },
    {
      id: 'csv',
      kind: 'know',
      title: 'CSV downloads',
      body: 'The lists behind the charts and tables take `format=csv` and answer with a download (UTF-8, a header row). The columns are:\n\n- **history**: `signal,unit,at,value`, one row per point and signal;\n- **decisions**: `at,controller,mode,ladder,reason,setpoint,config_version,note,arbiter,commands`;\n- **commands**: `at,kind,value,status,attempt,topic,payload,detail`;\n- **alarms**: `at,code,severity,event,message,detail`;\n- **audit**: `at,actor,source_ip,action,detail`.\n\nNested values are compact JSON text, and a text cell that starts with `=`, `+`, `-` or `@` gets a leading quote so a spreadsheet never runs it. These page-sized downloads keep the caps of the endpoints: 5,000 rows, 50 signals and 100,000 points. For everything, use the exports below.',
      target: 'system/api.csv',
    },
    {
      id: 'exports',
      kind: 'know',
      title: 'Complete exports',
      body: 'Streamed downloads without a row cap, read one day at a time (read role):\n\n- `export/series`: signal history as CSV or NDJSON, long (`at,signal,unit,value`) or wide (one column per signal), raw or in steps of 60, 900 or 3600 seconds;\n- `export/capture`: the stored changes as capture-format JSONL, the format of the `capture/` folder that the replay and simulation tools read;\n- `export/journal/{kind}`: decisions, commands, alarms or forecasts in full.\n\n**Carry** (`carry=true|false`): by default the first value of each signal is the value it held at the start of your window, so a window stands on its own. With `carry=false` only changes inside the window are exported, so consecutive daily pulls never repeat a value. For capture, carry marks those first values as retained. A whole-database archive (zip, administrator only) also exists; see Advanced → Data. Exports reveal when the house is occupied, so share them with care.',
      target: 'system/api.exports',
    },
    {
      id: 'websocket',
      kind: 'know',
      title: 'Live updates (WebSocket)',
      body: 'The app opens a WebSocket for live updates; a program can too. Safari cannot send a login on a WebSocket, so a program first buys a pass: `POST api/v1/live/ticket` with its key (body `{}`) answers with a one-time pass valid for 30 seconds, then it connects to `api/v1/ws?ticket=<pass>`. The connection keeps the role of the key and closes with code 4001 when the key is revoked.\n\nAt most 32 live connections are served in all, with places kept for administrator and operate, and one source or key may hold at most 8. A connection ends after about an hour (code 4000); open it again.',
      target: 'system/api.websocket',
    },
    {
      id: 'errors',
      kind: 'know',
      title: 'Answers you may get',
      body: '- **400 / 422**: the request is malformed or a field is invalid; the answer says which.\n- **401**: no valid login or key. **403**: valid but the role is too low, or a cross-site rule failed. **413**: body too large. **415**: not JSON.\n- **429**: locked out after too many wrong attempts.\n- **409**: the request conflicts with the state, for example boost while the feature is off; the answer explains.',
    },
  ],
  questions: [
    {
      id: 'no-browser',
      q: 'My script gets 403 on a POST although the key is operate.',
      a: 'A change needs the header `X-Ovenbird-Request: 1`, a JSON body and `Content-Type: application/json`. Leave out any `Origin` header a script copied from a browser.',
    },
    {
      id: 'pump',
      q: 'Can the API change the pump directly?',
      a: 'Only an administrator can send one of a few pump settings or actions, and they pass the same checks and limits as in the app. Operate and read keys cannot touch the pump settings or the configuration.',
    },
  ],
  related: ['system/api-keys', 'system/mcp', 'system/access', 'system/data'],
  aliases: ['api', 'openapi', 'rest', 'curl', 'websocket', 'csv', 'export', 'endpoint'],
};
