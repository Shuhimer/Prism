import { pageNames, type WorkspacePage } from './features/navigation/navigationModel';
import { t, configureLanguage, locale, timezone, type LanguageChoice, type LanguagePolicy } from './i18n';
export type Preferences={language:LanguageChoice;theme:'system'|'light'|'dark';timezone:string;default_page:WorkspacePage;navigation_position?:'left'|'top';show_library?:boolean;auto_recommend:boolean};
export type Profile={prompt_metrics_enabled?:boolean;subject:string;workspace:string;workspace_name?:string;display_name:string;preferences:Preferences;role:'admin'|'member';status:'active'|'suspended';revision:number;mode:'local'|'cluster';authentication:'local'|'external';can_manage_accounts:boolean;language_policy:LanguagePolicy;bootstrap_admin:boolean};
export const pageLabels=new Proxy(pageNames,{get:(target,key:string)=>t(target[key as WorkspacePage])});
const PENDING_THEME_KEY='prism.theme.pending.v1';
// Long enough to survive a reload during a slow save, short enough not to undo a later choice elsewhere.
const PENDING_THEME_MS=5*60*1000;
type PendingTheme={theme:Preferences['theme'];owner:string|null;savedAt:number};
const themeOwner=(profile:Profile)=>JSON.stringify([profile.workspace,profile.subject]);
function readPendingTheme():PendingTheme|null{
  try{
    const value=JSON.parse(localStorage.getItem(PENDING_THEME_KEY)||'null') as PendingTheme|null;
    const age=Date.now()-(value?.savedAt??0);
    return value&&['system','light','dark'].includes(value.theme)&&age>=0&&age<PENDING_THEME_MS?value:null;
  }catch{return null;}
}
/** Remember a theme choice until the server confirms it. */
export function markPendingTheme(theme:Preferences['theme'],profile:Profile|null){
  try{localStorage.setItem(PENDING_THEME_KEY,JSON.stringify({theme,owner:profile&&themeOwner(profile),savedAt:Date.now()}));}catch{/* The save still runs without reload recovery. */}
}
/** Forget the pending choice. Pass a theme to keep a newer, different choice. */
export function clearPendingTheme(theme?:Preferences['theme']){
  try{if(!theme||readPendingTheme()?.theme===theme)localStorage.removeItem(PENDING_THEME_KEY);}catch{/* Nothing was stored. */}
}
/** Prefer a choice that a reload interrupted over the older profile the server returned. */
export function withPendingTheme(profile:Profile):Profile{
  const pending=readPendingTheme();
  if(!pending||(pending.owner!==null&&pending.owner!==themeOwner(profile)))return profile;
  return {...profile,preferences:{...profile.preferences,theme:pending.theme}};
}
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
