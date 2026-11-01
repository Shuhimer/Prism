import { useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import './style.css';

type Cell = string | number | null;
type Result = {
  rows: number;
  columns: { name: string; dtype: string; missing: number }[];
  summary: { column: string; count: number; mean: number | null; min: number | null; max: number | null }[];
  preview: Record<string, Cell>[];
};
const format = (value: number | null) => value === null ? '—' : value.toLocaleString('ko-KR', { maximumFractionDigits: 2 });

function App() {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [metric, setMetric] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function analyze(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError('');
    setResult(null);
    try {
      if (file.size > 5 * 1024 * 1024) throw new Error('CSV 파일은 5 MiB 이하여야 합니다.');
      const body = new FormData();
      body.append('file', file);
      const response = await fetch('/api/analyze', { method: 'POST', body });
      if (!response.ok) {
        let message = '분석 요청에 실패했습니다. API 서버 상태를 확인해 주세요.';
        try {
          const payload = await response.json();
          if (typeof payload.detail === 'string') message = payload.detail;
        } catch { /* Non-JSON proxy errors use the default message. */ }
        throw new Error(message);
      }
      const data: Result = await response.json();
      setResult(data);
      setMetric(data.summary[0]?.column ?? '');
    } catch (error) {
      setError(error instanceof Error ? error.message : '분석에 실패했습니다.');
    } finally {
      setBusy(false);
    }
  }

  return <main>
    <header><span className="eyebrow">DATA WORKSPACE · DEVELOPMENT STARTER</span>
      <h1>데이터를 이해하는 첫걸음</h1>
      <p>CSV를 업로드하고 데이터 구조, 기초 통계, 수치 변화를 확인하세요.</p>
    </header>
    <section aria-labelledby="upload-title">
      <h2 id="upload-title">데이터 불러오기</h2>
      <form onSubmit={analyze}>
        <label htmlFor="csv">UTF-8 CSV 파일</label>
        <input id="csv" type="file" accept=".csv,text/csv" disabled={busy} onChange={event => setFile(event.target.files?.[0] ?? null)} required />
        <button disabled={!file || busy}>{busy ? '분석 중…' : '데이터 분석'}</button>
      </form>
      <p className="hint">최대 5 MiB · 50,000행 · 100열. 업로드한 파일은 분석 후 보관하지 않습니다.</p>
      <p role="status" aria-live="polite">{busy ? '데이터를 분석하고 있습니다.' : result ? `${result.rows.toLocaleString()}행 분석 완료` : ''}</p>
      {error && <p role="alert" className="error">{error}</p>}
    </section>
    {result && <>
      <div className="stats"><section><span>데이터 행</span><strong>{result.rows.toLocaleString()}</strong></section>
        <section><span>전체 열</span><strong>{result.columns.length}</strong></section>
        <section><span>수치형 열</span><strong>{result.summary.length}</strong></section></div>
      <section><h2>수치형 데이터 변화</h2>
        {result.summary.length > 0 ? <>
          <label htmlFor="metric">분석할 열 </label>
          <select id="metric" value={metric} onChange={event => setMetric(event.target.value)}>{result.summary.map(item => <option key={item.column}>{item.column}</option>)}</select>
          <p className="hint">행 순서 기준 · 처음 100행 표시 · 결측값은 선을 연결하지 않습니다.</p>
          <div className="chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={result.preview.map((row, index) => ({ row: index + 1, value: row[metric] }))}>
            <CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="row" /><YAxis width={90} /><Tooltip />
            <Line type="linear" dataKey="value" name={metric} stroke="#2563eb" dot={false} strokeWidth={2} />
          </LineChart></ResponsiveContainer></div>
        </> : <p>수치형 열이 없어 차트를 표시할 수 없습니다.</p>}
      </section>
      <section><h2>기초 통계</h2><div className="table-wrap"><table><thead><tr><th>열</th><th>유효 수치</th><th>평균</th><th>최솟값</th><th>최댓값</th></tr></thead>
        <tbody>{result.summary.map(item => <tr key={item.column}><th>{item.column}</th><td>{item.count}</td><td>{format(item.mean)}</td><td>{format(item.min)}</td><td>{format(item.max)}</td></tr>)}</tbody></table></div>
        <p className="hint">통계는 전체 행의 유한한 수치로 계산합니다.</p>
      </section>
      <section><h2>데이터 구조</h2><div className="table-wrap"><table><thead><tr><th>열</th><th>자료형</th><th>결측값 수</th></tr></thead>
        <tbody>{result.columns.map(column => <tr key={column.name}><th>{column.name}</th><td>{column.dtype}</td><td>{column.missing}</td></tr>)}</tbody></table></div></section>
      <section><h2>데이터 미리보기</h2><p className="hint">처음 100행</p><div className="table-wrap"><table><thead><tr>{result.columns.map(column => <th key={column.name}>{column.name}</th>)}</tr></thead>
        <tbody>{result.preview.map((row, index) => <tr key={index}>{result.columns.map(column => <td key={column.name}>{row[column.name] === null ? '—' : String(row[column.name])}</td>)}</tr>)}</tbody></table></div></section>
    </>}
    <footer>로컬 개발용 기본 예제 · React + FastAPI + pandas</footer>
  </main>;
}

createRoot(document.getElementById('root')!).render(<App />);
