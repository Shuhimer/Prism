/** Stable page IDs are shared by navigation, profile defaults, breadcrumbs and agent context. */
export type WorkspacePage='management'|'data'|'builder'|'dashboard'|'statistics'|'mining'|'modeler'|'relationships';
export const pageNames:Record<WorkspacePage,string>={management:'데이터 관리',data:'데이터 탐색',modeler:'데이터 전처리',relationships:'데이터 관계 모델',builder:'차트 빌더',dashboard:'대시보드 빌더',statistics:'Descriptive statistics & distributions',mining:'Clustering & dimension reduction'};
export const navigationGroups=[{label:'데이터',pages:['management','data','modeler','relationships']},{label:'Visualization',pages:['builder']},{label:'분석',pages:['statistics','mining']},{label:'보고',pages:['dashboard']}] as const;
export function pageGroup(page:WorkspacePage){return navigationGroups.find(group=>(group.pages as readonly string[]).includes(page))!.label;}

export type ScreenDestination = { kind: 'page'; id: WorkspacePage } | { kind: 'analysis'; id: string };
type ScreenItem = { label: string; destination: ScreenDestination };

/** Both the menus and workspace search use the server's available analysis categories. */
export function workspaceSections(categories: readonly { id: string; label: string }[]) {
  return navigationGroups.map(group => {
    const items: ScreenItem[] = group.label === '분석'
      ? [
          { id: 'guide', label: 'Analysis guide' },
          ...categories,
          { id: 'history', label: 'Analysis history & comparison' },
        ].map(item => ({ label: item.label, destination: { kind: 'analysis', id: item.id } }))
      : group.pages.map(id => ({ label: pageNames[id], destination: { kind: 'page', id } }));
    return { label: group.label, items };
  });
}
