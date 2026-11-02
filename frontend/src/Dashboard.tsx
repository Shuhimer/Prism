import { useEffect, useMemo, useState } from 'react';
import { ArrowUpRight, Filter, LayoutDashboard, Link2, MousePointer2, Pencil, Plus, RotateCcw, Scan, Trash2, X } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import './canvas.css';
import { CanvasBoard } from './CanvasBoard';
import { Builder } from './Builder';
import { api, number, post } from './api';
import { chartOption, ChartView } from './ChartView';
import { AnalysisWidget } from './AnalysisWidget';
import { Sharing } from './Sharing';
import { Empty, Loading } from './components';
import { initialChart, uuid } from './types';
import type { Board, ChartConfig, ChartResult, ChartSelection, CrossFilter, Dataset, Widget } from './types';

type ActiveSelection = { widgetId: string; datasetId: string; signature: string; selection: ChartSelection };
const sameSelection = (a: ChartSelection, b: ChartSelection) => JSON.stringify(a.conditions) === JSON.stringify(b.conditions);

function WidgetCard({ widget, onEdit, onRemove, linking, filters, selected, onSelect, editable }: {
  editable: boolean; widget: Widget; onEdit: () => void; onRemove: () => void;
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
      {editable && <>{widget.kind !== 'analysis' && <button className="icon-button" onClick={onEdit} aria-label="차트 편집"><Pencil size={14} /></button>}<button className="icon-button danger" onClick={onRemove} aria-label="차트 삭제"><Trash2 size={14} /></button></>}
    </div></div>
    {widget.kind === 'analysis' ? <AnalysisWidget widget={widget} /> : error ? <div className="inline-error" role="alert"><p>{error}</p>{editable && <button className="text-button" onClick={onEdit}>차트 다시 설정 <ArrowUpRight size={13} /></button>}</div> : data?.empty ? <div className="linked-empty" role="status"><Filter size={24} /><h3>조건에 맞는 데이터가 없습니다</h3><p>상단의 선택 조건을 해제하거나 다른 항목을 선택해 주세요.</p></div> : option ? <ChartView option={option} onSelect={linking ? choice => onSelect(choice) : undefined} onRangeSelect={linking && scatter ? selectRange : undefined} rangeSelection={rangeSelection} selection={selected} /> : <Loading />}
    {canSelect && <label className="widget-selector" data-export-ignore="true"><MousePointer2 size={13} /><span>{widget.config.kind === 'radar' ? '축 항목 선택' : '항목 선택'}</span><select aria-label={`${widget.config.title} 연동 항목`} value={selected ? selectedIndex >= 0 ? String(selectedIndex) : 'active' : ''} onChange={event => onSelect(event.target.value === '' ? null : selections[+event.target.value], false)}><option value="">선택 없음 · 전체 항목</option>{selected && selectedIndex < 0 && <option value="active" disabled>{selected.label}</option>}{selections.map((choice, index) => <option key={index} value={index}>{choice.label}</option>)}</select>{selected && <button className="icon-button" aria-label={`${widget.config.title} 선택 해제`} onClick={() => onSelect(null)}><X size={13} /></button>}</label>}
    <div className="chart-caption"><span>{data ? `${number(data.source_rows)} / ${number(data.total_rows ?? data.source_rows)}행 · ${data.note}` : widget.kind === 'analysis' ? '저장된 실행 결과 · 연동 필터와 독립적' : '차트 계산 중…'}{data?.truncated ? ' · 일부 결과 표시' : ''}</span>{selected ? <span className="badge selection-badge">선택 시작 차트</span> : filters.length > 0 ? <span className="badge">연동 필터 적용</span> : null}</div>
  </section>;
}

function ChartDialog({ widget, board, save, close }: { widget: Widget; board: Board; save: (config: ChartConfig) => void; close: () => void }) {
  const [config, setConfig] = useState(widget.config);
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [error, setError] = useState('');
  useEffect(() => { const controller = new AbortController(); api<Dataset>(`/datasets/${widget.datasetId}`, { signal: controller.signal }).then(setDataset).catch(cause => { if (!controller.signal.aborted) setError(cause.message); }); return () => controller.abort(); }, [widget.datasetId]);
  return <div className="canvas-dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) close(); }}><div className="canvas-dialog chart-dialog" role="dialog" aria-modal="true" aria-label="차트 편집"><div className="canvas-dialog-heading"><h2>차트 바로 편집</h2><button className="icon-button" onClick={close} aria-label="닫기"><X size={18} /></button></div>{error ? <p role="alert">{error}</p> : <Builder dataset={dataset} config={config} setConfig={setConfig} onSave={() => save(config)} boards={[board]} boardId={board.id} setBoardId={() => {}} editing onChart={() => {}} />}</div></div>;
}

function ContentDialog({ widget, save, close }: { widget: Widget; save: (content: string) => void; close: () => void }) {
  const [content, setContent] = useState(widget.content || '');
  const [error, setError] = useState('');
  const image = widget.kind === 'image' || widget.kind === 'background';
  async function choose(file?: File) {
    if (!file) return;
    if (!['image/png', 'image/jpeg', 'image/webp', 'image/gif'].includes(file.type) || file.size > 512 * 1024) { setError('PNG·JPEG·WebP·GIF, 512 KiB 이하 이미지를 선택해 주세요.'); return; }
    const reader = new FileReader();
    reader.onload = () => { if (typeof reader.result === 'string') { setContent(reader.result); setError(''); } };
    reader.readAsDataURL(file);
  }
  return <div className="canvas-dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) close(); }}><div className="canvas-dialog content-dialog" role="dialog" aria-modal="true" aria-label="캔버스 객체 편집"><div className="canvas-dialog-heading"><h2>{widget.kind === 'background' ? '배경 이미지' : widget.kind === 'markdown' ? 'Markdown 편집' : widget.kind === 'image' ? '이미지 편집' : '텍스트 편집'}</h2><button className="icon-button" onClick={close} aria-label="닫기"><X size={18} /></button></div>{image ? <><label className="field"><span>HTTPS 이미지 주소</span><input value={content.startsWith('data:') ? '' : content} onChange={event => setContent(event.target.value)} placeholder="https://example.org/image.png" /></label><label className="field"><span>이미지 파일 · 최대 512 KiB</span><input type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={event => void choose(event.target.files?.[0])} /></label>{content && <img className="content-image-preview" src={content} alt="이미지 미리보기" />}</> : <label className="field"><span>{widget.kind === 'markdown' ? 'Markdown' : '텍스트'}</span><textarea rows={12} value={content} maxLength={20000} onChange={event => setContent(event.target.value)} placeholder={widget.kind === 'markdown' ? '# 제목\n내용을 입력하세요.' : '설명을 입력하세요.'} /></label>}{error && <p role="alert" className="modeler-error">{error}</p>}<div className="button-row"><button className="button" onClick={close}>취소</button><button className="button primary" disabled={image && !content} onClick={() => save(content)}>저장</button></div></div></div>;
}

export function Dashboard({ board, update, add, create, shared = false }: { shared?: boolean; board: Board; update: (board: Board) => void; add: () => void; create: () => void }) {
  const editable = board.role !== 'viewer';
  const [linking, setLinking] = useState(true);
  const [editing, setEditing] = useState<Widget | null>(null);
  useEffect(() => { setEditing(null); }, [board.id]);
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
  function addContent(kind: 'text' | 'markdown' | 'image' | 'background') {
    if (!editable) return;
    if (kind === 'background') { const current = board.widgets.find(item => item.kind === 'background'); if (current) { setEditing(current); return; } }
    const index = board.widgets.length;
    const item: Widget = { id: uuid(), kind, datasetId: '', config: { ...initialChart, title: kind }, wide: false, content: kind === 'text' ? '새 텍스트' : kind === 'markdown' ? '# 새 Markdown' : '',
      layout: { x: kind === 'background' ? 0 : 40 + (index % 2) * 660, y: kind === 'background' ? 0 : 40 + Math.floor(index / 2) * 430,
        w: kind === 'background' ? 1320 : kind === 'image' ? 440 : 400, h: kind === 'background' ? 900 : 260, z: kind === 'background' ? -1 : index + 1 } };
    update({ ...board, widgets: [...board.widgets, item] }); setEditing(item);
  }
  return <>
    <div className="board-toolbar"><label className="board-name"><LayoutDashboard size={19} /><input aria-label="대시보드 이름" readOnly={!editable} value={board.name} maxLength={80} onChange={event => update({ ...board, name: event.target.value })} /></label><div className="button-row">{shared && board.role === 'owner' && <Sharing boardId={board.id} />}<span className="muted">{shared ? '서버에 자동 저장' : '브라우저에 자동 저장'} · {board.widgets.length}개 객체</span><button className={`button ${linking ? 'link-enabled' : ''}`} aria-pressed={linking} onClick={() => { clear(); setLinking(!linking); }}><Link2 size={15} />차트 연동 {linking ? 'ON' : 'OFF'}</button><button className="button" onClick={create}><Plus size={15} />새 대시보드</button><button className="button primary" disabled={!editable} onClick={add}><Plus size={15} />차트 만들기</button></div></div>
    {editable && <div className="canvas-addbar"><span>캔버스 객체</span><button className="button" onClick={() => addContent('text')}>텍스트</button><button className="button" onClick={() => addContent('markdown')}>Markdown</button><button className="button" onClick={() => addContent('image')}>이미지</button><button className="button" onClick={() => addContent('background')}>배경 이미지</button><small>드래그로 이동 · 모서리에서 크기 조절 · 근처 객체에 맞춤</small></div>}
    <div id="dashboard-export" className="dashboard-export"><div className="export-only"><h1>{board.name}</h1><p>Prism Data Workspace · {new Date().toLocaleDateString('ko-KR')}</p></div>
      {board.widgets.length > 0 && <section className={`dashboard-links ${active.length ? 'filtering' : ''}`} aria-label="대시보드 연동 필터"><div className="link-description"><Link2 size={16} /><span>{linking ? '항목을 클릭하면 같은 데이터셋의 다른 차트가 함께 바뀝니다.' : '차트 연동이 꺼져 있습니다.'}</span>{active.length > 0 && <button className="text-button" onClick={clear}><RotateCcw size={13} />전체 초기화</button>}</div>{active.length > 0 ? <div className="filter-chips" role="status" aria-live="polite">{active.map(item => <button className="filter-chip" key={item.widgetId} title={`${board.widgets.find(widget => widget.id === item.widgetId)?.config.title} · ${item.selection.label}`} aria-label={`${item.selection.label} 조건 해제`} onClick={() => setState(previous => ({ ...previous, selections: previous.selections.filter(choice => choice.widgetId !== item.widgetId) }))}><span>{item.selection.label}</span><X size={12} /></button>)}</div> : linking && <p className="link-hint">같은 항목을 다시 클릭하면 해제 · 여러 차트의 조건은 AND로 결합 · 산점도는 <Scan size={12} /> 버튼으로 범위 선택</p>}</section>}
      {board.widgets.length === 0 && <p className="canvas-empty-hint">차트 또는 캔버스 객체를 추가해 시작하세요.</p>}
      <CanvasBoard board={board} update={update} editable={editable} renderWidget={widget => ['text', 'markdown', 'image', 'background'].includes(widget.kind || '') ? <div className={`canvas-content-widget ${widget.kind}`}>
        {widget.kind === 'text' ? <p>{widget.content}</p> : widget.kind === 'markdown' ? <ReactMarkdown>{widget.content || ''}</ReactMarkdown> : widget.content ? <img src={widget.content} alt={widget.kind === 'background' ? '대시보드 배경' : '대시보드 이미지'} /> : <span>이미지를 설정해 주세요.</span>}
        {editable && <div className="canvas-content-actions" data-export-ignore="true"><button className="icon-button" onClick={() => setEditing(widget)} aria-label="객체 편집"><Pencil size={14} /></button><button className="icon-button danger" onClick={() => update({ ...board, widgets: board.widgets.filter(item => item.id !== widget.id) })} aria-label="객체 삭제"><Trash2 size={14} /></button></div>}
      </div> : <WidgetCard editable={editable} widget={widget} linking={linking} filters={active.filter(item => item.datasetId === widget.datasetId && item.widgetId !== widget.id).flatMap(item => item.selection.conditions)} selected={active.find(item => item.widgetId === widget.id)?.selection || null} onSelect={(selection, toggle) => select(widget, selection, toggle)} onEdit={() => setEditing(widget)} onRemove={() => update({ ...board, widgets: board.widgets.filter(item => item.id !== widget.id) })} />} />
    </div>
    {editing && (editing.kind === undefined || editing.kind === 'chart' ? <ChartDialog key={editing.id} widget={editing} board={board} close={() => setEditing(null)} save={config => { changeWidget(editing.id, item => ({ ...item, config })); setEditing(null); }} /> : <ContentDialog key={editing.id} widget={editing} close={() => setEditing(null)} save={content => { if (['image','background'].includes(editing.kind || '') && !/^https:\/\/[^\s]+$/.test(content) && !/^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$/.test(content)) return; changeWidget(editing.id, item => ({ ...item, content })); setEditing(null); }} />)}
  </>;
}
