import { useLocale, t, tr, tx } from './i18n';
import { useDatasetVersion } from './DatasetVersions';
import { MethodPicker } from './MethodPicker';
import { chartPickerItems } from './pickerCatalog';
import { DatasetTable } from './features/tables/DatasetTable';
import { useEffect, useMemo, useState } from 'react';
import { ArrowDownToLine, Check, ChevronDown, Filter, Plus, Settings2, SlidersHorizontal } from 'lucide-react';
import { api, number, post } from './api';
import { ChartView, exportImage, type ChartInstance } from './features/charts/ChartView';
import { chartOption } from './features/charts/localizedChartOptions';
import { Empty, Loading, SelectField } from './components';
import type { Board, ChartConfig, ChartKind, ChartResult, Dataset } from './types';

export function Builder({ dataset, config, setConfig, onSave, boards, boardId, setBoardId, editing, onChart }: { dataset: Dataset | null; config: ChartConfig; setConfig: (config: ChartConfig) => void; onSave: () => void; boards: Board[]; boardId: string; setBoardId: (id: string) => void; editing: boolean; onChart: (chart: ChartInstance | null) => void }) {
  const dataVersion = useDatasetVersion(dataset?.id || '');
  const [result, setResult] = useState<ChartResult | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [chart, setChart] = useState<ChartInstance | null>(null);
  const [imageMenu, setImageMenu] = useState(false);
  const [tableVisible, setTableVisible] = useState(true);
  const change = <K extends keyof ChartConfig>(key: K, value: ChartConfig[K]) => setConfig({ ...config, [key]: value });
  useEffect(() => {
    if (!dataset) return;
    const controller = new AbortController();
    setLoading(true); setError(''); setResult(null);
    const timer = setTimeout(() => {
      api<ChartResult>(`/datasets/${dataset.id}/chart`, { ...post(config), signal: controller.signal }).then(value => { if (!controller.signal.aborted) setResult(value); }).catch(error => { if (!controller.signal.aborted) setError(error.message); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    }, 250);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [dataset?.id, dataVersion, config]);
  const language=useLocale();
  const option = useMemo(() => result && result.kind === config.kind ? chartOption(config, result) : null, [config, result,language]);
  const temporal = (dtype: string) => /^(DATE$|TIMESTAMP)/i.test(dtype);
  const choices = (numeric = false, allowTime = false) => (dataset?.columns || []).filter(col => !numeric || col.numeric || (allowTime && temporal(col.dtype))).map(col => ({ value: col.name, label: `${col.numeric ? '# ' : temporal(col.dtype) ? t("시간 ") : 'Aa '}${col.name}` }));
  const noX = ['histogram', 'heatmap'].includes(config.kind);
  return <div className="builder-layout">
    <div className="builder-main">
      <section className="panel chart-selector"><div className="section-heading"><div><span className="step">01</span><h2>{t("시각화 유형")}</h2><span className="muted">{t("데이터에 맞는 차트를 선택하세요")}</span></div><span className="badge neutral">{t("16개 유형")}</span></div>
        <MethodPicker title={t("차트 유형")} items={chartPickerItems} value={config.kind} onChange={id => {
          const kind = id as ChartKind;
          const numeric = dataset?.columns.filter(c => c.numeric) || [];
          const scatter = ['scatter', 'bubble'].includes(kind);
          const category = dataset?.columns.find(c => !c.numeric && c.unique <= 30)?.name || dataset?.columns.find(c => !c.numeric)?.name || config.x;
          const nextX = scatter ? dataset?.columns.some(c => c.name === config.x && (c.numeric || temporal(c.dtype))) ? config.x : numeric.find(c => c.name !== config.y)?.name || numeric[0]?.name || '' : numeric.some(c => c.name === config.x) ? category : config.x;
          setConfig({ ...config, kind: kind, x: nextX, title: `${chartPickerItems.find(item => item.id === kind)?.label || kind} · ${config.y || t("새 차트")}` });
        }} />
      </section>
      <section className="panel chart-preview"><div className="preview-heading"><div><div className="tiny-label">{t("설정 미리보기")}</div><h2>{config.title || t("제목 없는 차트")}</h2></div><div className="preview-actions"><span className="badge"><span className="status-dot" />{t("미리보기")}</span><div className="dropdown"><button className="icon-button" aria-label={t("차트 이미지 내보내기")} onClick={() => setImageMenu(!imageMenu)} disabled={!result}><ArrowDownToLine size={17} /><ChevronDown size={12} /></button>{imageMenu && <div className="dropdown-menu"><button onClick={() => { exportImage(chart, config.title, 'png'); setImageMenu(false); }}>{t("PNG 이미지")}</button><button onClick={() => { exportImage(chart, config.title, 'svg'); setImageMenu(false); }}>{t("SVG 벡터 이미지")}</button></div>}</div></div></div>
        {!dataset ? <Empty title={t("데이터를 불러와 시작하세요")}>{t("왼쪽에서 파일을 업로드하거나 샘플 데이터를 선택하세요.")}</Empty> : loading ? <Loading text={t("전체 데이터로 차트를 계산하고 있습니다…")} /> : error ? <div className="inline-error" role="alert"><SlidersHorizontal size={22} /><h3>{t("데이터 매핑을 확인해 주세요")}</h3><p>{error}</p></div> : option && <ChartView option={option} onReady={instance => { setChart(instance); onChart(instance); }} />}
        <div className="chart-caption"><span>{result ? tr`${number(result.source_rows)}행 기준 · ${result.note}` : t("오른쪽 패널에서 축과 집계를 설정하세요.")}</span>{result?.truncated && <span className="badge warning">{t("일부 결과 표시")}</span>}</div>
      </section>
      <section className="panel data-preview"><div className="section-heading"><div><h2>{t("데이터 미리보기")}</h2><span className="muted">{tx("화면 영역 조회 / 전체 {0}행",[number(dataset?.rows)])}</span></div><button className="text-button" onClick={() => setTableVisible(!tableVisible)}>{tableVisible ? t("접기") : t("펼치기")} <ChevronDown size={13} /></button></div>{tableVisible && dataset && <DatasetTable key={dataset.id} dataset={dataset} />}</section>
    </div>
    <aside className="config-panel panel"><div className="config-title"><Settings2 size={17} /><h2>{t("차트 설정")}</h2></div>
      <div className="config-section"><span className="config-label">{t("기본 설정")}</span><label className="field"><span>{t("차트 제목")}</span><input value={config.title} maxLength={120} onChange={event => change('title', event.target.value)} /></label><div className="source-pill"><span className="status-dot" /><span>{dataset?.name || t("데이터 선택 필요")}</span></div></div>
      <div className="config-section"><span className="config-label"><SlidersHorizontal size={13} /> {t("데이터 매핑")}</span>
        {!noX && <SelectField label={config.kind === 'box' ? t("그룹 (X축, 선택)") : t("X축 · 분류 / 수치 / 시간 변수")} value={config.x} onChange={value => change('x', value)} options={choices(['scatter', 'bubble'].includes(config.kind), true)} empty={config.kind === 'box' ? t("전체 데이터") : t("컬럼을 선택하세요")} />}
        {config.kind !== 'heatmap' && <SelectField label={t("Y축 · 수치 변수")} value={config.y} onChange={value => change('y', value)} options={choices(config.aggregation !== 'count' || ['scatter', 'bubble', 'histogram', 'box'].includes(config.kind))} />}
        {['stacked', 'scatter', 'bubble'].includes(config.kind) && <SelectField label={t("색상 그룹")} value={config.group} onChange={value => change('group', value)} options={choices()} empty={t("그룹 없음")} />}
        {config.kind === 'bubble' && <SelectField label={t("버블 크기")} value={config.size} onChange={value => change('size', value)} options={choices(true)} empty={t("동일 크기")} />}
        {!['scatter', 'bubble', 'histogram', 'box', 'heatmap'].includes(config.kind) && <SelectField label={t("집계 방식")} value={config.aggregation} onChange={value => change('aggregation', value as ChartConfig['aggregation'])} options={[['sum', t("합계 · SUM")], ['mean', t("평균 · MEAN")], ['count', t("유효값 개수 · COUNT")], ['median', t("중앙값 · MEDIAN")], ['min', t("최솟값 · MIN")], ['max', t("최댓값 · MAX")]].map(([value, label]) => ({ value, label }))} />}
        {config.kind === 'histogram' && <label className="field"><span>{t("구간 수")}<b>{config.bins}</b></span><input type="range" min="5" max="60" value={config.bins} onChange={e => change('bins', +e.target.value)} /></label>}
        {dataset?.columns.some(col => col.name === config.x && temporal(col.dtype)) && <p className="small-note">{t("날짜·시간 축은 UTC 기준으로 표시합니다. 선·영역·산점도·막대 차트는 실제 시간 간격을 반영합니다. 문자열 컬럼은 원본에서 날짜·시간 타입으로 변환해 주세요.")}</p>}
        {config.kind === 'heatmap' && <p className="small-note">{t("최대 20개 수치형 컬럼의 Pearson 상관계수를 표시합니다.")}</p>}
      </div>
      <details className="advanced-settings"><summary>{tx("고급 설정 · 필터와 스타일{0}",[config.filter_column ? t(" (필터 적용 중)") : ''])}</summary><div className="config-section"><span className="config-label"><Filter size={13} /> {t("데이터 필터")}</span><SelectField label={t("필터 열")} value={config.filter_column} onChange={value => change('filter_column', value)} options={choices()} empty={t("필터 없음")} />{config.filter_column && <><SelectField label={t("조건")} value={config.filter_op} onChange={value => change('filter_op', value as ChartConfig['filter_op'])} options={[{ value: 'contains', label: t("문자열 포함") }, { value: 'eq', label: t("같음") }, { value: 'gt', label: t("숫자 초과 (>)") }, { value: 'lt', label: t("숫자 미만 (<)") }]} /><label className="field"><span>{t("기준값")}</span><input value={config.filter_value} placeholder={t("비어 있으면 전체 데이터")} onChange={e => change('filter_value', e.target.value)} /></label></>}</div>
      <div className="config-section"><span className="config-label">{t("차트 컬러")}</span><div className="color-swatches">{['#6c5ce7', '#38b9a0', '#68a6f1', '#f2ad58', '#e67b9e', '#334155'].map(color => <button key={color} style={{ background: color }} aria-label={tr`차트 색상 ${color}`} aria-pressed={config.color === color} onClick={() => change('color', color)}>{config.color === color && <Check size={14} />}</button>)}<input type="color" aria-label={t("사용자 지정 색상")} value={config.color} onChange={e => change('color', e.target.value)} /></div></div>
      </details><div className="save-chart"><SelectField label={t("보낼 대시보드")} value={boardId} onChange={setBoardId} options={boards.filter(b => b.role !== 'viewer').map(board => ({ value: board.id, label: board.name }))} /><button className="button primary full" onClick={onSave} disabled={!result || loading || !!error || boards.find(b => b.id === boardId)?.role === 'viewer'}>{editing ? <Check size={16} /> : <Plus size={16} />}{editing ? t("저장") : t("대시보드로 보내기")}</button><p className="small-note">{t("보낸 차트는 대시보드의 미배치 위젯에서 위치와 크기를 정하세요.")}</p></div>
    </aside>
  </div>;
}
