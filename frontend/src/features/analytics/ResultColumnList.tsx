import {useEffect, useId, useMemo, useRef, useState, type KeyboardEvent} from 'react';
import {Check, Search} from 'lucide-react';
import {t, useLocale} from '../../i18n';
import type {AnalysisResult} from '../../types';

type Props = {
  entries: NonNullable<AnalysisResult['column_results']>;
  selected: number;
  onSelect: (index: number) => void;
};

function revealOption(pane: HTMLDivElement, option: Element) {
  const bounds = pane.getBoundingClientRect();
  const item = option.getBoundingClientRect();
  // Scroll only the list, keeping the plot anchored in the page.
  if (item.top < bounds.top) pane.scrollTop += item.top - bounds.top;
  else if (item.bottom > bounds.bottom) pane.scrollTop += item.bottom - bounds.bottom;
}

export function ResultColumnList({entries, selected, onSelect}: Props) {
  const language = useLocale();
  const heading = useId();
  const list = useRef<HTMLDivElement>(null);
  const [query, setQuery] = useState('');
  const indices = useMemo(() => {
    const search = query.trim().toLocaleLowerCase(language);
    return entries.flatMap(({column}, index) =>
      column.toLocaleLowerCase(language).includes(search) ? [index] : []);
  }, [entries, query, language]);
  const tabStop = indices.includes(selected) ? selected : indices[0];

  useEffect(() => {
    const pane = list.current;
    const active = pane?.querySelector('[aria-selected="true"]');
    if (pane && active) revealOption(pane,active);
  }, [selected, indices]);

  function focusOption(index:number) {
    const pane=list.current;
    const option=pane?.querySelector<HTMLButtonElement>(`[data-column-index="${index}"]`);
    if(!pane||!option)return;
    option.focus({preventScroll:true});
    revealOption(pane,option);
  }

  function navigate(event: KeyboardEvent<HTMLDivElement>) {
    if (!(event.target instanceof HTMLButtonElement)) return;
    const position = indices.indexOf(Number(event.target.dataset.columnIndex));
    if (position < 0) return;
    let next: number;
    switch (event.key) {
      case 'Home': next = 0; break;
      case 'End': next = indices.length - 1; break;
      case 'ArrowDown': next = Math.min(position + 1, indices.length - 1); break;
      case 'ArrowUp': next = Math.max(position - 1, 0); break;
      default: return;
    }
    event.preventDefault();
    const index = indices[next];
    onSelect(index);
    focusOption(index);
  }

  return <div className="column-result-navigation">
    <div className="column-result-list-heading">
      <strong id={heading}>{t('Result column')}</strong>
      <span className="column-result-position" role="status">{selected + 1} / {entries.length}</span>
    </div>
    {entries.length > 1 && <label className="column-result-filter">
      <Search size={14} aria-hidden="true"/>
      <input type="search" aria-label={t('Search columns')} placeholder={t('Search columns')}
        value={query} onChange={event => setQuery(event.target.value)}
        onKeyDown={event => {
          if (event.key === 'Escape' && query) {
            event.preventDefault();
            event.stopPropagation();
            setQuery('');
          } else if (tabStop !== undefined && (event.key === 'ArrowDown' || event.key === 'Enter')) {
            event.preventDefault();
            if (event.key === 'Enter') onSelect(tabStop);
            focusOption(tabStop);
          }
        }}/>
    </label>}
    <div ref={list} className="column-result-options" role="listbox" aria-labelledby={heading} onKeyDown={navigate}>
      {indices.map(index => {
        const entry = entries[index];
        const active = index === selected;
        return <button type="button" role="option" key={index} data-column-index={index} aria-selected={active}
          tabIndex={index === tabStop ? 0 : -1} onClick={() => onSelect(index)}>
          <span className="column-result-option-name" title={entry.column}>{entry.column}</span>
          {entry.status === 'failed'
            ? <span className="column-result-option-status">{t('Failed')}</span>
            : active && <Check size={15} aria-hidden="true"/>}
        </button>;
      })}
    </div>
    {!indices.length && <p className="small-note" role="status">{t('No matching items.')}</p>}
  </div>;
}
