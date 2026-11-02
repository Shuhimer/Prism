import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowRight, Check, FlaskConical, Info, Play, Sparkles } from 'lucide-react';
import { api, csvText, download, downloadJSON, number, post, waitJob } from './api';
import { methods } from './catalog';
import { chartOption, ChartView } from './ChartView';
import { Empty, Loading, SelectField, Table } from './components';
import type { AnalysisConfig, AnalysisMethod, AnalysisResult, Dataset, Job } from './types';

export function Analysis({ dataset, mining, onResult, initialMethod }: { dataset: Dataset | null; mining: boolean; onResult: (result: AnalysisResult | null) => void; initialMethod?: AnalysisMethod }) {
  const [config, setConfig] = useState<AnalysisConfig>({ method: initialMethod || (mining ? 'kmeans' : 'descriptive'), features: [], target: '', group: '', k: 3, eps: .7, min_samples: 5, contamination: .05, correlation: 'pearson', execution_mode: 'exact', sample_size: 50000 });
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [tableIndex, setTableIndex] = useState('0');
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);
  const numeric = dataset?.columns.filter(col => col.numeric) || [];
  useEffect(() => { setConfig(previous => ({ ...previous, features: dataset?.columns.filter(col => col.numeric).slice(0, 3).map(col => col.name) || [], target: dataset?.columns.filter(col => col.numeric).at(-1)?.name || '', group: dataset?.columns.find(col => !col.numeric && col.unique >= 2 && col.unique <= 20)?.name || '' })); setResult(null); onResult(null); }, [dataset?.id]);
  useEffect(() => { setConfig(previous => ({ ...previous, method: mining ? 'kmeans' : 'descriptive' })); setResult(null); onResult(null); }, [mining]);
  const option = useMemo(() => result?.plot ? chartOption({ kind: result.plot.kind, color: '#6c5ce7', x: config.method === 'pca' ? 'PC1' : config.features[0], y: config.method === 'pca' ? 'PC2' : config.features[1] }, result.plot) : null, [result]);
  const change = <K extends keyof AnalysisConfig>(key: K, value: AnalysisConfig[K]) => { setConfig({ ...config, [key]: value, ...(key === 'method' && value === 'regression' ? { features: config.features.filter(col => col !== config.target) } : {}) }); setResult(null); onResult(null); };
  async function execute() {
    if (!dataset || !config.features.length) return;
    const controller = new AbortController(); pending.current?.abort(); pending.current = controller;
    setBusy(true); setError(''); setResult(null); onResult(null);
    try {
      const initial = await api<Job>(`/datasets/${dataset.id}/analysis?background=true`, { ...post(config), signal: controller.signal });
      const job = await waitJob(initial, undefined, controller.signal);
      const value = job.result?.analysis;
      if (!value) throw new Error('분석 결과를 읽을 수 없습니다.');
      if (controller.signal.aborted) return;
      setResult(value); onResult(value); setTableIndex('0');
    } catch (error) { if (!controller.signal.aborted) setError(error instanceof Error ? error.message : '분석 실패'); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }
  const method = methods.find(item => item.method === config.method)!;
  const selectedTable = result?.tables[+tableIndex];
  return <div className="analysis-layout"><div className="analysis-main"><section className="panel"><div className="section-heading"><div><span className="step">01</span><h2>{mining ? '마이닝 알고리즘' : '통계 분석 방법'}</h2></div><span className="badge neutral">{mining ? 'MACHINE LEARNING' : 'STATISTICAL ANALYSIS'}</span></div><div className="method-grid">{methods.filter(item => item.mining === mining).map(item => <button className={`method-card ${config.method === item.method ? 'selected' : ''}`} key={item.method} disabled={busy} onClick={() => change('method', item.method)}><item.icon size={21} /><span><strong>{item.label}</strong><small>{item.desc}</small></span>{config.method === item.method && <Check size={15} />}</button>)}</div></section>
      <section className="panel analysis-results"><div className="section-heading"><div><FlaskConical size={18} /><h2>분석 결과</h2>{result && <span className="badge">완료</span>}</div>{result && <button className="text-button" onClick={() => downloadJSON(result, `${config.method}-result.json`)}>JSON 내보내기 <ArrowRight size={13} /></button>}</div>
        {busy ? <Loading text="선택한 변수로 분석을 실행하고 있습니다…" /> : error ? <div className="inline-error" role="alert"><Info size={22} /><h3>분석 조건을 확인해 주세요</h3><p>{error}</p></div> : !result ? <Empty title="데이터에서 새로운 인사이트를 발견하세요">분석 방법과 변수를 선택하고 분석 실행을 누르세요.</Empty> : <><div className="analysis-meta"><span><b>{number(result.source_rows)}</b> 전체 행</span><span><b>{number(result.used_rows)}</b> 사용 행</span><span><b>{number(result.dropped_rows)}</b> 제외 행</span></div>{result.metrics.length > 0 && <div className="analysis-metrics">{result.metrics.map(metric => <div key={metric.label}><span>{metric.label}</span><strong>{number(metric.value)}</strong></div>)}</div>}{option && <ChartView option={option} />}<div className="analysis-notes">{result.notes.map(note => <p key={note}><Info size={13} />{note}</p>)}</div></>}
      </section>
      {result && result.tables.length > 0 && <section className="panel"><div className="section-heading"><div><h2>결과 테이블</h2><select aria-label="분석 결과 테이블" value={tableIndex} onChange={event => setTableIndex(event.target.value)}>{result.tables.map((table, index) => <option key={index} value={index}>{table.title}</option>)}</select></div>{selectedTable && <button className="text-button" onClick={() => download(csvText(selectedTable.rows, selectedTable.columns), `${config.method}-${tableIndex}.csv`, 'text/csv')}>선택 테이블 CSV 내보내기 <ArrowRight size={13} /></button>}</div>{selectedTable && <Table columns={selectedTable.columns} rows={selectedTable.rows} />}</section>}
    </div>
    <aside className="config-panel panel"><div className="config-title"><Sparkles size={17} /><h2>분석 설정</h2></div><div className="config-section"><span className="config-label">{method.label}</span><p className="small-note">{method.desc}</p><span className="config-label">수치형 변수 선택 ({config.features.length})</span><div className="feature-list">{numeric.map(col => <label key={col.name}><input type="checkbox" checked={config.features.includes(col.name)} disabled={busy || (config.features.length >= 30 && !config.features.includes(col.name))} onChange={event => change('features', event.target.checked ? [...config.features, col.name] : config.features.filter(name => name !== col.name))} /><span># {col.name}</span></label>)}</div></div>
      <div className="config-section"><SelectField label="처리 범위" value={config.execution_mode || 'exact'} onChange={value => change('execution_mode', value as 'exact' | 'sample')} options={[{ value: 'exact', label: '전체 데이터 · 백엔드 처리' }, { value: 'sample', label: '명시적 표본 · 모델 학습' }]} />{config.execution_mode === 'sample' && <label className="field"><span>표본 행 수 (최대 100,000)</span><input type="number" min="5" max="100000" value={config.sample_size || 50000} onChange={event => change('sample_size', +event.target.value)} /></label>}{dataset && dataset.rows > 100000 && <p className="small-note">대용량 K-Means/PCA는 배치 스트리밍을 사용합니다. DBSCAN·Isolation Forest·Spearman은 표본 모드를 선택하세요.</p>}{['ttest', 'anova'].includes(config.method) && <><SelectField label="집단 구분 열" value={config.group} onChange={value => change('group', value)} options={(dataset?.columns || []).filter(col => !col.numeric).map(col => ({ value: col.name, label: `${col.name} (${col.unique}집단)` }))} /><p className="small-note">첫 번째로 선택된 수치형 변수를 검정합니다. t 검정은 정확히 두 집단이 필요합니다.</p></>}
        {config.method === 'regression' && <><SelectField label="목표 변수 (Y)" value={config.target} onChange={value => { setConfig({ ...config, target: value, features: config.features.filter(col => col !== value) }); setResult(null); onResult(null); }} options={numeric.map(col => ({ value: col.name, label: col.name }))} /><p className="small-note">설명 변수에서 목표 변수를 해제해 주세요. 20행 이상이면 25% 홀드아웃으로 평가합니다.</p></>}
        {config.method === 'correlation' && <SelectField label="상관계수" value={config.correlation} onChange={value => change('correlation', value as 'pearson' | 'spearman')} options={[{ value: 'pearson', label: 'Pearson · 선형 상관' }, { value: 'spearman', label: 'Spearman · 순위 상관' }]} />}
        {config.method === 'kmeans' && <label className="field"><span>군집 수 (K)</span><input type="number" min="2" max="12" value={config.k} onChange={event => change('k', +event.target.value)} /></label>}
        {config.method === 'dbscan' && <><label className="field"><span>이웃 거리 (eps)</span><input type="number" min="0.01" max="20" step=".1" value={config.eps} onChange={event => change('eps', +event.target.value)} /></label><label className="field"><span>최소 이웃 수</span><input type="number" min="2" max="100" value={config.min_samples} onChange={event => change('min_samples', +event.target.value)} /></label><p className="small-note">10,000행 이하에서 실행할 수 있습니다.</p></>}
        {config.method === 'isolation_forest' && <label className="field"><span>예상 이상치 비율</span><input type="number" min="0.001" max="0.5" step="0.01" value={config.contamination} onChange={event => change('contamination', +event.target.value)} /></label>}
        {mining && <div className="tip"><Info size={15} /><p>변수를 표준화하고 결측 행을 제외합니다. 결과에는 사용 행 수와 모델 매개변수를 표시합니다.</p></div>}
      </div><div className="save-chart"><button className="button primary full" onClick={execute} disabled={busy || !dataset || !config.features.length}><Play size={15} />{busy ? '분석 중…' : '분석 실행'}</button></div>
    </aside>
  </div>;
}
