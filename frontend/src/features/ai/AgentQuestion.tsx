import {t} from '../../i18n';
import type {AgentReply} from './agentContext';
export function AgentQuestion({question,busy,onAnswer,onDismiss}:{question:NonNullable<AgentReply['question']>;busy:boolean;onAnswer:(answer:string)=>void;onDismiss:()=>void}) {
 return <section data-question-id={question.id} className="agent-question" aria-label={t('Agent question')}>
  <strong>{question.question}</strong>
  {question.reason&&<p className="small-note">{question.reason}</p>}
  {question.answered?<p>{t('Your answer')}: {question.answered}</p>:question.dismissed?<p className="small-note">{t('Question cancelled')}</p>:<>
   <div className="agent-question-options">{question.options.map((option,index)=><button type="button" className="button" disabled={busy} key={index} onClick={()=>onAnswer(option)}>{option}{index===0&&<small>{t('Recommended')}</small>}</button>)}</div>
   <p className="small-note">{t('Choose an answer above or type your own in the chat input.')}</p>
   <button type="button" className="text-button" disabled={busy} onClick={onDismiss}>{t('Cancel this question')}</button>
  </>}
 </section>;
}
