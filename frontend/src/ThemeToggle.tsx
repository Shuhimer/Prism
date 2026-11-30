import { t } from './i18n';
import { useEffect, useState } from 'react';
import { Monitor, Moon, Sun } from 'lucide-react';
type Theme = 'light' | 'dark';
const KEY = 'prism.theme.v1';
function stored(): Theme | null {
  try { const value = localStorage.getItem(KEY); return value === 'light' || value === 'dark' ? value : null; } catch { return null; }
}
export function applyTheme(preference: Theme | null): Theme {
  const theme = preference ?? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  const changed=document.documentElement.dataset.theme!==theme;
  if(changed)document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
  if(changed)window.dispatchEvent(new Event('prism-theme-change'));
  return theme;
}
export function ThemeToggle({onPreferenceChange}:{onPreferenceChange?:(theme:Theme|null)=>void}) {
  const [preference, setPreference] = useState<Theme | null>(stored);
  useEffect(() => {
    applyTheme(preference);
    const media = matchMedia('(prefers-color-scheme: dark)');
    const change = () => { if (!preference) applyTheme(null); };
    const sync = (event: StorageEvent) => { if (event.key === KEY || event.key === null) setPreference(stored()); };
    const preferences=()=>setPreference(stored());
    window.addEventListener('prism-preferences-change',preferences);
    media.addEventListener('change', change); window.addEventListener('storage', sync);
    return () => { window.removeEventListener('prism-preferences-change',preferences); media.removeEventListener('change', change); window.removeEventListener('storage', sync); };
  }, [preference]);
  const choose = (value: Theme | null) => {
    try { if (value) localStorage.setItem(KEY, value); else localStorage.removeItem(KEY); } catch { /* session preference still works */ }
    setPreference(value); applyTheme(value); onPreferenceChange?.(value);
  };
  return <div className="theme-controls" role="group" aria-label={t("화면 테마")}>
    <button type="button" className="icon-button" aria-label={t("라이트")} aria-pressed={preference === 'light'} title={t("라이트 테마로 전환")} onClick={() => choose('light')}><Sun size={17}/></button>
    <button type="button" className="icon-button" aria-label={t("다크 테마")} aria-pressed={preference === 'dark'} title={t("다크 테마로 전환")} onClick={() => choose('dark')}><Moon size={17}/></button>
    <button type="button" className="icon-button" aria-label={t("시스템 테마 사용")} aria-pressed={preference === null} title={t("시스템 테마 사용")} onClick={() => choose(null)}><Monitor size={17}/></button>
  </div>;
}
