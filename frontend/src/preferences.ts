import { t, configureLanguage, locale, timezone, type LanguageChoice, type LanguagePolicy } from './i18n';
export type Preferences={language:LanguageChoice;theme:'system'|'light'|'dark';timezone:string;default_page:'data'|'modeler'|'relationships'|'builder'|'dashboard'|'statistics'|'mining';auto_recommend:boolean};
export type Profile={subject:string;workspace:string;workspace_name?:string;display_name:string;preferences:Preferences;role:'admin'|'member';status:'active'|'suspended';revision:number;mode:'local'|'cluster';authentication:'local'|'external';can_manage_accounts:boolean;language_policy:LanguagePolicy;bootstrap_admin:boolean};
export const pageLabels:Record<Preferences['default_page'],string>={get relationships(){return t('데이터 관계 모델');},get data(){return t("데이터 탐색");},get modeler(){return t("데이터 연결·준비");},get builder(){return t("차트 빌더");},get dashboard(){return t("대시보드");},get statistics(){return t("Descriptive statistics & distributions");},get mining(){return t("Clustering & dimension reduction");}};
export function applyProfile(profile:Profile){
  void configureLanguage(profile.preferences.language||'default',profile.language_policy||{language:'system',revision:0},profile.preferences.timezone||'default');
  try{
    if(profile.preferences.theme==='system')localStorage.removeItem('prism.theme.v1');else localStorage.setItem('prism.theme.v1',profile.preferences.theme);
    localStorage.setItem('prism.agent.auto',String(profile.preferences.auto_recommend));
  }catch{/* The profile remains usable if browser storage is unavailable. */}
  window.dispatchEvent(new Event('prism-preferences-change'));
}
export function formatDate(value?:string|null,dateOnly=false){
  if(!value)return t("없음");const date=new Date(value);if(Number.isNaN(date.getTime()))return t("알 수 없음");
  const zone=timezone();
  try{return dateOnly?date.toLocaleDateString(locale(),{timeZone:zone}):date.toLocaleString(locale(),{timeZone:zone});}catch{return date.toLocaleString(locale());}
}
