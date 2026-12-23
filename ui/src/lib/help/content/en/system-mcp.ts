import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'system/mcp',
  title: 'AI assistant (MCP)',
  lead: 'Let an AI assistant such as Claude answer questions about your heat pump and, if you allow it, act on it, with a key of its own.',
  art: 'system',
  sections: [
    {
      id: 'what',
      kind: 'know',
      title: 'What it is',
      body: '[[mcp|MCP]] (Model Context Protocol) is the common way an assistant uses tools. ovenbird comes with a small program, `ovenbird-mcp`, that runs on the computer of the assistant and turns ovenbird’s API into tools: “what is the heat pump doing now?”, “why did the setpoint change?”, “how much energy did it use last month?”. The program holds no data of its own; every answer comes from ovenbird, through an [[api-key|API key]].\n\nIt needs uv on that computer and works with Claude Code, Claude Desktop and other clients that can run a local program.',
      target: 'system/mcp.what',
    },
    {
      id: 'can',
      kind: 'see',
      title: 'What the assistant can do',
      body: '**Questions** (any key): the status now (mode, temperatures, setpoints, compressor, pump power, holds, wood stove, alarms), the latest decision and its reason, decisions over a range, chosen signals over a range, alarms and holds, energy per day and per month, year or heating season, the coming schedule changes, the state of boost, away and every feature, and which role the assistant has.\n\n**Actions** (only with an operate key and `OVENBIRD_MCP_ACTIONS=on`): start or stop a boost, set or clear away, pause or resume control, and start or end wood-stove mode. Each tells the assistant that it changes the real heat pump and must be confirmed with you first.\n\nThe tools are listed on the AI assistant tab, generated from the program itself, so the list is always what the program offers.',
      target: 'system/mcp.can',
    },
    {
      id: 'cannot',
      kind: 'know',
      title: 'What it cannot do',
      body: 'There are no tools for the settings, the pump’s own settings, the connections, keys, releasing control or anything else for the administrator, and the key could not do them anyway: a key is never administrator. Answers are trimmed for a language model (no raw decision records, notes cut short, history thinned to a point budget).',
    },
    {
      id: 'key',
      kind: 'do',
      title: 'Make a key for the assistant',
      body: 'On the AI assistant tab choose what the assistant may do: **answer questions** (a read key, the safest) or **also act** (an operate key). Make the key, then copy the ready-made setup. The key is shown once, inside the commands; they disappear when you press **I stored it** or leave the page.\n\nGive every assistant its own key, so you can revoke one without touching the others, and “last used” on the API keys tab shows which one is active. Even with the login off, always use a key: it caps what the assistant can do.',
      steps: [
        'Open the AI assistant tab and pick read or operate.',
        'Press **Create key and show setup**.',
        'Copy the command for Claude Code or the configuration for Claude Desktop and store it.',
      ],
      target: 'system/mcp.key',
    },
    {
      id: 'claude-code',
      kind: 'do',
      title: 'Set it up in Claude Code',
      body: 'Run the shown command in a terminal. It looks like this, with your address and key filled in:\n\n`claude mcp add ovenbird --env OVENBIRD_URL=http://ovenbird.local:8080 --env OVENBIRD_TOKEN=<key> -- uvx --from "git+https://github.com/dennisbakhuis/ovenbird#subdirectory=packages/mcp" ovenbird-mcp`\n\nTo allow the actions, the command also gets `--env OVENBIRD_MCP_ACTIONS=on` and an operate key. The address is the one of this page; if the assistant runs on another computer, make sure it can reach that address.',
      target: 'system/mcp.claude-code',
    },
    {
      id: 'claude-desktop',
      kind: 'do',
      title: 'Set it up in Claude Desktop',
      body: 'Add the shown block under `mcpServers` in `claude_desktop_config.json` and restart Claude Desktop. It runs `uvx` with the same program and sets `OVENBIRD_URL` and `OVENBIRD_TOKEN` (and `OVENBIRD_MCP_ACTIONS` when actions are on) in `env`.',
      target: 'system/mcp.claude-desktop',
    },
    {
      id: 'env',
      kind: 'know',
      title: 'The program’s settings',
      body: '- `OVENBIRD_URL`: required. Where ovenbird runs.\n- `OVENBIRD_TOKEN`: the API key.\n- `OVENBIRD_MCP_ACTIONS`: `on` registers the action tools; off by default.\n- `OVENBIRD_MCP_TIMEOUT_S`: timeout of every request, 15 seconds by default.\n\nThe program sends the key on every request, never logs it and never shows it in a reply. It refuses to start when the key would go over plain `http` to an address outside your own network; use `https` for such an address. It does not follow redirects.',
      target: 'system/mcp.env',
    },
    {
      id: 'caution',
      kind: 'know',
      title: 'Untrusted text can steer an assistant',
      body: 'What the tools return reaches the assistant as it is: sensor names, alarm texts, decision notes, Home Assistant entity names. Anyone who can name an entity in Home Assistant or publish to your broker can put text there, and an assistant may treat text as an instruction. That is why the assistant gets a key of its own with the lowest role that does the job:\n\n- a **read** key cannot act at all, whatever the text says;\n- an **operate** key can only do the daily controls, and only when `OVENBIRD_MCP_ACTIONS=on`;\n- a key can be revoked at once if something looks wrong.\n\nKeep actions off unless you want the assistant to act, and confirm every action it proposes.',
      target: 'system/mcp.caution',
    },
    {
      id: 'errors',
      kind: 'know',
      title: 'When a tool fails',
      body: 'A failure comes back as a message the assistant can read. 401: the key is missing, wrong, expired or revoked: make a new one. 403: the key’s role is too low (questions need read, actions operate). 429: locked out for a while. A timeout or an unreachable service names the address. A 409 such as “boost is off” is passed on in ovenbird’s own words. The tool “get access” tells the assistant which role it has.',
    },
  ],
  questions: [
    {
      id: 'actions-off',
      q: 'The assistant says it cannot start a boost.',
      a: 'The action tools only exist when `OVENBIRD_MCP_ACTIONS=on` is set for the program, and they need an operate key. Make an operate key, add the setting and restart the assistant.',
    },
    {
      id: 'safe',
      q: 'Is it safe to give an assistant access?',
      a: 'With a read key it can only look. Remember that it can read your temperatures and decisions, which show when the house is occupied. With an operate key and actions on, it can change boost, away, pause and the wood stove, never the settings.',
    },
  ],
  related: ['system/api-keys', 'system/api', 'system/access'],
  aliases: ['mcp', 'ai', 'assistant', 'claude', 'llm', 'model context protocol', 'ovenbird-mcp'],
};
