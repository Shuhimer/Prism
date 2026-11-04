/** Stable page IDs are shared by navigation, profile defaults, breadcrumbs and agent context. */
export type WorkspacePage='management'|'data'|'builder'|'dashboard'|'statistics'|'mining'|'modeler'|'relationships';
export const pageNames:Record<WorkspacePage,string>={management:'데이터 관리',data:'데이터 탐색',modeler:'데이터 전처리',relationships:'데이터 관계 모델',builder:'차트 빌더',dashboard:'대시보드 빌더',statistics:'Descriptive statistics & distributions',mining:'Clustering & dimension reduction'};
export const navigationGroups=[{label:'데이터',pages:['management','data','modeler','relationships']},{label:'Visualization',pages:['builder']},{label:'분석',pages:['statistics','mining']},{label:'보고',pages:['dashboard']}] as const;
export function pageGroup(page:WorkspacePage){return navigationGroups.find(group=>(group.pages as readonly string[]).includes(page))!.label;}
