/** Workspace selection is tab-local; the server checks membership on every request. */
export function selectedWorkspace(): string {
  return new URLSearchParams(window.location.search).get('workspace') || '';
}
export function scopedApiUrl(path: string): string {
  const url = new URL(`/api${path}`, window.location.origin);
  if (!url.searchParams.has('__workspace') && selectedWorkspace()) url.searchParams.set('__workspace', selectedWorkspace());
  return url.pathname + url.search;
}
export function workspaceHref(workspace: string, board?: string, shared = false): string {
  const query = new URLSearchParams({ workspace, view: board ? 'report' : 'work' });
  if (board) query.set(shared ? 'shared' : 'board', board);
  return '/?' + query;
}
export function homeHref(workspace = selectedWorkspace()): string {
  return workspace ? '/?' + new URLSearchParams({ workspace }) : '/';
}
