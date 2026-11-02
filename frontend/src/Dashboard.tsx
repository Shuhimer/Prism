import { useEffect, useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpRight, Columns2, Filter, LayoutDashboard, Link2, Maximize2, MousePointer2, Pencil, Plus, RotateCcw, Scan, Trash2, X } from 'lucide-react';
import { api, number, post } from './api';
import { chartOption, ChartView } from './ChartView';
import { AnalysisWidget } from './AnalysisWidget';
import { Sharing } from './Sharing';
import { Empty, Loading } from './components';
import type { Board, ChartResult, ChartSelection, CrossFilter, Widget } from './types';

type ActiveSelection = { widgetId: string; datasetId: string; signature: string; selection: ChartSelection };
const sameSelection = (a: ChartSelection, b: ChartSelection) => JSON.stringify(a.conditions) === JSON.stringify(b.conditions);

function WidgetCard({ widget, onEdit, onRemove, onResize, onMove, index, total, linking, filters, selected, onSelect, editable }: {
  editable: boolean; widget: Widget; onEdit: () => void; onRemove: () => void; onResize: () => void; onMove: (step: number) => void; index: number; total: number;
  linking: boolean; filters: CrossFilter[]; selected: ChartSelection | null; onSelect: (selection: ChartSelection | null, toggle?: boolean) => void;
}) {
  const [data, setData] = useState<ChartResult | null>(null);
  const [error, setError] = useState('');
  const [rangeSelection, setRangeSelection] = useState(false);
  const filterKey = JSON.stringify(filters);
  useEffect(() => {
    if (widget.kind === 'analysis') return;
    const controller = new AbortController();
    setData(null); setError('');
    const timer = setTimeout(() => api<ChartResult>(widget.sharedBoardId ? `/shared-dashboards/${widget.sharedBoardId}/widgets/${widget.id}/chart` : `/datasets/${widget.datasetId}/chart`, { ...post(widget.sharedBoardId ? { cross_filters: JSON.parse(filterKey) } : { ...widget.config, cross_filters: JSON.parse(filterKey) }), signal: controller.signal }).then(setData).catch(error => { if (!controller.signal.aborted) setError(error.message); }), 150);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [widget.sharedBoardId, widget.id, widget.kind, widget.datasetId, widget.config, filterKey]);
  useEffect(() => { if (!linking) setRangeSelection(false); }, [linking]);
  const option = useMemo(() => data && !data.empty ? chartOption(widget.config, data, linking) : null, [data, widget.config, linking]);
  const scatter = widget.kind !== 'analysis' && ['scatter', 'bubble'].includes(widget.config.kind);
  const selections = data?.selections || [];
  const selectedIndex = selected ? selections.findIndex(item => sameSelection(item, selected)) : -1;
  const canSelect = linking && !scatter && selections.length > 0;
  function selectRange(bounds: [[number, number], [number, number]] | null) {
    if (!bounds) { onSelect(null); return; }
    const formatX = (value: number) => data?.x_axis_type === 'time' ? new Date(value).toISOString() : number(value);
    onSelect({ bounds, label: `${widget.config.x}: ${formatX(bounds[0][0])}–${formatX(bounds[0][1])} · ${widget.config.y}: ${number(bounds[1][0])}–${number(bounds[1][1])}`, conditions: [
      { column: widget.config.x, operator: 'range', lower: bounds[0][0], upper: bounds[0][1] },
      { column: widget.config.y, operator: 'range', lower: bounds[1][0], upper: bounds[1][1] },
    ] }, false);
  }
  return <section className={`panel dashboard-widget ${widget.wide ? 'wide' : ''} ${selected ? 'has-selection' : ''}`} data-widget-id={widget.id}>
    <div className="widget-heading"><div><span className="tiny-label">{widget.kind === 'analysis' ? 'ANALYSIS SNAPSHOT' : `${widget.config.kind.toUpperCase()} CHART`}</span><h3>{widget.config.title}</h3></div><div className="widget-tools" data-export-ignore="true">
      {linking && scatter && <button className={`icon-button ${rangeSelection ? 'range-active' : ''}`} onClick={() => setRangeSelection(!rangeSelection)} aria-pressed={rangeSelection} aria-label="산점도 범위 선택" title="사각형을 드래그해 범위를 선택하세요"><Scan size={15} /></button>}
      {editable && <><button className="icon-button" onClick={() => onMove(-1)} disabled={index === 0} aria-label="차트 앞으로 이동"><ArrowUp size={14} /></button><button className="icon-button" onClick={() => onMove(1)} disabled={index === total - 1} aria-label="차트 뒤로 이동"><ArrowDown size={14} /></button>
      <button className="icon-button" onClick={onResize} aria-label="차트 너비 변경">{widget.wide ? <Columns2 size={14} /> : <Maximize2 size={14} />}</button>{widget.kind !== 'analysis' && <button className="icon-button" onClick={onEdit} aria-label="차트 편집"><Pencil size={14} /></button>}<button className="icon-button danger" onClick={onRemove} aria-label="차트 삭제"><Trash2 size={14} /></button></>}
    </div></div>
    {widget.kind === 'analysis' ? <AnalysisWidget widget={widget} /> : error ? <div className="inline-error" role="alert"><p>{error}</p>{editable && <button className="text-button" onClick={onEdit}>차트 다시 설정 <ArrowUpRight size={13} /></button>}</div> : data?.empty ? <div className="linked-empty" role="status"><Filter size={24} /><h3>조건에 맞는 데이터가 없습니다</h3><p>상단의 선택 조건을 해제하거나 다른 항목을 선택해 주세요.</p></div> : option ? <ChartView option={option} onSelect={linking ? choice => onSelect(choice) : undefined} onRangeSelect={linking && scatter ? selectRange : undefined} rangeSelection={rangeSelection} selection={selected} /> : <Loading />}
    {canSelect && <label className="widget-selector" data-export-ignore="true"><MousePointer2 size={13} /><span>{widget.config.kind === 'radar' ? '축 항목 선택' : '항목 선택'}</span><select aria-label={`${widget.config.title} 연동 항목`} value={selected ? selectedIndex >= 0 ? String(selectedIndex) : 'active' : ''} onChange={event => onSelect(event.target.value === '' ? null : selections[+event.target.value], false)}><option value="">선택 없음 · 전체 항목</option>{selected && selectedIndex < 0 && <option value="active" disabled>{selected.label}</option>}{selections.map((choice, index) => <option key={index} value={index}>{choice.label}</option>)}</select>{selected && <button className="icon-button" aria-label={`${widget.config.title} 선택 해제`} onClick={() => onSelect(null)}><X size={13} /></button>}</label>}
    <div className="chart-caption"><span>{data ? `${number(data.source_rows)} / ${number(data.total_rows ?? data.source_rows)}행 · ${data.note}` : widget.kind === 'analysis' ? '저장된 실행 결과 · 연동 필터와 독립적' : '차트 계산 중…'}{data?.truncated ? ' · 일부 결과 표시' : ''}</span>{selected ? <span className="badge selection-badge">선택 시작 차트</span> : filters.length > 0 ? <span className="badge">연동 필터 적용</span> : null}</div>
  </section>;
}

export function Dashboard({ board, update, edit, add, create, shared = false }: { shared?: boolean; board: Board; update: (board: Board) => void; edit: (widget: Widget) => void; add: () => void; create: () => void }) {
  const editable = board.role !== 'viewer';
  const [linking, setLinking] = useState(true);
  const [state, setState] = useState<{ boardId: string; selections: ActiveSelection[] }>({ boardId: board.id, selections: [] });
  useEffect(() => { setState({ boardId: board.id, selections: [] }); }, [board.id]);
  const active = useMemo(() => !linking || state.boardId !== board.id ? [] : state.selections.filter(item => board.widgets.some(widget => widget.id === item.widgetId && widget.datasetId === item.datasetId && JSON.stringify(widget.config) === item.signature)), [board, linking, state]);
  const clear = () => setState({ boardId: board.id, selections: [] });
  function select(widget: Widget, selection: ChartSelection | null, toggle = true) {
    setState(previous => {
      const selections = previous.boardId === board.id ? previous.selections.filter(item => board.widgets.some(widget => widget.id === item.widgetId && JSON.stringify(widget.config) === item.signature)) : [];
      const existing = selections.find(item => item.widgetId === widget.id);
      const remaining = selections.filter(item => item.widgetId !== widget.id);
      const deselect = selection === null || (toggle && existing && sameSelection(existing.selection, selection));
      return { boardId: board.id, selections: deselect ? remaining : [...remaining, { widgetId: widget.id, datasetId: widget.datasetId, signature: JSON.stringify(widget.config), selection }] };
    });
  }
  const changeWidget = (id: string, fn: (widget: Widget) => Widget) => update({ ...board, widgets: board.widgets.map(widget => widget.id === id ? fn(widget) : widget) });
  return <>
    <div className="board-toolbar"><label className="board-name"><LayoutDashboard size={19} /><input aria-label="대시보드 이름" readOnly={!editable} value={board.name} maxLength={80} onChange={event => update({ ...board, name: event.target.value })} /></label><div className="button-row">{shared && board.role === 'owner' && <Sharing boardId={board.id} />}<span className="muted">{shared ? '서버에 자동 저장' : '브라우저에 자동 저장'} · {board.widgets.length}개 차트</span><button className={`button ${linking ? 'link-enabled' : ''}`} aria-pressed={linking} onClick={() => { clear(); setLinking(!linking); }}><Link2 size={15} />차트 연동 {linking ? 'ON' : 'OFF'}</button><button className="button" onClick={create}><Plus size={15} />새 대시보드</button><button className="button primary" disabled={!editable} onClick={add}><Plus size={15} />차트 만들기</button></div></div>
    <div id="dashboard-export" className="dashboard-export"><div className="export-only"><h1>{board.name}</h1><p>Prism Data Workspace · {new Date().toLocaleDateString('ko-KR')}</p></div>
      {board.widgets.length > 0 && <section className={`dashboard-links ${active.length ? 'filtering' : ''}`} aria-label="대시보드 연동 필터"><div className="link-description"><Link2 size={16} /><span>{linking ? '항목을 클릭하면 같은 데이터셋의 다른 차트가 함께 바뀝니다.' : '차트 연동이 꺼져 있습니다.'}</span>{active.length > 0 && <button className="text-button" onClick={clear}><RotateCcw size={13} />전체 초기화</button>}</div>{active.length > 0 ? <div className="filter-chips" role="status" aria-live="polite">{active.map(item => <button className="filter-chip" key={item.widgetId} title={`${board.widgets.find(widget => widget.id === item.widgetId)?.config.title} · ${item.selection.label}`} aria-label={`${item.selection.label} 조건 해제`} onClick={() => setState(previous => ({ ...previous, selections: previous.selections.filter(choice => choice.widgetId !== item.widgetId) }))}><span>{item.selection.label}</span><X size={12} /></button>)}</div> : linking && <p className="link-hint">같은 항목을 다시 클릭하면 해제 · 여러 차트의 조건은 AND로 결합 · 산점도는 <Scan size={12} /> 버튼으로 범위 선택</p>}</section>}
      {board.widgets.length === 0 ? <section className="panel"><Empty title="나만의 대시보드를 만들어 보세요">차트 빌더에서 시각화를 구성한 뒤 이 대시보드에 추가하세요.</Empty><div className="empty-action"><button className="button primary" disabled={!editable} onClick={add}><Plus size={16} />첫 번째 차트 만들기</button></div></section> : <div className="dashboard-grid">{board.widgets.map((widget, index) => <WidgetCard editable={editable} key={widget.id} widget={widget} index={index} total={board.widgets.length} linking={linking} filters={active.filter(item => item.datasetId === widget.datasetId && item.widgetId !== widget.id).flatMap(item => item.selection.conditions)} selected={active.find(item => item.widgetId === widget.id)?.selection || null} onSelect={(selection, toggle) => select(widget, selection, toggle)} onEdit={() => edit(widget)} onRemove={() => update({ ...board, widgets: board.widgets.filter(item => item.id !== widget.id) })} onResize={() => changeWidget(widget.id, item => ({ ...item, wide: !item.wide }))} onMove={step => { const widgets = [...board.widgets]; [widgets[index], widgets[index + step]] = [widgets[index + step], widgets[index]]; update({ ...board, widgets }); }} />)}</div>}
    </div>
  </>;
}
