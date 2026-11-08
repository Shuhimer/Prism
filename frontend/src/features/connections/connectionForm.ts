export type ConnectionField = { key: string; label: string; type: 'text' | 'secret' | 'number' | 'lines' | 'json' | 'file'; required: boolean; placeholder: string };
export type ConnectionType = { kind: string; label: string; group: string; fields: ConnectionField[]; authentication: string };
export type Connection = { alias: string; kind: string; settings: Record<string, unknown>; credential_fields: string[]; enabled: boolean; timeout_seconds: number; revision: number; origin: 'managed' };
export type Draft = { alias: string; kind: string; values: Record<string, string>; stored: string[]; enabled: boolean; timeout: string; revision: number };
export function draftFor(row?: Connection, kind = 'postgres'): Draft {
  return { alias: row?.alias || '', kind: row?.kind || kind, values: Object.fromEntries(Object.entries(row?.settings || {}).map(([key, value]) => [key, Array.isArray(value) ? value.join('\n') : typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value)])), stored: row?.credential_fields || [], enabled: row?.enabled ?? true, timeout: String(row?.timeout_seconds || 60), revision: row?.revision || 0 };
}
export function connectionPayload(draft: Draft, type?: ConnectionType) {
  if (!type) throw new Error('Choose a connection type.');
  if (!/^[A-Za-z][A-Za-z0-9_-]{0,63}$/.test(draft.alias)) throw new Error('Use a name starting with a letter, followed by letters, numbers, _ or - (up to 64 characters).');
  const timeout = Number(draft.timeout);
  if (!Number.isInteger(timeout) || timeout < 1 || timeout > 3600) throw new Error('Timeout must be between 1 and 3600 seconds.');
  const settings: Record<string, unknown> = {}, secrets: Record<string, string> = {};
  for (const field of type.fields) {
    const value = draft.values[field.key] || '';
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
