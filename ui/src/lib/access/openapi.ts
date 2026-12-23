export type Role = 'read' | 'operate' | 'admin';

export interface Parameter {
  name: string;
  in: string;
  required: boolean;
  type: string;
}

export interface Operation {
  id: string;
  method: string;
  path: string;
  group: string;
  summary: string;
  description: string;
  role: Role;
  parameters: Parameter[];
  body: string | null;
  response: string | null;
}

const PREFIX = '/api/v1/';
const METHODS = ['get', 'post', 'put', 'delete', 'patch'] as const;

const ADMIN_READS = [
  'auth/keys',
  'config/export',
  'config/signals',
  'audit',
  'diagnostics',
  'export/archive',
  'system/heishamon/settings',
];
const ADMIN_PREFIXES = ['archive/months/', 'archive/years/', 'archive/seasons/'];
const OPERATE = new Set([
  'POST config/validate',
  'POST config/preview',
  'POST replay',
  'POST replay/{job_id}/cancel',
  'POST control/pause',
  'POST control/resume',
  'POST control/stove',
  'POST control/boost',
  'DELETE control/boost',
  'PUT control/away',
  'DELETE control/away',
  'POST notifications/test',
]);
const ANY_ROLE_POSTS = new Set(['POST live/ticket']);

/**
 * The lowest role that may call an endpoint. The OpenAPI document does not carry it, so this
 * follows the role table of docs/api-v1.md.
 *
 * Parameters
 * ----------
 * method : str
 *     HTTP method in any case.
 * path : str
 *     Path relative to `/api/v1/`, with `{placeholders}`.
 */
export function roleOf(method: string, path: string): Role {
  const verb = method.toUpperCase();
  const key = `${verb} ${path}`;
  if (OPERATE.has(key)) return 'operate';
  if (ANY_ROLE_POSTS.has(key)) return 'read';
  if (path === 'auth/keys' || path.startsWith('auth/keys/')) return 'admin';
  if (verb === 'GET') {
    const admin = ADMIN_READS.includes(path) || ADMIN_PREFIXES.some((p) => path.startsWith(p));
    return admin ? 'admin' : 'read';
  }
  return 'admin';
}

interface Schema {
  type?: string;
  $ref?: string;
  anyOf?: Schema[];
  items?: Schema;
  enum?: unknown[];
}

function schemaName(schema: Schema | undefined): string {
  if (!schema) return '';
  if (schema.$ref) return schema.$ref.split('/').pop() ?? '';
  if (schema.anyOf) {
    const names = schema.anyOf.map(schemaName).filter((name) => name && name !== 'null');
    return names.join(' | ');
  }
  if (schema.type === 'array') return `${schemaName(schema.items) || 'any'}[]`;
  return schema.type ?? '';
}

function bodyName(body: unknown): string | null {
  const content = (body as { content?: Record<string, { schema?: Schema }> } | undefined)?.content;
  const first = content ? Object.values(content)[0] : undefined;
  return schemaName(first?.schema) || null;
}

function responseName(responses: unknown): string | null {
  const table = responses as Record<string, { content?: Record<string, { schema?: Schema }> }>;
  const ok = Object.entries(table ?? {}).find(([status]) => status.startsWith('2'));
  const first = ok?.[1].content ? Object.values(ok[1].content)[0] : undefined;
  return schemaName(first?.schema) || null;
}

/**
 * Every operation of an OpenAPI document, sorted by group, path and method. Anything that is not
 * an object with `paths` gives an empty list.
 */
export function parseOpenApi(doc: unknown): Operation[] {
  const paths = (doc as { paths?: Record<string, Record<string, unknown>> } | null)?.paths;
  if (!paths || typeof paths !== 'object') return [];
  const operations: Operation[] = [];
  for (const [full, item] of Object.entries(paths)) {
    const path = full.startsWith(PREFIX) ? full.slice(PREFIX.length) : full.replace(/^\//, '');
    const shared = (item['parameters'] as Record<string, unknown>[] | undefined) ?? [];
    for (const method of METHODS) {
      const op = item[method] as Record<string, unknown> | undefined;
      if (!op) continue;
      const listed = [...shared, ...((op['parameters'] as Record<string, unknown>[]) ?? [])];
      operations.push({
        id: `${method}:${full}`,
        method: method.toUpperCase(),
        path,
        group: path.split('/')[0] ?? path,
        summary: String(op['summary'] ?? ''),
        description: String(op['description'] ?? ''),
        role: roleOf(method, path),
        parameters: listed.map((p) => ({
          name: String(p['name']),
          in: String(p['in']),
          required: p['required'] === true,
          type: schemaName(p['schema'] as Schema),
        })),
        body: bodyName(op['requestBody']),
        response: responseName(op['responses']),
      });
    }
  }
  return operations.sort(
    (a, b) =>
      a.group.localeCompare(b.group) ||
      a.path.localeCompare(b.path) ||
      METHODS.indexOf(a.method.toLowerCase() as 'get') -
        METHODS.indexOf(b.method.toLowerCase() as 'get'),
  );
}

/**
 * The operations matching a search text (every word, in path, method, summary or description)
 * and an optional group.
 */
export function filterOperations(
  operations: Operation[],
  query: string,
  group: string | null = null,
): Operation[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return operations.filter((op) => {
    if (group !== null && op.group !== group) return false;
    const haystack = `${op.method} ${op.path} ${op.summary} ${op.description}`.toLowerCase();
    return words.every((word) => haystack.includes(word));
  });
}

/**
 * The groups of a list of operations, in order of first appearance.
 */
export function groupsOf(operations: Operation[]): string[] {
  return [...new Set(operations.map((op) => op.group))];
}
