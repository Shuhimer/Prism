import {useMemo, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {ClipboardPaste, FileUp, Upload, Database} from 'lucide-react';
import {t, tx} from '../../i18n';
import {useDialogFocus} from '../../useDialogFocus';
import {clipboardFile, clipboardIssue, parseClipboard} from './clipboardData';

type ImportProps = {
  busy: boolean;
  onFile: (file: File) => Promise<true | string>;
};

export function FileClipboardImport({busy, onFile, firstDataset, onUpload, onConnect}: ImportProps & {firstDataset?: boolean; onUpload?: () => void; onConnect?: () => void}) {
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState('');
  const [paste, setPaste] = useState(false);
  const depth = useRef(0);

  return <section
    className={`management-import${firstDataset ? ' management-import-first' : ''}`}
    data-dragging={dragging}
    aria-label={t('File and clipboard import')}
    onDragEnter={event => {
      if (!event.dataTransfer.types.includes('Files')) return;
      event.preventDefault();
      depth.current++;
      setDragging(true);
    }}
    onDragLeave={() => {
      depth.current = Math.max(0, depth.current - 1);
      if (!depth.current) setDragging(false);
    }}
    onDragOver={event => {
      if (!event.dataTransfer.types.includes('Files')) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = busy ? 'none' : 'copy';
    }}
    onDrop={async event => {
      if (!event.dataTransfer.types.includes('Files')) return;
      event.preventDefault();
      depth.current = 0;
      setDragging(false);
      if (busy) return;
      if (event.dataTransfer.files.length !== 1) {
        setError(t('Drop one file at a time.'));
        return;
      }
      setError('');
      const result = await onFile(event.dataTransfer.files[0]);
      if (result !== true) setError(result);
    }}
  >
    {firstDataset && <h2>{t('첫 번째 데이터를 불러오세요')}</h2>}
    <FileUp size={22} className="drop-file-icon" aria-hidden="true"/>
    <div className="drop-file-hint">
      <strong>{t('Drop a data file here')}</strong>
      <small>{t('CSV, JSON, JSONL, Parquet and Excel · one file up to 5 GiB')}</small>
    </div>
    <div className="management-import-actions">
    {firstDataset && <button type="button" className="button primary" disabled={busy} onClick={onUpload}><Upload size={16} aria-hidden="true"/>{t('Upload data')}</button>}
    <button type="button" className="button" disabled={busy} onClick={() => setPaste(true)}>
      <ClipboardPaste size={16} aria-hidden="true"/>{t('Paste data')}
    </button>
    {firstDataset && <button type="button" className="button" disabled={busy} aria-haspopup="dialog" onClick={onConnect}><Database size={16} aria-hidden="true"/>{t('Import / Connect')}</button>}
    </div>
    {error && <p role="alert">{error}</p>}
    {paste && <PasteDialog busy={busy} close={() => setPaste(false)} onFile={onFile}/>}
  </section>;
}

function PasteDialog({busy, close, onFile}: ImportProps & {close: () => void}) {
  const [text, setText] = useState('');
  const [header, setHeader] = useState(true);
  const [name, setName] = useState(t('Pasted data'));
  const [error, setError] = useState('');
  const submitting = useRef(false);
  const focus = useDialogFocus(() => { if (!busy && !submitting.current) close(); });
  const parsed = useMemo(() => {
    if (!text) return {table: null, error: ''};
    try {
      return {table: parseClipboard(text), error: ''};
    } catch (reason) {
      return {table: null, error: reason instanceof Error ? reason.message : String(reason)};
    }
  }, [text]);
  const table = parsed.table;
  const firstHeader = !!table?.json || header;
  const validation = useMemo(() => table ? clipboardIssue(table, firstHeader) : '', [table, firstHeader]);
  const issue = parsed.error || validation;
  const valid = !!table && !issue;
  const previewColumns = 12;
  const firstDataRow = firstHeader ? 1 : 0;
  const columnNames = table
    ? (firstHeader ? table.rows[0].slice(0, previewColumns) : table.rows[0].slice(0, previewColumns).map((_, index) => `${t('Column')} ${index + 1}`))
    : [];

  async function submit() {
    if (!table || !valid || busy || submitting.current) return;
    submitting.current = true;
    setError('');
    try {
      const file = clipboardFile(table, firstHeader, name.trim() || t('Pasted data'));
      const result = await onFile(file);
      if (result === true) close();
      else setError(result);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      submitting.current = false;
    }
  }

  return createPortal(<div className="modal-backdrop">
    <section ref={focus} tabIndex={-1} className="modal panel clipboard-import-dialog" role="dialog" aria-modal="true" aria-labelledby="clipboard-import-title">
      <h2 id="clipboard-import-title">{t('Paste data')}</h2>
      <p>{t('Paste a spreadsheet range, CSV, or a JSON array. Up to 2 MiB and 10,000 data rows.')}</p>
      <label className="field">
        <span>{t('Copied data')}</span>
        <textarea rows={7} value={text} disabled={busy} onChange={event => { setText(event.target.value); setError(''); }}/>
      </label>
      <label>
        <input type="checkbox" checked={firstHeader} disabled={busy || !!table?.json} onChange={event => setHeader(event.target.checked)}/>
        {t('First row contains column names')}
      </label>
      {table && <>
        <p>{t('Preview')} · {table.rows.length - firstDataRow} {t('rows')} · {table.rows[0].length} {t('columns')}</p>
        {table.rows[0].length > previewColumns && <p className="small-note">{tx('Showing the first {0} columns. All columns will be imported.', [previewColumns])}</p>}
        <div className="clipboard-preview" tabIndex={0}>
          <table>
            <thead><tr>{columnNames.map((cell, index) => <th key={index} scope="col">{cell}</th>)}</tr></thead>
            <tbody>{table.rows.slice(firstDataRow, firstDataRow + 5).map((row, index) => <tr key={index}>
              {row.slice(0, previewColumns).map((cell, column) => <td key={column}>{cell}</td>)}
            </tr>)}</tbody>
          </table>
        </div>
      </>}
      <label className="field">
        <span>{t('Dataset name')}</span>
        <input value={name} maxLength={100} disabled={busy} onChange={event => setName(event.target.value)}/>
      </label>
      {issue && <p role="alert">{t(issue)}</p>}
      {error && <p role="alert">{error}</p>}
      <div className="button-row">
        <button type="button" className="button primary" disabled={!valid || busy} onClick={() => void submit()}>{t(busy ? 'Importing…' : 'Import dataset')}</button>
        <button type="button" className="button" disabled={busy} onClick={close}>{t('Cancel')}</button>
      </div>
    </section>
  </div>, document.body);
}
