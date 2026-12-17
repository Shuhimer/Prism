export type ConnectionField = { key: string; label: string; type: 'text' | 'secret' | 'number' | 'lines' | 'json' | 'file'; required: boolean; placeholder: string; default_value?: number | string };
export type ConnectionType = { driver_available?: boolean; kind: string; label: string; group: string; fields: ConnectionField[]; authentication: string };
export type Connection = { alias: string; kind: string; settings: Record<string, unknown>; credential_fields: string[]; enabled: boolean; timeout_seconds: number; revision: number; origin: 'managed' };
export const DEFAULT_CONNECTION_TIMEOUT = 60;
export function connectionTimeout(value: string): number {
  const timeout = value.trim() ? Number(value) : DEFAULT_CONNECTION_TIMEOUT;
  if (!Number.isInteger(timeout) || timeout < 1 || timeout > 3600) throw new Error('Timeout must be between 1 and 3600 seconds.');
  return timeout;
}
export function connectionPlaceholder(field: ConnectionField): string {
  return field.default_value === undefined ? field.placeholder : String(field.default_value);
}
export type RestResource = {name:string;path:string};
export type Draft = { restResources?:RestResource[]; alias: string; kind: string; values: Record<string, string>; stored: string[]; enabled: boolean; timeout: string; revision: number };
// Legacy settings may contain extra resource mappings. Keep their raw editor
// so saving another field never discards those mappings.
function editableResources(row: Connection | undefined, kind: string): RestResource[] | undefined {
  if (kind !== 'rest') return undefined;
  if (!row) return [{name: '', path: ''}];
  const {resources, tables} = row.settings;
  if (!resources || typeof resources !== 'object' || Array.isArray(resources) || !Array.isArray(tables)) return undefined;
  const paths = resources as Record<string, unknown>;
  if (Object.keys(paths).length !== tables.length || !tables.every(name =>
    typeof name === 'string' && Object.hasOwn(paths, name) && typeof paths[name] === 'string'
  )) return undefined;
  return tables.map(name => ({name, path: paths[name] as string}));
}

export function draftFor(row?: Connection, kind = 'postgres'): Draft {
  const restResources = editableResources(row, row?.kind ?? kind);
  return { restResources, alias: row?.alias || '', kind: row?.kind || kind, values: Object.fromEntries(Object.entries(row?.settings || {}).map(([key, value]) => [key, Array.isArray(value) ? value.join('\n') : typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value)])), stored: row?.credential_fields || [], enabled: row?.enabled ?? true, timeout: row ? String(row.timeout_seconds ?? DEFAULT_CONNECTION_TIMEOUT) : '', revision: row?.revision || 0 };
}
/** Switching source type resets source fields while retaining connection-level choices. */
export function draftWithKind(draft:Draft,kind:string):Draft {
  if(!kind||kind===draft.kind||draft.revision)return draft;
  return {...draftFor(undefined,kind),alias:draft.alias,enabled:draft.enabled,timeout:draft.timeout};
}
export function connectionPayload(draft: Draft, type?: ConnectionType) {
  if (!type) throw new Error('Choose a connection type.');
  if (!/^[A-Za-z][A-Za-z0-9_-]{0,63}$/.test(draft.alias)) throw new Error('Use a name starting with a letter, followed by letters, numbers, _ or - (up to 64 characters).');
  const timeout = connectionTimeout(draft.timeout);
  let values=draft.values;
  if(draft.kind==='rest'&&draft.restResources){
    const rows=draft.restResources.map(row=>({name:row.name.trim(),path:row.path.trim()}));
    if(!rows.length||rows.some(row=>!row.name||!row.path))throw new Error('Enter a name and path for each API resource.');
    if(new Set(rows.map(row=>row.name)).size!==rows.length)throw new Error('API resource names must be unique.');
    if(rows.some(row=>!row.path.startsWith('/')||row.path.startsWith('//')||row.path.includes('://')||row.path.split('/').includes('..')||/[?#]/.test(row.path)))throw new Error('Use relative resource paths without query strings or parent traversal.');
    values={...values,tables:rows.map(row=>row.name).join('\n'),resources:JSON.stringify(Object.fromEntries(rows.map(row=>[row.name,row.path])))};
  }
  const settings: Record<string, unknown> = {}, secrets: Record<string, string> = {};
  for (const field of type.fields) {
    const value = values[field.key] || '';
    if (field.required && !value.trim() && !(field.type === 'secret' && draft.stored.includes(field.key))) throw new Error('Complete the required fields.');
    if (!value.trim()) continue;
    if(value.length>(field.type==='secret'?16384:field.type==='lines'||field.type==='json'?64000:4096))throw new Error('Connection field exceeds the supported length.');
    if (field.type === 'secret') { secrets[field.key] = value; continue; }
    if (field.type === 'json') {
      try { const parsed: unknown = JSON.parse(value); if (!parsed || Array.isArray(parsed) || typeof parsed !== 'object') throw Error(); settings[field.key] = parsed; }
      catch { throw new Error('Advanced settings must be a valid JSON object.'); }
    } else if (field.type === 'lines') settings[field.key] = value.split('\n').map(v => v.trim()).filter(Boolean);
    else if (field.type === 'number') { const n = Number(value); if (!Number.isSafeInteger(n) || n < 1 || (field.key==='port'&&n>65535)) throw new Error(field.key==='port'?'Port must be between 1 and 65535.':'Enter a positive whole number.'); settings[field.key] = n; }
    else settings[field.key] = value.trim();
  }
  return { alias: draft.alias, kind: draft.kind, enabled: draft.enabled, timeout_seconds: timeout, revision: draft.revision, settings, secrets };
}
