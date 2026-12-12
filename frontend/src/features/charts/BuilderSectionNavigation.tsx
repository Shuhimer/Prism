import {useId,useRef,type RefObject} from 'react';
import {ChartNoAxesCombined,Eye,Settings2} from 'lucide-react';
import {t} from '../../i18n';
import './builderNavigation.css';
/** Move through one document; never hide or remount the chart or its settings. */
export function useBuilderSections(){
  const id=useId();
  const gallery=useRef<HTMLElement>(null),preview=useRef<HTMLElement>(null),settings=useRef<HTMLElement>(null);
  return {gallery,preview,settings,galleryId:`${id}-types`,previewId:`${id}-preview`,settingsId:`${id}-settings`};
}
export function BuilderSectionNavigation({sections,onSettings}:{sections:ReturnType<typeof useBuilderSections>;onSettings:()=>void}){
  function jump(target:RefObject<HTMLElement|null>){
    target.current?.focus({preventScroll:true});
    target.current?.scrollIntoView({block:'start',behavior:'instant'});
  }
  return <nav className="builder-section-nav" aria-label={t('Chart builder sections')}>
    <button type="button" className="button" aria-controls={sections.galleryId} onClick={()=>jump(sections.gallery)}><ChartNoAxesCombined size={16}/>{t('차트 유형')}</button>
    <button type="button" className="button" aria-controls={sections.previewId} onClick={()=>jump(sections.preview)}><Eye size={16}/>{t('미리보기')}</button>
    <button type="button" className="button" aria-controls={sections.settingsId} onClick={onSettings}><Settings2 size={16}/>{t('차트 설정')}</button>
  </nav>;
}
