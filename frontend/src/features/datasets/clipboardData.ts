export type ClipboardTable = {
  rows: string[][];
  json: boolean;
  /** Keep object-array JSON intact so large numeric literals are never reserialized. */
  originalJson?: string;
};
export const clipboardLimit = 2 * 1024 * 1024;
const cellWorkLimit = 1_000_000;

function checkWork(rows: number, columns: number) {
  if (rows * columns > cellWorkLimit) {
    throw new Error('This pasted table requires too much memory. Upload a file instead.');
  }
}

function delimiterFor(input: string): string {
  let quoted = false;
  for (let index = 0; index < input.length; index++) {
    const character = input[index];
    if (character === '"') {
      if (quoted && input[index + 1] === '"') index++;
      else quoted = !quoted;
    } else if (!quoted) {
      if (character === '\t') return '\t';
      if (character === '\r' || character === '\n') break;
    }
  }
  return ',';
}

// Keep the JSON spelling of numbers for IDs and decimal values. Validate the
// original syntax first so that an invalid numeric object key stays invalid.
function jsonCells(input: string): unknown {
  JSON.parse(input);
  const token = /"(?:\\[\s\S]|[^"\\])*"|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/g;
  return JSON.parse(input.replace(token, part => part.startsWith('"') ? part : '"' + part + '"'));
}

export function parseClipboard(text: string): ClipboardTable {
  if (new Blob([text]).size > clipboardLimit) {
    throw new Error('Pasted data must be smaller than 2 MiB. Use file upload for larger data.');
  }
  const input = text.replace(/^\uFEFF/, '').replace(/(?:\r?\n)+$/, '');
  if (!input.trim()) throw new Error('Paste a spreadsheet range, CSV, or JSON array.');
  const jsonInput = input.trimStart();
  if (jsonInput.startsWith('[') || jsonInput.startsWith('{')) {
    let value: unknown;
    try {
      value = jsonCells(jsonInput);
    } catch {
      throw new Error('Invalid JSON. Paste an array of objects or an array of rows.');
    }
    if (!Array.isArray(value) || !value.length) {
      throw new Error('JSON must be a non-empty array of objects or rows.');
    }
    if (value.length > 10001) throw new Error('Paste up to 10,000 data rows.');
    const scalar = (cell: unknown) => cell === null || ['string', 'number', 'boolean'].includes(typeof cell);
    if (value.every(row => Array.isArray(row))) {
      const width = value[0].length;
      checkWork(value.length, width);
      if (!value.every(row => row.length === width && row.every(scalar))) {
        throw new Error('JSON rows must have equal lengths and contain only scalar values.');
      }
      return validate(value.map(row => row.map((cell: unknown) => cell === null ? '' : String(cell))), false);
    }
    if (!value.every(row => row && typeof row === 'object' && !Array.isArray(row))) {
      throw new Error('JSON must contain consistently shaped objects or rows.');
    }
    if (value.length > 10000) throw new Error('Paste up to 10,000 data rows.');
    const columns = new Set<string>();
    for (const row of value) {
      for (const key of Object.keys(row)) {
        columns.add(key);
        if (!scalar(row[key])) throw new Error('Nested JSON values are not supported.');
      }
      // Check before expanding sparse objects into a rectangular preview model.
      checkWork(value.length + 1, columns.size);
    }
    if (!columns.size) throw new Error('JSON objects must have columns.');
    const names = [...columns];
    const rows = value.map(row => names.map(key => Object.hasOwn(row, key) && row[key] != null ? String(row[key]) : ''));
    return {...validate([names, ...rows], true), originalJson: jsonInput};
  }

  const delimiter = delimiterFor(input);
  const rows: string[][] = [];
  let row: string[] = [], cell = '', quoted = false, closed = false, cells = 0;
  const addCell = () => {
    if (++cells > cellWorkLimit) throw new Error('This pasted table requires too much memory. Upload a file instead.');
    row.push(cell);
    cell = '';
    closed = false;
  };
  const addRow = () => {
    if (rows.length >= 10001) throw new Error('Paste up to 10,000 data rows.');
    rows.push(row);
    row = [];
  };
  for (let index = 0; index < input.length; index++) {
    const character = input[index];
    if (quoted) {
      if (character === '"') {
        if (input[index + 1] === '"') { cell += '"'; index++; }
        else { quoted = false; closed = true; }
      } else cell += character;
      continue;
    }
    if (character === '"') {
      if (cell || closed) throw new Error('Invalid quoted CSV cell.');
      quoted = true;
    } else if (character === delimiter) addCell();
    else if (character === '\r' || character === '\n') {
      if (character === '\r' && input[index + 1] === '\n') index++;
      addCell();
      addRow();
    } else {
      if (closed) throw new Error('Unexpected text after a quoted CSV cell.');
      cell += character;
    }
  }
  if (quoted) throw new Error('A quoted CSV cell is incomplete.');
  addCell();
  addRow();
  return validate(rows, false);
}

function validate(rows: string[][], json: boolean): ClipboardTable {
  if (!rows.length || !rows[0].length) throw new Error('Paste a table with at least one column.');
  if (rows.some(row => row.length !== rows[0].length)) {
    throw new Error('Every row must have the same number of cells.');
  }
  return {rows, json};
}

export function clipboardIssue(table: ClipboardTable, header: boolean): string {
  const rows = table.rows;
  if (rows.length - (header ? 1 : 0) > 10000) return 'Paste up to 10,000 data rows.';
  if (header) {
    const names = rows[0].map(value => value.trim());
    if (names.some(value => !value) || new Set(names).size !== names.length) {
      return 'Column names must be non-empty and unique.';
    }
    if (rows.length < 2) return 'Add at least one data row after the column names.';
  }
  return '';
}

export function clipboardCsv(table: ClipboardTable, header: boolean): string {
  const issue = clipboardIssue(table, header);
  if (issue) throw new Error(issue);
  const rows = header
    ? [table.rows[0].map(value => value.trim()), ...table.rows.slice(1)]
    : [table.rows[0].map((_, index) => `Column ${index + 1}`), ...table.rows];
  return rows.map(row => row.map(cell => '"' + cell.replaceAll('"', '""') + '"').join(',')).join('\r\n');
}

export function clipboardFile(table: ClipboardTable, header: boolean, name: string): File {
  const issue = clipboardIssue(table, header);
  if (issue) throw new Error(issue);
  return table.originalJson
    ? new File([table.originalJson], `${name}.json`, {type: 'application/json'})
    : new File([clipboardCsv(table, header)], `${name}.csv`, {type: 'text/csv'});
}
