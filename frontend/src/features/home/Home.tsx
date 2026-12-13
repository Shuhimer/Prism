import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Check, ChevronRight, FolderClosed, FolderOpen, LayoutDashboard, LockKeyhole, Plus, Search } from 'lucide-react';
import { api, post } from '../../api';
import { t, tx, useLocale } from '../../i18n';
import { ThemeToggle } from '../../ThemeToggle';
import type { Board } from '../../types';
import { WidgetGlyph, widgetTitle } from '../dashboards/WidgetGlyph';
import { PrismBrand } from './PrismBrand';
import { workspaceHref } from './workspaceUrl';
import './home.css';

type Workspace = { id: string; name: string; available: boolean };
type Directory = { workspaces: Workspace[]; current: string; can_create: boolean; mode: string };

function DashboardLibrary({ workspace, mode }: { workspace: Workspace; mode: string }) {
  const [boards, setBoards] = useState<Board[]>();
  const [search, setSearch] = useState('');
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const searchInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const suffix = '?__workspace=' + encodeURIComponent(workspace.id);

    async function load() {
      try {
        const [owned, shared] = await Promise.all([
          api<Board[]>('/dashboards' + suffix, options),
          mode === 'cluster' ? api<Board[]>('/shared-dashboards' + suffix, options) : [],
        ]);
        if (!controller.signal.aborted) {
          setBoards([...owned, ...shared.map(board => ({ ...board, shared: true }))]);
        }
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : String(cause));
      }
    }

    void load();
    return () => controller.abort();
  }, [workspace.id, mode, retry]);

  const query = search.trim().toLocaleLowerCase();
  const listed = boards?.filter(board => board.name.toLocaleLowerCase().includes(query));
  return (
    <section className="home-detail" id="home-workspace-detail" aria-labelledby="home-active-workspace">
      <header className="home-detail-header">
        <h2 id="home-active-workspace"><FolderOpen size={28} aria-hidden="true" />{workspace.name}</h2>
        <a className="button primary home-open" href={workspaceHref(workspace.id)}>
          {t('Open workspace')}<ArrowRight size={16} aria-hidden="true" />
        </a>
      </header>

      <section className="home-library" aria-labelledby="home-dashboards">
        <div className="home-library-heading">
          <div>
            <h3 id="home-dashboards" aria-live="polite" aria-atomic="true">
              {t('Dashboards')}
              {listed && <span className="home-count">{listed.length}</span>}
            </h3>
            {!!boards?.length && <p>{t('View and filter without editing.')}</p>}
          </div>
          {!!boards?.length && (
            <label className="home-search">
              <Search size={16} aria-hidden="true" />
              <input ref={searchInput} type="search" aria-label={t('Search dashboards')} placeholder={t('Search dashboards')}
                value={search} onChange={event => setSearch(event.target.value)} />
            </label>
          )}
        </div>
        {error ? (
          <div className="error-banner" role="alert">
            {error}<button className="button" onClick={() => { setError(''); setRetry(value => value + 1); }}>{t('다시 시도')}</button>
          </div>
        ) : !listed ? (
          <p className="home-empty" role="status">{t('불러오는 중')}</p>
        ) : listed.length ? (
          <ul className="home-dashboards">
            {listed.map(board => {
              const placed = board.widgets.filter(widget => widget.placed !== false);
              const widgetCount = placed.length === 1 ? t('1 widget') : t('{0} widgets').replace('{0}', String(placed.length));
              return (
                <li key={(board.shared ? 'shared:' : 'owned:') + board.id}>
                  <a className="home-board" href={workspaceHref(workspace.id, board.id, board.shared)}>
                    <span className="home-board-symbol" aria-hidden="true">
                      {placed.length ? <WidgetGlyph widget={placed[0]} size={24} /> : <LayoutDashboard size={24} />}
                    </span>
                    <div className="home-board-description">
                      <h4>{board.name}</h4>
                      {placed.length > 0 && <p>{placed.slice(0, 6).map(widgetTitle).join(' · ')}</p>}
                    </div>
                    <small>{widgetCount}</small>
                    <ChevronRight className="home-chevron" size={17} aria-hidden="true" />
                  </a>
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="home-empty">
            <LayoutDashboard size={22} aria-hidden="true" />
            <p role="status">{boards?.length ? t('No matching dashboards.') : t('Open the workspace to create your first dashboard from charts and analysis results.')}</p>
            {!!boards?.length && (
              <button className="button" onClick={() => { setSearch(''); searchInput.current?.focus(); }}>{t('Clear search')}</button>
            )}
          </div>
        )}
      </section>
    </section>
  );
}

export function Home() {
  const language = useLocale();
  const [directory, setDirectory] = useState<Directory>();
  const [selected, setSelected] = useState('');
  const [workspaceQuery, setWorkspaceQuery] = useState('');
  const [focusedWorkspace, setFocusedWorkspace] = useState('');
  const workspaceSearch = useRef<HTMLInputElement>(null);
  const [directoryError, setDirectoryError] = useState('');
  const [retry, setRetry] = useState(0);
  const [name, setName] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState('');
  const createPending = useRef(false);
  const createTrigger = useRef<HTMLButtonElement>(null);
  const workspaceList = useRef<HTMLUListElement>(null);
  const selectedButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    api<Directory>('/workspaces', { signal: controller.signal }).then(value => {
      if (controller.signal.aborted) return;
      const available = value.workspaces.filter(workspace => workspace.available);
      setDirectory(value);
      setSelected(previous => {
        const choice = available.find(workspace => workspace.id === previous)
          ?? available.find(workspace => workspace.id === value.current)
          ?? available[0];
        return choice?.id ?? '';
      });
    }).catch(cause => {
      if (!controller.signal.aborted) setDirectoryError(cause instanceof Error ? cause.message : String(cause));
    });
    return () => controller.abort();
  }, [retry]);

  useEffect(() => {
    const list = workspaceList.current;
    const button = selectedButton.current;
    if (!list || !button) return;
    const bounds = list.getBoundingClientRect();
    const item = button.getBoundingClientRect();
    if (item.bottom > bounds.bottom) list.scrollTop += item.bottom - bounds.bottom;
    else if (item.top < bounds.top) list.scrollTop -= bounds.top - item.top;
  }, [selected, directory, workspaceQuery]);

  function closeCreate() {
    setShowCreate(false);
    setCreateError('');
    setName('');
    createTrigger.current?.focus();
  }

  async function create() {
    if (createPending.current || !name.trim()) return;
    createPending.current = true;
    setCreating(true);
    setCreateError('');
    try {
      const workspace = await api<Workspace>('/workspaces', post({ name: name.trim() }));
      setDirectory(previous => previous && ({ ...previous, workspaces: [...previous.workspaces, workspace] }));
      setSelected(workspace.id);
      setWorkspaceQuery('');
      setFocusedWorkspace(workspace.id);
      closeCreate();
      setDirectoryError('');
      setRetry(value => value + 1);
    } catch (cause) {
      setCreateError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      createPending.current = false;
      setCreating(false);
    }
  }

  const active = directory?.workspaces.find(workspace => workspace.available && workspace.id === selected);
  const term = workspaceQuery.trim().normalize().toLocaleLowerCase();
  const workspaces = directory?.workspaces.filter(workspace => workspace.name.normalize().toLocaleLowerCase().includes(term)) ?? [];
  // Keep one Tab stop in the directory, including when the selected space is filtered out.
  const tabStop = workspaces.find(space => space.available && space.id === focusedWorkspace)
    ?? workspaces.find(space => space.available && space.id === selected)
    ?? workspaces.find(space => space.available);
  return (
    <div className="home-page">
      <header className="home-header">
        <div className="home-header-inner">
          <a href="/" className="home-brand" aria-label="Prism"><PrismBrand /></a>
          <span className="home-header-divider" aria-hidden="true" />
          <h1>{t('Home')}</h1>
          <ThemeToggle />
        </div>
      </header>
      <main className="home-content" aria-label={t('Home')}>
        {directoryError && (
          <div role="alert" className="error-banner">{directoryError}
            <button className="button" onClick={() => { setDirectoryError(''); setRetry(value => value + 1); }}>{t('다시 시도')}</button>
          </div>
        )}
        {!directory && !directoryError && <p role="status">{t('불러오는 중')}</p>}
        {directory && (
          <div className="home-directory">
            <section className="home-picker" aria-labelledby="home-workspaces">
              <h2 id="home-workspaces">{t('Workspaces')}<span className="home-count" aria-live="polite">
                {term ? tx('{0} / {1}', [workspaces.length, directory.workspaces.length]) : workspaces.length}
              </span></h2>
              {directory.workspaces.length > 1 && <label className="home-search home-workspace-search">
                <Search size={16} aria-hidden="true" />
                <input type="search" ref={workspaceSearch} value={workspaceQuery}
                  aria-label={t('Search workspaces')} placeholder={t('Search workspaces')}
                  aria-controls="home-workspace-list" onChange={event => { setWorkspaceQuery(event.target.value); setFocusedWorkspace(''); }}
                  onKeyDown={event => {
                    if (event.nativeEvent.isComposing || event.keyCode === 229) return;
                    if (event.key === 'ArrowDown' || event.key === 'Enter') {
                      const button = workspaceList.current?.querySelector<HTMLButtonElement>('button:not(:disabled)');
                      if (button) { event.preventDefault(); button.focus(); }
                    } else if (event.key === 'Escape' && workspaceQuery) {
                      event.preventDefault();
                      setWorkspaceQuery('');
                    }
                  }} />
              </label>}
              <ul className="home-workspaces" ref={workspaceList} id="home-workspace-list"
                onKeyDown={event => {
                  if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
                  const items = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('button:not(:disabled)'));
                  const index = items.indexOf(event.target as HTMLButtonElement);
                  if (index === -1) return;
                  event.preventDefault();
                  const nextIndex = event.key === 'Home' ? 0 : event.key === 'End' ? items.length - 1
                    : Math.max(0, Math.min(items.length - 1, index + (event.key === 'ArrowDown' ? 1 : -1)));
                  items[nextIndex].focus();
                }}>
                {workspaces.map(workspace => {
                  const isSelected = active?.id === workspace.id;
                  return (
                    <li key={workspace.id}>
                      <button className="home-workspace-select" ref={isSelected ? selectedButton : undefined}
                        aria-pressed={isSelected} aria-controls="home-workspace-detail"
                        tabIndex={tabStop?.id === workspace.id ? 0 : -1} onFocus={() => setFocusedWorkspace(workspace.id)}
                        disabled={!workspace.available} onClick={() => setSelected(workspace.id)}>
                        {workspace.available
                          ? <FolderClosed size={17} aria-hidden="true" />
                          : <LockKeyhole size={17} aria-hidden="true" />}
                        <span>{workspace.name}{!workspace.available && <small>{t('Access suspended')}</small>}</span>
                        {isSelected && <Check className="home-selected-mark" size={15} aria-hidden="true" />}
                      </button>
                    </li>
                  );
                })}
              </ul>
              {!workspaces.length && term && <div className="home-empty">
                <p role="status">{t('No matching workspaces.')}</p>
                <button type="button" className="button" onClick={() => { setWorkspaceQuery(''); workspaceSearch.current?.focus(); }}>{t('Clear search')}</button>
              </div>}
              {directory.can_create && (
                <div className="home-create-area">
                  <button type="button" ref={createTrigger} className="home-new" aria-expanded={showCreate}
                    aria-controls={showCreate ? 'home-create-form' : undefined} aria-disabled={creating}
                    onClick={() => {
                      if (creating) return;
                      if (showCreate) closeCreate();
                      else setShowCreate(true);
                    }}>
                    <Plus size={16} aria-hidden="true" />{t('New workspace')}
                  </button>
                  {showCreate && (
                    <form id="home-create-form" className="home-create" onSubmit={event => { event.preventDefault(); void create(); }}
                      onKeyDown={event => { if (event.key === 'Escape' && !creating) { event.preventDefault(); closeCreate(); } }}>
                      <label className="field"><span>{t('Workspace name')}</span>
                        <input autoFocus value={name} onChange={event => { setName(event.target.value); setCreateError(''); }}
                          maxLength={80} required disabled={creating} />
                      </label>
                      {createError && <p className="home-create-error" role="alert">{createError}</p>}
                      <div className="home-create-actions">
                        <button type="submit" className="button" disabled={creating || !name.trim()}>{t('Create workspace')}</button>
                        <button type="button" className="button" disabled={creating} onClick={closeCreate}>{t('취소')}</button>
                      </div>
                    </form>
                  )}
                </div>
              )}
            </section>
            {active ? (
              <DashboardLibrary key={active.id} workspace={active} mode={directory.mode} />
            ) : (
              <p id="home-workspace-detail" className="home-empty" role="status">{t('No workspaces available.')}</p>
            )}
          </div>
        )}
        <footer className="home-resources">
          <a href={`https://github.com/Shuhimer/Prism/blob/master/docs/product/${language === 'ko' ? 'user-guide.ko.md' : 'user-guide.md'}`} hrefLang={language === 'ko' ? 'ko' : 'en'}>{t('User guide')}</a>
        </footer>
      </main>
    </div>
  );
}
