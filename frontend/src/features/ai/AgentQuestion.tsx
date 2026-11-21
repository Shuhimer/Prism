import {t} from '../../i18n';
import type {AgentReply} from './agentContext';
export function AgentQuestion({question,busy,onAnswer,onWrite,onDismiss}:{question:NonNullable<AgentReply['question']>;busy:boolean;onAnswer:(answer:string)=>void;onWrite:()=>void;onDismiss:()=>void}) {
 return <section data-question-id={question.id} className="agent-question" aria-label={t('Agent question')}>
  <strong id={`agent-question-${question.id}`}>{question.question}</strong>
  {question.reason&&<p className="small-note">{question.reason}</p>}
  {question.answered?<p>{t('Your answer')}: {question.answered}</p>:question.dismissed?<p className="small-note">{t('Question cancelled')}</p>:<>
   {question.options.length>0&&<div className="agent-question-options">{question.options.map((option,index)=><button type="button" className="button" disabled={busy} key={index} onClick={()=>onAnswer(option)}>{option}{index===0&&<small>{t('Recommended')}</small>}</button>)}</div>}
   <div className="agent-question-actions">
    <button type="button" className="button" aria-controls="agent-message" disabled={busy} onClick={onWrite}>{t('Write my own answer')}</button>
    <button type="button" className="text-button" disabled={busy} onClick={onDismiss}>{t('Cancel this question')}</button>
   </div>
  </>}
 </section>;
}
