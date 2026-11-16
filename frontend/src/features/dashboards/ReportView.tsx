import {useEffect,useRef,useState,type ReactNode} from 'react';
import {useChartActivation} from '../charts/useChartActivation';
import {LayoutGrid,List} from 'lucide-react';
import {readingOrder} from '../../canvasLayout';
import {widgetTitleVisible,type Widget} from '../../types';
import {t} from '../../i18n';
import './reportView.css';
export function useReportView(boardId:string,presenting:boolean){
  const [narrow,setNarrow]=useState(()=>window.matchMedia('(max-width:700px)').matches);
  const [choice,setChoice]=useState<'auto'|'canvas'|'reading'>('auto');
  useEffect(()=>{const media=window.matchMedia('(max-width:700px)');const update=()=>setNarrow(media.matches);media.addEventListener('change',update);update();return()=>media.removeEventListener('change',update);},[]);
  useEffect(()=>setChoice('auto'),[boardId,presenting]);
  return {reading:presenting&&(choice==='reading'||choice==='auto'&&narrow),choose:(value:'canvas'|'reading')=>setChoice(value)};
}
export function ReportViewControls({reading,choose,exportControl}:{exportControl?:ReactNode;reading:boolean;choose:(value:'canvas'|'reading')=>void}){
  return <div className="report-view-controls" data-export-ignore="true" role="group" aria-label={t('Report layout')}><span>{t('Report layout')}</span><button type="button" className="button" aria-pressed={!reading} onClick={()=>choose('canvas')}><LayoutGrid size={15}/>{t('Canvas')}</button><button type="button" className="button" aria-pressed={reading} onClick={()=>choose('reading')}><List size={15}/>{t('Reading view')}</button>{exportControl}</div>;
}
/** A viewing projection only: no coordinates, sizes or layer definitions are saved. */
function ReadingItem({widget,renderWidget}:{widget:Widget;renderWidget:(widget:Widget)=>ReactNode}){
  const content=['text','markdown','image'].includes(widget.kind||'');
  const node=useRef<HTMLDivElement>(null),active=useChartActivation(node,!content);
  return <div ref={node} className={`report-reading-item ${content?'content':'visual'} ${widget.kind||'chart'}`} data-reading-widget-id={widget.id} data-chart-deferred={active?undefined:'true'} aria-busy={!active}>
    {content&&widgetTitleVisible(widget)&&<h3 className="content-widget-title">{widget.config.title}</h3>}{active?renderWidget(widget):<div className="loading" role="status">{t('Loading…')}</div>}
  </div>;
}
export function ReportReadingView({widgets,renderWidget}:{widgets:Widget[];renderWidget:(widget:Widget)=>ReactNode}){
  return <section className="report-reading" aria-label={t('Reading view')}>
    {widgets.some(widget=>widget.kind==='background'&&widget.placed!==false)&&<p className="small-note">{t('Use canvas view to see background layers.')}</p>}
    {readingOrder(widgets).map(widget=><ReadingItem key={widget.id} widget={widget} renderWidget={renderWidget}/>)}
  </section>;
}
