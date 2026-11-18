import {canPlaceWidget} from './features/dashboards/widgetPolicy';
import {useContextMenu} from './features/context-menu/ContextMenu';
import { useLocale, t, tr, tx } from './i18n';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Archive, ArrowUpRight, Grip, Pencil, Plus, Trash2 } from 'lucide-react';
import type { Widget } from './types';

const kindName = (widget: Widget) => widget.kind === 'agent' ? t("AI 인사이트") : widget.kind === 'analysis' ? t("분석 결과") : widget.kind === 'table' ? t("테이블") : widget.kind === 'markdown' ? 'Markdown' : widget.kind === 'text' ? t("텍스트") : widget.kind === 'image' ? t("이미지") : widget.kind === 'background' ? t("배경") : t("차트");
const title = (widget: Widget) => widget.kind === 'text' || widget.kind === 'markdown' ? (widget.content || kindName(widget)).split('\n')[0].replace(/^#+\s*/, '').slice(0, 50) : widget.config?.title || kindName(widget);

function Thumbnail({ widget }: { widget: Widget }) {
  if (widget.kind === 'image' || widget.kind === 'background') return <div className="shelf-thumb image">{widget.content ? <img src={widget.content} alt="" /> : t("이미지")}</div>;
  if (widget.kind === 'table') return <div className="shelf-thumb table"><div /><div /><div /><div /><div /><div /></div>;
  if (widget.kind === 'text' || widget.kind === 'markdown') return <div className="shelf-thumb note"><strong>{widget.kind === 'markdown' ? 'M↓' : 'T'}</strong><span>{(widget.content || '').replace(/[#*`]/g, '').slice(0, 38)}</span></div>;
  if (widget.kind === 'agent') return <div className="shelf-thumb note"><strong>✦</strong><span>{t("AI 인사이트")}</span></div>;
  if (widget.kind === 'analysis') return <div className="shelf-thumb analysis"><span>Σ</span><i /><i /></div>;
  if (['scatter', 'bubble'].includes(widget.config?.kind)) return <div className="shelf-thumb scatter"><i /><i /><i /><i /></div>;
  if (['line', 'area'].includes(widget.config?.kind)) return <div className="shelf-thumb line"><svg width="50" height="36" viewBox="0 0 50 36" aria-hidden="true"><polyline fill="none" stroke="currentColor" strokeWidth="3" points="2,27 14,18 27,23 37,8 48,13" /></svg></div>;
  if (['pie', 'donut'].includes(widget.config?.kind)) return <div className="shelf-thumb pie"><i /></div>;
  return <div className="shelf-thumb chart"><i /><i /><i /><i /></div>;
}

export function ObjectShelf({ showUnplacedRequest, destination, onDestinationConsumed, widgets, editable, onPlace, onUnplace, onFocus, onEdit, onRemove }: {
  showUnplacedRequest?:number; destination?:string; onDestinationConsumed?: (id: string) => void; widgets: Widget[]; editable: boolean; onPlace: (id: string) => void; onUnplace: (id: string) => void; onFocus: (id: string) => void;
  onEdit: (widget: Widget) => void; onRemove: (id: string) => void;
}) {
  const contextMenu=useContextMenu();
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
    `${title(widget)} ${kindName(widget)}`.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()))
    .sort((a, b) => sort === 'recent' ? b.index - a.index : sort === 'name' ? title(a.widget).localeCompare(title(b.widget),language) : kindName(a.widget).localeCompare(kindName(b.widget),language) || a.index - b.index), [widgets, status, kind, sort, search,language]);
  return <section className="object-shelf" aria-label={t("대시보드 위젯 목록")}><div className="shelf-heading"><div><h2>{t("대시보드 위젯")}</h2><p>{t("캔버스로 끌어 배치하거나 다시 배치할 수 있습니다.")}</p></div><span>{tx("{0}개 배치 · {1}개 미배치",[placed,widgets.length - placed])}</span></div>
    <div className="shelf-filters"><div className="segmented" aria-label={t("배치 상태 필터")}>{([['all',t("전체")],['unplaced',t("미배치")],['placed',t("배치됨")]] as const).map(([value,label]) => <button key={value} aria-pressed={status === value} className={status === value ? 'active' : ''} onClick={() => setStatus(value)}>{label}</button>)}</div><input type="search" aria-label={t("위젯 검색")} value={search} onChange={event => setSearch(event.target.value)} placeholder={t("위젯 이름 검색")} /><select aria-label={t("위젯 유형 필터")} value={kind} onChange={event => setKind(event.target.value)}><option value="all">{t("모든 유형")}</option>{['chart','table','agent','analysis','text','markdown','image','background'].map(value => <option key={value} value={value}>{kindName({ kind: value } as Widget)}</option>)}</select><select aria-label={t("위젯 정렬")} value={sort} onChange={event => setSort(event.target.value as typeof sort)}><option value="recent">{t("최근 추가순")}</option><option value="name">{t("이름순")}</option><option value="type">{t("유형순")}</option></select></div>
    <div className="shelf-list">{listed.length ? listed.map(({ widget }) => <article onContextMenu={event=>contextMenu(event,[{label:t(widget.placed===false?'배치':'위치 보기'),disabled:widget.placed===false&&(!editable||!canPlaceWidget(widget)),run:()=>widget.placed===false?onPlace(widget.id):onFocus(widget.id)},{label:t('위젯 편집'),disabled:!editable||widget.kind==='analysis',run:()=>onEdit(widget)},{label:t('미배치 위젯로 이동'),disabled:!editable||widget.placed===false,run:()=>onUnplace(widget.id)},{label:t('위젯 삭제'),disabled:!editable,danger:true,run:()=>onRemove(widget.id)}])} tabIndex={0} className="shelf-card" key={widget.id} draggable={editable&&canPlaceWidget(widget)} onDragStart={event => { event.dataTransfer.setData('application/x-prism-widget', widget.id); event.dataTransfer.effectAllowed = 'move'; }}><Thumbnail widget={widget} /><div className="shelf-card-info"><strong title={title(widget)}>{title(widget)}</strong><span>{kindName(widget)} · <b className={widget.placed === false ? 'unplaced' : 'placed'}>{widget.placed === false ? t("미배치") : t("배치됨")}</b></span></div><div className="shelf-card-actions">{editable && <Grip size={14} className="shelf-grip" />}{widget.placed === false ? editable && <button ref={widget.id === destination ? destinationRef : undefined} className="text-button" disabled={!canPlaceWidget(widget)} title={!canPlaceWidget(widget)?t("이미지를 설정해 주세요."):undefined} onClick={() => onPlace(widget.id)}><Plus size={13} />{t("배치")}</button> : <button className="text-button" onClick={() => onFocus(widget.id)}><ArrowUpRight size={13} />{t("위치 보기")}</button>}{editable && <>{widget.kind !== 'analysis' && <button className="icon-button" onClick={() => onEdit(widget)} title={tr`${title(widget)} 편집`} aria-label={tr`${title(widget)} 편집`}><Pencil size={13} /></button>}{widget.placed !== false && <button className="icon-button" onClick={() => onUnplace(widget.id)} title={tr`${title(widget)} 미배치로 이동`} aria-label={tr`${title(widget)} 미배치로 이동`}><Archive size={13} /></button>}<button className="icon-button danger" onClick={() => onRemove(widget.id)} title={tr`${title(widget)} 삭제`} aria-label={tr`${title(widget)} 삭제`}><Trash2 size={13} /></button></>}</div></article>) : <div className="shelf-empty" role="status"><p>{widgets.length ? t("조건에 맞는 위젯가 없습니다.") : t("아직 위젯가 없습니다. 차트나 테이블을 추가하세요.")}</p>{widgets.length > 0 && <button className="button" onClick={() => { setSearch(''); setStatus('all'); setKind('all'); }}>{t("검색 조건 초기화")}</button>}</div>}</div>
  </section>;
}
