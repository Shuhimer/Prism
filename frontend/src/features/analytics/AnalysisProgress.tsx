import {useEffect,useState} from 'react';
import {LoaderCircle} from 'lucide-react';
import {t,tx} from '../../i18n';
import type {Job} from '../../types';

/** Honest worker states, not an estimated completion percentage. The timer stays local. */
export function AnalysisProgress({restoring,status,cancelling,error,onCancel}:{restoring:boolean;status:Job['status']|null;cancelling:boolean;error:string;onCancel?:()=>void}) {
 const [seconds,setSeconds]=useState(0);
 useEffect(()=>{const started=performance.now();const timer=window.setInterval(()=>setSeconds(Math.floor((performance.now()-started)/1000)),1000);return()=>window.clearInterval(timer);},[]);
 const title=restoring?'결과를 불러오는 중…':cancelling?'Cancelling analysis…':status==='queued'?'Queued for analysis…':status==='running'?'선택한 변수로 분석을 실행하고 있습니다…':'Starting analysis…';
 const detail=restoring?'Loading the saved result. No new analysis is started.':status==='queued'?'Waiting for an available worker.':'Large datasets or complex models can take longer.';
 return <div className="analysis-progress" data-phase={restoring?'restoring':cancelling?'cancelling':status||'submitting'}>
  <div className="analysis-progress-heading" role="status" aria-live="polite"><LoaderCircle className="spin" size={22} aria-hidden="true"/><strong>{t(title)}</strong></div>
  {seconds>=3&&<><p className="small-note">{t(detail)}</p><span className="analysis-progress-elapsed">{tx('Elapsed {0}',[`${Math.floor(seconds/60)}:${String(seconds%60).padStart(2,'0')}`])}</span></>}
  {onCancel&&<button type="button" className="button" onClick={onCancel} disabled={cancelling}>{t(cancelling?'Cancelling analysis…':'작업 취소')}</button>}
  {error&&<p role="alert" className="error-banner">{error}</p>}
 </div>;
}
