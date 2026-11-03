import { useMemo, useState } from 'react';
import { Archive, ArrowUpRight, Grip, Pencil, Plus, Trash2 } from 'lucide-react';
import type { Widget } from './types';

const kindName = (widget: Widget) => widget.kind === 'agent' ? 'AI 인사이트' : widget.kind === 'analysis' ? '분석 결과' : widget.kind === 'table' ? '테이블' : widget.kind === 'markdown' ? 'Markdown' : widget.kind === 'text' ? '텍스트' : widget.kind === 'image' ? '이미지' : widget.kind === 'background' ? '배경' : '차트';
const title = (widget: Widget) => widget.kind === 'text' || widget.kind === 'markdown' ? (widget.content || kindName(widget)).split('\n')[0].replace(/^#+\s*/, '').slice(0, 50) : widget.config?.title || kindName(widget);

function Thumbnail({ widget }: { widget: Widget }) {
  if (widget.kind === 'image' || widget.kind === 'background') return <div className="shelf-thumb image">{widget.content ? <img src={widget.content} alt="" /> : '이미지'}</div>;
  if (widget.kind === 'table') return <div className="shelf-thumb table"><div /><div /><div /><div /><div /><div /></div>;
  if (widget.kind === 'text' || widget.kind === 'markdown') return <div className="shelf-thumb note"><strong>{widget.kind === 'markdown' ? 'M↓' : 'T'}</strong><span>{(widget.content || '').replace(/[#*`]/g, '').slice(0, 38)}</span></div>;
  if (widget.kind === 'agent') return <div className="shelf-thumb note"><strong>✦</strong><span>AI 인사이트</span></div>;
  if (widget.kind === 'analysis') return <div className="shelf-thumb analysis"><span>Σ</span><i /><i /></div>;
  if (['scatter', 'bubble'].includes(widget.config?.kind)) return <div className="shelf-thumb scatter"><i /><i /><i /><i /></div>;
  if (['line', 'area'].includes(widget.config?.kind)) return <div className="shelf-thumb line"><svg width="50" height="36" viewBox="0 0 50 36" aria-hidden="true"><polyline fill="none" stroke="currentColor" strokeWidth="3" points="2,27 14,18 27,23 37,8 48,13" /></svg></div>;
  if (['pie', 'donut'].includes(widget.config?.kind)) return <div className="shelf-thumb pie"><i /></div>;
  return <div className="shelf-thumb chart"><i /><i /><i /><i /></div>;
}

export function ObjectShelf({ widgets, editable, onPlace, onUnplace, onFocus, onEdit, onRemove }: {
  widgets: Widget[]; editable: boolean; onPlace: (id: string) => void; onUnplace: (id: string) => void; onFocus: (id: string) => void;
  onEdit: (widget: Widget) => void; onRemove: (id: string) => void;
}) {
  const [status, setStatus] = useState<'all' | 'placed' | 'unplaced'>('all');
  const [kind, setKind] = useState('all');
  const [sort, setSort] = useState<'recent' | 'name' | 'type'>('recent');
  const [search, setSearch] = useState('');
  const placed = widgets.filter(item => item.placed !== false).length;
  const listed = useMemo(() => widgets.map((widget, index) => ({ widget, index })).filter(({ widget }) =>
    (status === 'all' || (widget.placed === false ? 'unplaced' : 'placed') === status) &&
    (kind === 'all' || (widget.kind || 'chart') === kind) &&
    `${title(widget)} ${kindName(widget)}`.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()))
    .sort((a, b) => sort === 'recent' ? b.index - a.index : sort === 'name' ? title(a.widget).localeCompare(title(b.widget)) : kindName(a.widget).localeCompare(kindName(b.widget)) || a.index - b.index), [widgets, status, kind, sort, search]);
  return <section className="object-shelf" aria-label="대시보드 위젯 목록"><div className="shelf-heading"><div><h2>대시보드 위젯</h2><p>캔버스로 끌어 배치하거나 다시 배치할 수 있습니다.</p></div><span>{placed}개 배치 · {widgets.length - placed}개 미배치</span></div>
    <div className="shelf-filters"><div className="segmented" aria-label="배치 상태 필터">{([['all','전체'],['unplaced','미배치'],['placed','배치됨']] as const).map(([value,label]) => <button key={value} aria-pressed={status === value} className={status === value ? 'active' : ''} onClick={() => setStatus(value)}>{label}</button>)}</div><input type="search" aria-label="위젯 검색" value={search} onChange={event => setSearch(event.target.value)} placeholder="위젯 이름 검색" /><select aria-label="위젯 유형 필터" value={kind} onChange={event => setKind(event.target.value)}><option value="all">모든 유형</option>{['chart','table','agent','analysis','text','markdown','image','background'].map(value => <option key={value} value={value}>{kindName({ kind: value } as Widget)}</option>)}</select><select aria-label="위젯 정렬" value={sort} onChange={event => setSort(event.target.value as typeof sort)}><option value="recent">최근 추가순</option><option value="name">이름순</option><option value="type">유형순</option></select></div>
    <div className="shelf-list">{listed.length ? listed.map(({ widget }) => <article className="shelf-card" key={widget.id} draggable={editable} onDragStart={event => { event.dataTransfer.setData('application/x-prism-widget', widget.id); event.dataTransfer.effectAllowed = 'move'; }}><Thumbnail widget={widget} /><div className="shelf-card-info"><strong title={title(widget)}>{title(widget)}</strong><span>{kindName(widget)} · <b className={widget.placed === false ? 'unplaced' : 'placed'}>{widget.placed === false ? '미배치' : '배치됨'}</b></span></div><div className="shelf-card-actions">{editable && <Grip size={14} className="shelf-grip" />}{widget.placed === false ? editable && <button className="text-button" onClick={() => onPlace(widget.id)}><Plus size={13} />배치</button> : <button className="text-button" onClick={() => onFocus(widget.id)}><ArrowUpRight size={13} />위치 보기</button>}{editable && <>{widget.kind !== 'analysis' && <button className="icon-button" onClick={() => onEdit(widget)} aria-label={`${title(widget)} 편집`}><Pencil size={13} /></button>}{widget.placed !== false && <button className="icon-button" onClick={() => onUnplace(widget.id)} aria-label={`${title(widget)} 미배치로 이동`}><Archive size={13} /></button>}<button className="icon-button danger" onClick={() => onRemove(widget.id)} aria-label={`${title(widget)} 삭제`}><Trash2 size={13} /></button></>}</div></article>) : <div className="shelf-empty" role="status"><p>{widgets.length ? '조건에 맞는 위젯가 없습니다.' : '아직 위젯가 없습니다. 차트나 테이블을 추가하세요.'}</p>{widgets.length > 0 && <button className="button" onClick={() => { setSearch(''); setStatus('all'); setKind('all'); }}>검색 조건 초기화</button>}</div>}</div>
  </section>;
}
