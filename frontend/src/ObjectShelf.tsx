import {canPlaceWidget} from './features/dashboards/widgetPolicy';
import {useContextMenu} from './features/context-menu/ContextMenu';
import { useLocale, t, tr, tx } from './i18n';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Archive, ArrowUpRight, Grip, LayoutGrid, Pencil, Plus, Trash2, Undo2 } from 'lucide-react';
import type { Widget } from './types';
import {WidgetGlyph, widgetKindLabel as kindName, widgetTitle as title} from './features/dashboards/WidgetGlyph';
import {chartCatalog} from './catalog';

function Thumbnail({widget}: {widget: Widget}) {
  const image = (widget.kind === 'image' || widget.kind === 'background') && widget.content;
  return <div className={`shelf-thumb ${image ? 'image' : 'widget-glyph'}`} aria-hidden="true">
    {image ? <img src={image} loading="lazy" decoding="async" alt=""/> : <>
      <WidgetGlyph widget={widget} size={25}/>
      {(widget.kind === 'text' || widget.kind === 'markdown') && widget.content && <small>{widget.content.replace(/[#*`]/g, '').slice(0,38)}</small>}
    </>}
  </div>;
}

const chartNames = new Map(chartCatalog.map(item => [item.kind, item]));
function typeLabel(widget: Widget) {
  if (!widget.kind || widget.kind === 'chart') return chartNames.get(widget.config?.kind)?.label || kindName(widget);
  return kindName(widget);
}

export function ObjectShelf({ onPlaceGroup, onUndoGroup, showUnplacedRequest, destination, onDestinationConsumed, widgets, editable, onPlace, onUnplace, onFocus, onEdit, onRemove }: {
  onPlaceGroup: (ids: string[]) => boolean; onUndoGroup?: () => void;
  showUnplacedRequest?:number; destination?:string; onDestinationConsumed?: (id: string) => void; widgets: Widget[]; editable: boolean; onPlace: (id: string) => void; onUnplace: (id: string) => void; onFocus: (id: string) => void;
  onEdit: (widget: Widget) => void; onRemove: (id: string) => void;
}) {
  const contextMenu=useContextMenu();
  const actionRef = useRef<HTMLButtonElement>(null);
  const undoRef = useRef<HTMLButtonElement>(null);
  const [noSpace, setNoSpace] = useState(false);
  const destinationRef = useRef<HTMLButtonElement>(null);
  const consumedDestination = useRef<string | undefined>(undefined);
  const [status, setStatus] = useState<'all' | 'placed' | 'unplaced'>('all');
  const [kind, setKind] = useState('all');
  const [sort, setSort] = useState<'recent' | 'name' | 'type'>('recent');
  const [search, setSearch] = useState('');
  useEffect(()=>{if(showUnplacedRequest){setStatus('unplaced');setKind('all');setSearch('');}},[showUnplacedRequest]);
  useEffect(() => {
    if (!destination) { consumedDestination.current = undefined; return; }
    if (consumedDestination.current === destination) return;
    const widget = widgets.find(item => item.id === destination);
    if (!widget || widget.placed !== false || !editable || !canPlaceWidget(widget)) return;
    if (status !== 'unplaced' || kind !== 'all' || search) {
      setStatus('unplaced'); setKind('all'); setSearch('');
      return;
    }
    // Wait for the cleared filters to render the exact sent widget's action.
    const frame = requestAnimationFrame(() => {
      const button = destinationRef.current;
      if (!button) return;
      button.scrollIntoView({ block: 'nearest' });
      button.focus({ preventScroll: true });
      consumedDestination.current = destination;
      onDestinationConsumed?.(destination);
    });
    return () => cancelAnimationFrame(frame);
  }, [destination, widgets, editable, status, kind, search, onDestinationConsumed]);
  const placed = widgets.filter(item => item.placed !== false).length;
  const language=useLocale();
  const listed = useMemo(() => widgets.map((widget, index) => ({ widget, index })).filter(({ widget }) =>
    (status === 'all' || (widget.placed === false ? 'unplaced' : 'placed') === status) &&
    (kind === 'all' || (widget.kind || 'chart') === kind) &&
    `${title(widget)} ${kindName(widget)} ${typeLabel(widget)}`.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()))
    .sort((a, b) => sort === 'recent' ? b.index - a.index : sort === 'name' ? title(a.widget).localeCompare(title(b.widget),language) : kindName(a.widget).localeCompare(kindName(b.widget),language) || a.index - b.index), [widgets, status, kind, sort, search,language]);
  const placeable = listed.filter(({widget}) => widget.placed === false && widget.kind !== 'background' && canPlaceWidget(widget));
  const placeGroup = () => {
    const placed = onPlaceGroup(placeable.map(({widget}) => widget.id));
    setNoSpace(!placed);
    if (placed) requestAnimationFrame(() => undoRef.current?.focus({preventScroll:true}));
  };
  const undoGroup = () => {
    onUndoGroup?.();
    requestAnimationFrame(() => actionRef.current?.focus({preventScroll:true}));
  };
  return <section className="object-shelf" aria-label={t("대시보드 위젯 목록")}><div className="shelf-heading"><div><h2>{t("대시보드 위젯")}</h2><p>{t("캔버스로 끌어 배치하거나 다시 배치할 수 있습니다.")}</p></div><div className="shelf-placement-actions"><span role="status">{tx("{0}개 배치 · {1}개 미배치",[placed,widgets.length - placed])}</span>
      {editable && placeable.length > 1 && <button type="button" className={placed ? "button" : "button primary"} ref={actionRef} onClick={placeGroup} title={t('Arrange the matching unplaced widgets in rows below existing content.')}><LayoutGrid size={15} aria-hidden="true"/>{tx('Auto-place {0} widgets',[placeable.length])}</button>}
      {editable && onUndoGroup && <button type="button" className="text-button" ref={undoRef} onClick={undoGroup}><Undo2 size={15} aria-hidden="true"/>{t('Undo placement')}</button>}
    </div></div>
    {editable && noSpace && placeable.length > 1 && <p role="alert">{t('There is insufficient canvas space for this group. Place the widgets individually.')}</p>}
    <div className="shelf-filters"><div className="segmented" aria-label={t("배치 상태 필터")}>{([['all',t("전체")],['unplaced',t("미배치")],['placed',t("배치됨")]] as const).map(([value,label]) => <button key={value} aria-pressed={status === value} className={status === value ? 'active' : ''} onClick={() => setStatus(value)}>{label}</button>)}</div><input type="search" aria-label={t("위젯 검색")} value={search} onChange={event => setSearch(event.target.value)} placeholder={t("위젯 이름 검색")} /><select aria-label={t("위젯 유형 필터")} value={kind} onChange={event => setKind(event.target.value)}><option value="all">{t("모든 유형")}</option>{['chart','table','agent','analysis','text','markdown','image','background'].map(value => <option key={value} value={value}>{kindName({ kind: value } as Widget)}</option>)}</select><select aria-label={t("위젯 정렬")} value={sort} onChange={event => setSort(event.target.value as typeof sort)}><option value="recent">{t("최근 추가순")}</option><option value="name">{t("이름순")}</option><option value="type">{t("유형순")}</option></select></div>
    <div className="shelf-list">{listed.length ? listed.map(({ widget }) => <article onContextMenu={event=>contextMenu(event,[{label:t(widget.placed===false?'배치':'위치 보기'),disabled:widget.placed===false&&(!editable||!canPlaceWidget(widget)),run:()=>widget.placed===false?onPlace(widget.id):onFocus(widget.id)},{label:t('위젯 편집'),disabled:!editable||widget.kind==='analysis',run:()=>onEdit(widget)},{label:t('미배치 위젯로 이동'),disabled:!editable||widget.placed===false,run:()=>onUnplace(widget.id)},{label:t('위젯 삭제'),disabled:!editable,danger:true,run:()=>onRemove(widget.id)}])} tabIndex={0} className="shelf-card" key={widget.id} draggable={editable&&canPlaceWidget(widget)} onDragStart={event => { event.dataTransfer.setData('application/x-prism-widget', widget.id); event.dataTransfer.effectAllowed = 'move'; }}><Thumbnail widget={widget} /><div className="shelf-card-info"><strong title={title(widget)}>{title(widget)}</strong><span>{typeLabel(widget)} · <b className={widget.placed === false ? 'unplaced' : 'placed'}>{widget.placed === false ? t("미배치") : t("배치됨")}</b></span></div><div className="shelf-card-actions">{editable && <Grip size={14} className="shelf-grip" />}{widget.placed === false ? editable && <button ref={widget.id === destination ? destinationRef : undefined} className="text-button" disabled={!canPlaceWidget(widget)} title={!canPlaceWidget(widget)?t("이미지를 설정해 주세요."):undefined} onClick={() => onPlace(widget.id)}><Plus size={13} />{t("배치")}</button> : <button className="text-button" onClick={() => onFocus(widget.id)}><ArrowUpRight size={13} />{t("위치 보기")}</button>}{editable && <>{widget.kind !== 'analysis' && <button className="icon-button" onClick={() => onEdit(widget)} title={tr`${title(widget)} 편집`} aria-label={tr`${title(widget)} 편집`}><Pencil size={13} /></button>}{widget.placed !== false && <button className="icon-button" onClick={() => onUnplace(widget.id)} title={tr`${title(widget)} 미배치로 이동`} aria-label={tr`${title(widget)} 미배치로 이동`}><Archive size={13} /></button>}<button className="icon-button danger" onClick={() => onRemove(widget.id)} title={tr`${title(widget)} 삭제`} aria-label={tr`${title(widget)} 삭제`}><Trash2 size={13} /></button></>}</div></article>) : <div className="shelf-empty" role="status"><p>{widgets.length ? t("조건에 맞는 위젯가 없습니다.") : t("아직 위젯가 없습니다. 차트나 테이블을 추가하세요.")}</p>{widgets.length > 0 && <button className="button" onClick={() => { setSearch(''); setStatus('all'); setKind('all'); }}>{t("검색 조건 초기화")}</button>}</div>}</div>
  </section>;
}
