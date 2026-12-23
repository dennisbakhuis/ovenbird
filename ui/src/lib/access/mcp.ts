import catalogue from '$lib/mcp/tools.gen.json';

export interface McpTool {
  name: string;
  kind: 'read' | 'action';
  read_only: boolean;
  role: string;
  description: string;
  parameters: unknown[];
}

export interface McpEnvVar {
  name: string;
  required: boolean;
  default: string | null;
  description: string;
}

export const MCP_TOOLS = catalogue.tools as McpTool[];
export const MCP_ENV = catalogue.environment as McpEnvVar[];

export const MCP_SOURCE = 'git+https://github.com/dennisbakhuis/ovenbird#subdirectory=packages/mcp';

export interface McpSetup {
  url: string;
  token: string;
  actions: boolean;
}

/**
 * The `claude mcp add` command for Claude Code with the address and key filled in.
 */
export function claudeCodeCommand({ url, token, actions }: McpSetup): string {
  const lines = [
    'claude mcp add ovenbird \\',
    `  --env OVENBIRD_URL=${url} \\`,
    `  --env OVENBIRD_TOKEN=${token} \\`,
  ];
  if (actions) lines.push('  --env OVENBIRD_MCP_ACTIONS=on \\');
  lines.push(`  -- uvx --from "${MCP_SOURCE}" ovenbird-mcp`);
  return lines.join('\n');
}

/**
 * The `mcpServers` entry for `claude_desktop_config.json` with the address and key filled in.
 */
export function claudeDesktopConfig({ url, token, actions }: McpSetup): string {
  const env: Record<string, string> = { OVENBIRD_URL: url, OVENBIRD_TOKEN: token };
  if (actions) env['OVENBIRD_MCP_ACTIONS'] = 'on';
  return JSON.stringify(
    {
      mcpServers: {
        ovenbird: { command: 'uvx', args: ['--from', MCP_SOURCE, 'ovenbird-mcp'], env },
      },
    },
    null,
    2,
  );
}

/**
 * This ovenbird's address as an assistant on another machine would use it: the origin and
 * folder of the page, without a trailing slash.
 */
export function serviceUrl(href: string): string {
  const url = new URL('.', href);
  return `${url.origin}${url.pathname}`.replace(/\/+$/, '');
}

/**
 * An address from a path the service reports, relative to the page.
 */
export function absolute(path: string, href: string): string {
  return new URL(path, href).toString();
}
