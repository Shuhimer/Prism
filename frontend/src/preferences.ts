export type Preferences={theme:'system'|'light'|'dark';timezone:string;default_page:'data'|'modeler'|'builder'|'dashboard'|'statistics'|'mining';auto_recommend:boolean};
export type Profile={subject:string;workspace:string;display_name:string;preferences:Preferences;role:'admin'|'member';status:'active'|'suspended';revision:number;mode:'local'|'cluster';authentication:'local'|'external';can_manage_accounts:boolean;bootstrap_admin:boolean};
export const pageLabels:Record<Preferences['default_page'],string>={data:'데이터 탐색',modeler:'데이터 모델링',builder:'차트 빌더',dashboard:'대시보드',statistics:'통계 분석',mining:'데이터 마이닝'};
export function applyProfile(profile:Profile){
  try{
    if(profile.preferences.theme==='system')localStorage.removeItem('prism.theme.v1');else localStorage.setItem('prism.theme.v1',profile.preferences.theme);
    localStorage.setItem('prism.timezone',profile.preferences.timezone);
    localStorage.setItem('prism.agent.auto',String(profile.preferences.auto_recommend));
  }catch{/* The profile remains usable if browser storage is unavailable. */}
  window.dispatchEvent(new Event('prism-preferences-change'));
}
export function formatDate(value?:string|null,dateOnly=false){
  if(!value)return '없음';const date=new Date(value);if(Number.isNaN(date.getTime()))return '알 수 없음';
  let timezone:string|undefined;try{timezone=localStorage.getItem('prism.timezone')||undefined;}catch{/* Browser timezone fallback. */}
  try{return dateOnly?date.toLocaleDateString('ko-KR',{timeZone:timezone}):date.toLocaleString('ko-KR',{timeZone:timezone});}catch{return date.toLocaleString('ko-KR');}
}
