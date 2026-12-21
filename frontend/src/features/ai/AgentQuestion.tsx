import {t} from '../../i18n';
import {AgentMarkdown} from './AgentMarkdown';
import type {AgentReply} from './agentContext';
export function AgentQuestion({question,busy,onAnswer,onWrite,onDismiss}:{question:NonNullable<AgentReply['question']>;busy:boolean;onAnswer:(answer:string)=>void;onWrite:()=>void;onDismiss:()=>void}) {
 if(question.id.startsWith('approval-')) {
 let details=question.reason;
 try { details=JSON.stringify(JSON.parse(details),null,2); } catch { /* Preserve the original text for older receipts. */ }
 return <section data-question-id={question.id} className="agent-question" aria-label={t('Approval required')}>
  <div className="agent-question-title" id={`agent-question-${question.id}`}>{t('Approval required')}</div>
  <strong>{t(question.question==='connections.test'?'Test connection':question.question)}</strong>
  {question.reason&&<pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',maxHeight:'35vh',overflow:'auto',unicodeBidi:'plaintext'}}>{details}</pre>}
  {question.answered?<p>{t('Your answer')}: {t(question.answered)}</p>:question.dismissed?<p className="small-note">{t('Question cancelled')}</p>:<div className="agent-question-options">
   <button type="button" className="button primary" disabled={busy} onClick={()=>onAnswer('Approve')}>{t('Approve')}</button>
   <button type="button" className="button" disabled={busy} onClick={()=>onAnswer('Reject')}>{t('Reject')}</button>
  </div>}
 </section>;
 }
 return <section data-question-id={question.id} className="agent-question" aria-label={t('Agent question')}>
  <div className="agent-question-title" id={`agent-question-${question.id}`}><AgentMarkdown>{question.question}</AgentMarkdown></div>
  {question.reason&&<div className="small-note"><AgentMarkdown>{question.reason}</AgentMarkdown></div>}
  {question.answered?<p>{t('Your answer')}: {question.answered}</p>:question.dismissed?<p className="small-note">{t('Question cancelled')}</p>:<>
   {question.options.length>0&&<div className="agent-question-options">{question.options.map((option,index)=><button type="button" className="button" disabled={busy} key={index} onClick={()=>onAnswer(option)}>{option}{index===0&&<small>{t('Recommended')}</small>}</button>)}</div>}
   <div className="agent-question-actions">
    <button type="button" className="button" aria-controls="agent-message" disabled={busy} onClick={onWrite}>{t('Write my own answer')}</button>
    <button type="button" className="text-button" disabled={busy} onClick={onDismiss}>{t('Cancel this question')}</button>
   </div>
  </>}
 </section>;
}
