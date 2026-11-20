import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import { createPortal } from 'react-dom';
import { ArrowRight, Database, LayoutDashboard, PanelsTopLeft, Search, X } from 'lucide-react';
import { t, useLocale } from '../../i18n';
import { useDialogFocus } from '../../useDialogFocus';
import type { Board, DatasetInfo } from '../../types';
import { workspaceSections, type ScreenDestination } from './navigationModel';
import './workspaceSearch.css';

type Destination = ScreenDestination | { kind: 'dataset' | 'board'; id: string };
type Entry = { name: string; group: string; target: Destination };
type Props = {
  categories: readonly { id: string; label: string }[];
  datasets: readonly Pick<DatasetInfo, 'id' | 'name'>[];
  boards: readonly Pick<Board, 'id' | 'name'>[];
  onOpen: (destination: Destination) => void;
  onClose: () => void;
};
const chunk = 40;
const iconFor = { dataset: Database, board: LayoutDashboard, page: PanelsTopLeft, analysis: PanelsTopLeft };
const normalize = (value: string) => value.trim().normalize('NFKC').toLocaleLowerCase();

export function WorkspaceSearch({ categories, datasets, boards, onOpen, onClose }: Props) {
  const language = useLocale();
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const [limit, setLimit] = useState(chunk);
  const list = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const listId = useId();
  const dialog = useDialogFocus(onClose);
  const index = useMemo(() => {
    const screens: Entry[] = workspaceSections(categories).flatMap(group =>
      group.items.map(item => ({ name: t(item.label), group: t(group.label), target: item.destination })));
    const data: Entry[] = datasets.map(({ id, name }) => ({ name, group: t('데이터셋'), target: { kind: 'dataset', id } }));
    const reports: Entry[] = boards.map(({ id, name }) => ({ name, group: t('대시보드'), target: { kind: 'board', id } }));
    // Give each resource type a place in the initial view, even in a large catalog.
    const entries = [...screens.slice(0, 2), ...data.slice(0, 2), ...reports.slice(0, 2),
      ...screens.slice(2), ...data.slice(2), ...reports.slice(2)];
    return entries.map(entry => ({ ...entry, title: normalize(entry.name), terms: normalize(entry.group + ' ' + entry.name) }));
  }, [categories, datasets, boards, language]);
  const matches = useMemo(() => {
    const term = normalize(query);
    if (!term) return index;
    const words = term.split(/\s+/);
    const rank = (title: string) => title === term ? 0 : title.startsWith(term) ? 1 : title.includes(term) ? 2 : 3;
    return index.filter(item => words.every(word => item.terms.includes(word)))
      .sort((a, b) => rank(a.title) - rank(b.title));
  }, [query, index]);
  const selected = Math.min(active, matches.length - 1);
  useEffect(() => {
    list.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' });
  }, [selected, query]);
  function keys(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing || event.keyCode === 229 || selected < 0) return;
    if (event.key === 'Enter') {
      event.preventDefault();
      onOpen(matches[selected].target);
    } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
      event.preventDefault();
      const next = Math.max(0, Math.min(matches.length - 1, selected + (event.key === 'ArrowDown' ? 1 : -1)));
      if (next >= limit) setLimit(limit + chunk);
      setActive(next);
    }
  }
  return createPortal(
    <div className="workspace-search-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
      <div ref={dialog} className="workspace-search-dialog" role="dialog" aria-modal="true" aria-label={t('Search workspace')}>
        <div className="workspace-search-field">
          <Search size={19} aria-hidden="true" />
          <input ref={input} type="text" role="combobox" aria-label={t('Search workspace')} aria-expanded="true"
            aria-autocomplete="list" aria-controls={listId} aria-activedescendant={selected < 0 ? undefined : listId + selected}
            placeholder={t('Search pages, datasets and dashboards')} value={query} onKeyDown={keys}
            onChange={event => { setQuery(event.target.value); setActive(0); setLimit(chunk); if (list.current) list.current.scrollTop = 0; }} />
          <button type="button" className="icon-button" aria-label={t('닫기')} onClick={onClose}><X size={17}/></button>
        </div>
        <div ref={list} id={listId} role="listbox" aria-label={t('검색 결과')} className="workspace-search-results">
          {matches.slice(0, limit).map((entry, position) => {
            const Icon = iconFor[entry.target.kind];
            return <button type="button" role="option" id={listId + position} key={entry.target.kind + ':' + entry.target.id}
              tabIndex={-1} aria-selected={position === selected} aria-posinset={position + 1} aria-setsize={matches.length}
              onClick={() => onOpen(entry.target)}>
              <Icon size={17} aria-hidden="true" /><span dir="auto">{entry.name}</span><small>{entry.group}</small>
              <ArrowRight size={15} aria-hidden="true" />
            </button>;
          })}
        </div>
        {!matches.length && <p role="status">{t('No matching items.')}</p>}
        {matches.length > limit && <button type="button" className="workspace-search-more" onClick={() => {
          setActive(limit);
          setLimit(limit + chunk);
          input.current?.focus();
        }}>{t('더 보기')}</button>}
      </div>
    </div>, document.body);
}

export function useWorkspaceSearch(enabled: boolean) {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!enabled) { setOpen(false); return; }
    const shortcut = (event: globalThis.KeyboardEvent) => {
      if (event.defaultPrevented || event.isComposing || event.repeat || event.altKey || event.shiftKey
        || !(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== 'k') return;
      const modals = document.querySelectorAll<HTMLElement>('[aria-modal="true"], dialog[open]');
      if (Array.from(modals).some(modal => modal.getClientRects().length)) {
        if (open) event.preventDefault();
        return;
      }
      event.preventDefault();
      setOpen(true);
    };
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, [enabled, open]);
  return [open, setOpen] as const;
}
