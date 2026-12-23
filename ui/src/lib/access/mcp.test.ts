import { describe, expect, it } from 'vitest';
import { MCP_TOOLS, absolute, claudeCodeCommand, claudeDesktopConfig, serviceUrl } from './mcp';

const SETUP = { url: 'http://ovenbird.local:8080', token: 'ovb_secretsecret', actions: false };

describe('claudeCodeCommand', () => {
  it('fills the address and the key and leaves the actions out', () => {
    const command = claudeCodeCommand(SETUP);
    expect(command).toContain('--env OVENBIRD_URL=http://ovenbird.local:8080');
    expect(command).toContain('--env OVENBIRD_TOKEN=ovb_secretsecret');
    expect(command).not.toContain('OVENBIRD_MCP_ACTIONS');
    expect(command.endsWith('ovenbird-mcp')).toBe(true);
    expect(command).toContain('uvx --from "git+https://github.com/dennisbakhuis/ovenbird');
  });

  it('adds the actions flag for an operate key', () => {
    expect(claudeCodeCommand({ ...SETUP, actions: true })).toContain(
      '--env OVENBIRD_MCP_ACTIONS=on',
    );
  });
});

describe('claudeDesktopConfig', () => {
  it('is valid JSON with the environment filled in', () => {
    const config = JSON.parse(claudeDesktopConfig(SETUP));
    const server = config.mcpServers.ovenbird;
    expect(server.command).toBe('uvx');
    expect(server.args.at(-1)).toBe('ovenbird-mcp');
    expect(server.env).toEqual({
      OVENBIRD_URL: 'http://ovenbird.local:8080',
      OVENBIRD_TOKEN: 'ovb_secretsecret',
    });
  });

  it('adds the actions flag when asked', () => {
    const config = JSON.parse(claudeDesktopConfig({ ...SETUP, actions: true }));
    expect(config.mcpServers.ovenbird.env.OVENBIRD_MCP_ACTIONS).toBe('on');
  });
});

describe('addresses', () => {
  it('takes the folder of the page without a trailing slash', () => {
    expect(serviceUrl('http://host:8080/')).toBe('http://host:8080');
    expect(serviceUrl('https://h.example/ovenbird/index.html#/advanced')).toBe(
      'https://h.example/ovenbird',
    );
  });

  it('makes a reported path absolute', () => {
    expect(absolute('api/v1/ws', 'http://host:8080/')).toBe('http://host:8080/api/v1/ws');
  });
});

describe('the tool catalogue', () => {
  it('has read tools and action tools', () => {
    expect(MCP_TOOLS.some((tool) => tool.kind === 'read')).toBe(true);
    expect(MCP_TOOLS.some((tool) => tool.kind === 'action')).toBe(true);
  });
});
