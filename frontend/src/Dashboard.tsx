import { useEffect, useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpRight, Columns2, LayoutDashboard, Maximize2, Pencil, Plus, Trash2 } from 'lucide-react';
import { api, post } from './api';
import { chartOption, ChartView } from './ChartView';
import { Empty, Loading } from './components';
import type { Board, ChartResult, Widget } from './types';

function WidgetCard({ widget, onEdit, onRemove, onResize, onMove, index, total }: { widget: Widget; onEdit: () => void; onRemove: () => void; onResize: () => void; onMove: (step: number) => void; index: number; total: number }) {
  const [data, setData] = useState<ChartResult | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    setData(null); setError('');
    api<ChartResult>(`/datasets/${widget.datasetId}/chart`, { ...post(widget.config), signal: controller.signal }).then(setData).catch(error => { if (!controller.signal.aborted) setError(error.message); });
    return () => controller.abort();
  }, [widget.datasetId, widget.config]);
  const option = useMemo(() => data ? chartOption(widget.config, data) : null, [data, widget.config]);
  return <section className={`panel dashboard-widget ${widget.wide ? 'wide' : ''}`}>
    <div className="widget-heading"><div><span className="tiny-label">{widget.config.kind.toUpperCase()} CHART</span><h3>{widget.config.title}</h3></div><div className="widget-tools" data-export-ignore="true">
      <button className="icon-button" onClick={() => onMove(-1)} disabled={index === 0} aria-label="차트 앞으로 이동"><ArrowUp size={14} /></button><button className="icon-button" onClick={() => onMove(1)} disabled={index === total - 1} aria-label="차트 뒤로 이동"><ArrowDown size={14} /></button>
      <button className="icon-button" onClick={onResize} aria-label="차트 너비 변경">{widget.wide ? <Columns2 size={14} /> : <Maximize2 size={14} />}</button><button className="icon-button" onClick={onEdit} aria-label="차트 편집"><Pencil size={14} /></button><button className="icon-button danger" onClick={onRemove} aria-label="차트 삭제"><Trash2 size={14} /></button>
    </div></div>
    {error ? <div className="inline-error" role="alert"><p>{error}</p><button className="text-button" onClick={onEdit}>차트 다시 설정 <ArrowUpRight size={13} /></button></div> : option ? <ChartView option={option} /> : <Loading />}
    <div className="chart-caption">{data?.source_rows.toLocaleString()}행 · {data?.note}{data?.truncated ? ' · 일부 결과 표시' : ''}</div>
  </section>;
}
export function Dashboard({ board, update, edit, add, create }: { board: Board; update: (board: Board) => void; edit: (widget: Widget) => void; add: () => void; create: () => void }) {
  const changeWidget = (id: string, fn: (widget: Widget) => Widget) => update({ ...board, widgets: board.widgets.map(widget => widget.id === id ? fn(widget) : widget) });
  return <>
    <div className="board-toolbar"><label className="board-name"><LayoutDashboard size={19} /><input aria-label="대시보드 이름" value={board.name} maxLength={80} onChange={event => update({ ...board, name: event.target.value })} /></label><div className="button-row"><span className="muted">브라우저에 자동 저장 · {board.widgets.length}개 차트</span><button className="button" onClick={create}><Plus size={15} />새 대시보드</button><button className="button primary" onClick={add}><Plus size={15} />차트 만들기</button></div></div>
    <div id="dashboard-export" className="dashboard-export"><div className="export-only"><h1>{board.name}</h1><p>Prism Data Workspace · {new Date().toLocaleDateString('ko-KR')}</p></div>
      {board.widgets.length === 0 ? <section className="panel"><Empty title="나만의 대시보드를 만들어 보세요">차트 빌더에서 시각화를 구성한 뒤 이 대시보드에 추가하세요.</Empty><div className="empty-action"><button className="button primary" onClick={add}><Plus size={16} />첫 번째 차트 만들기</button></div></section> : <div className="dashboard-grid">{board.widgets.map((widget, index) => <WidgetCard key={widget.id} widget={widget} index={index} total={board.widgets.length} onEdit={() => edit(widget)} onRemove={() => update({ ...board, widgets: board.widgets.filter(item => item.id !== widget.id) })} onResize={() => changeWidget(widget.id, item => ({ ...item, wide: !item.wide }))} onMove={step => { const widgets = [...board.widgets]; [widgets[index], widgets[index + step]] = [widgets[index + step], widgets[index]]; update({ ...board, widgets }); }} />)}</div>}
    </div>
  </>;
}
