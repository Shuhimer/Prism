import {t} from '../../../i18n';
import type {GuidePosition} from './guideGraph';
import {workflowStage} from './workflowState';
import './analysisWorkflow.css';

export function AnalysisWorkflow({guide,method,busy,hasResult,checking,valid,onGuide,onExplore,onChart,onConfigure,onRead}:{guide?:GuidePosition;method:string;busy:boolean;hasResult:boolean;checking:boolean;valid:boolean;onGuide?:()=>void;onExplore?:()=>void;onChart?:()=>void;onConfigure:()=>void;onRead:()=>void}){
  const stage=workflowStage({busy,hasResult,checking,valid});
  const matched=guide?.node.kind==='result'&&guide.node.recommendations.some(candidate=>candidate.method===method)?guide.node:undefined;
  return <section className="analysis-workflow" aria-label={t('Analysis workflow')}>
    <nav aria-label={t('Analysis steps')}>
      <button type="button" disabled={!onExplore} onClick={onExplore}>{t('Inspect data')}</button><span aria-hidden="true">›</span>
      <button type="button" disabled={!onGuide} onClick={onGuide}>{t('Question and design')}</button><span aria-hidden="true">›</span>
      <button type="button" aria-current={stage==='configure'?'step':undefined} onClick={onConfigure}>{t('Columns and checks')}</button><span aria-hidden="true">›</span>
      <button type="button" aria-current={stage==='run'?'step':undefined} onClick={onConfigure}>{t('Review and run')}</button><span aria-hidden="true">›</span>
      <button type="button" disabled={!hasResult} aria-current={stage==='read'?'step':undefined} onClick={onRead}>{t('Read and share')}</button>
    </nav>
    <details className="workflow-guidance"><summary>{t('Workflow guidance')}</summary>
      <p>{t('Input checks confirm usable columns and parameters. Review study assumptions yourself, then click Run analysis.')}</p>
      {matched&&<><strong>{t('Before you run')}</strong><ul>{matched.checks.map(note=><li key={note}>{t(note)}</li>)}</ul><strong>{t('After the result')}</strong><ul>{matched.next_steps.map(note=><li key={note}>{t(note)}</li>)}</ul></>}
      <div className="button-row"><button type="button" className="text-button" disabled={!onGuide} onClick={onGuide}>{t('Choose by purpose')}</button><button type="button" className="text-button" disabled={!onChart} onClick={onChart}>{t('Open chart builder')}</button></div>
    </details>
  </section>;
}
