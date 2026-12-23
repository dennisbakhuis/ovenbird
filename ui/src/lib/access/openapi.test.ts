import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { filterOperations, groupsOf, parseOpenApi, roleOf } from './openapi';

const DOC = JSON.parse(
  readFileSync(new URL('../../../../docs/openapi.json', import.meta.url), 'utf8'),
);
const OPERATIONS = parseOpenApi(DOC);

describe('parseOpenApi', () => {
  it('reads every operation, with the version prefix cut off the path', () => {
    expect(OPERATIONS.length).toBeGreaterThan(70);
    const keys = OPERATIONS.find((op) => op.method === 'POST' && op.path === 'auth/keys');
    expect(keys?.group).toBe('auth');
    expect(keys?.role).toBe('admin');
  });

  it('lists parameters with their place and whether they are required', () => {
    const alarms = OPERATIONS.find((op) => op.method === 'GET' && op.path === 'alarms');
    const limit = alarms?.parameters.find((p) => p.name === 'limit');
    expect(limit).toMatchObject({ in: 'query', required: false, type: 'integer' });
  });

  it('gives nothing for a document without paths', () => {
    expect(parseOpenApi(null)).toEqual([]);
    expect(parseOpenApi({})).toEqual([]);
  });
});

describe('roleOf', () => {
  it.each([
    ['GET', 'health', 'read'],
    ['GET', 'audit', 'admin'],
    ['GET', 'archive/months/{month}', 'admin'],
    ['POST', 'control/pause', 'operate'],
    ['DELETE', 'control/boost', 'operate'],
    ['POST', 'live/ticket', 'read'],
    ['PUT', 'config', 'admin'],
  ])('%s %s needs %s', (method, path, role) => {
    expect(roleOf(method, path)).toBe(role);
  });
});

describe('filterOperations', () => {
  it('matches every word in path, method, summary or description', () => {
    const found = filterOperations(OPERATIONS, 'post boost');
    expect(found.length).toBeGreaterThan(0);
    expect(found.every((op) => op.method === 'POST')).toBe(true);
    expect(found.some((op) => op.path === 'control/boost')).toBe(true);
  });

  it('narrows to a group and is case-insensitive', () => {
    const found = filterOperations(OPERATIONS, 'KEYS', 'auth');
    expect(found.length).toBeGreaterThan(0);
    expect(found.every((op) => op.group === 'auth')).toBe(true);
  });

  it('finds nothing for an unknown word', () => {
    expect(filterOperations(OPERATIONS, 'zzzqqq')).toEqual([]);
  });

  it('lists the groups once each', () => {
    const groups = groupsOf(OPERATIONS);
    expect(new Set(groups).size).toBe(groups.length);
    expect(groups).toContain('control');
  });
});
