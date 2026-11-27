import {useEffect,useMemo,useRef} from 'react';
import {ArrowLeft,ArrowRight,BarChart3,BookOpen,Check,ChevronRight,Clock3,Compass,Info,Network,RotateCcw,Scale,Shapes,TrendingUp} from 'lucide-react';
import {t,tx} from '../../../i18n';
import {methods} from '../../../catalog';
import type {AnalysisMethod,Dataset} from '../../../types';
import generated from '../analysisCatalog.generated.json';
import {answerGuide,rewindGuide,walkGuide,type GuideAnswers,type GuideContext,type GuideSpec} from './guideGraph';
import {ExplainedButton} from '../../inputs/ExplainedButton';
import {methodSampleReason} from './methodAvailability';
import {useAnalysisAvailability} from '../useAnalysisAvailability';
import {unavailableReason} from '../analysisAvailability';
import {AnalysisSequences} from './AnalysisSequences';
import type {AnalysisSequence} from './analysisSequencesState';
import type {RegressionSequenceInputs,RegressionSequenceMethod} from './regressionSequenceState';
import './analysisGuide.css';

const spec=(generated as unknown as {guidance:GuideSpec}).guidance;
const goalExamples:Record<string,string>={describe:'What are typical sales and how much data is missing?',compare:'Did the same people’s scores change before and after?',association:'Do temperature and usage move together?',modeling:'Can I predict a new customer’s purchase amount?',time:'How do weekly visits change over time?',structure:'Which customers behave similarly?',diagnostics:'How do observations differ from a chosen reference?'};
const goalIcons:Record<string,typeof Compass>={describe:BarChart3,compare:Scale,association:Network,modeling:TrendingUp,time:Clock3,structure:Shapes};
export function AnalysisGuide({dataset,answers,descriptiveColumn,onChange,onContext,onChoose,onExplore,onManage,onRegressionSequence,onAnalysisSequence,catalogReady,availableMethods}:{dataset:Dataset|null;answers:GuideAnswers;descriptiveColumn?:string;onChange:(answers:GuideAnswers)=>void;onContext:(context:GuideContext)=>void;onChoose:(method:AnalysisMethod)=>void;onExplore:()=>void;onManage:()=>void;onRegressionSequence:(method:RegressionSequenceMethod,inputs:RegressionSequenceInputs)=>void;onAnalysisSequence:(sequence:AnalysisSequence)=>void;catalogReady:boolean;availableMethods:readonly string[]}){
  const current=useMemo(()=>walkGuide(spec,answers),[answers]);
  const availability=useAnalysisAvailability(dataset,null);
  const heading=useRef<HTMLHeadingElement>(null),previousNode=useRef<string|undefined>(undefined);
  useEffect(()=>{onContext({node_id:current.node_id,answers:current.answers});},[current,onContext]);
  useEffect(()=>{if(previousNode.current!==current.node_id){heading.current?.focus({preventScroll:true});if(previousNode.current)heading.current?.scrollIntoView({block:'nearest'});previousNode.current=current.node_id;}},[current.node_id]);
  const root=current.node_id===spec.start,result=current.node.kind==='result'?current.node:null;
  const recommendations=result?.recommendations.map(candidate=>candidate.method)||[];
  const allRecommendationsUnavailable=!!result?.recommendations.length&&result.recommendations.every(candidate=>{const method=methods.find(item=>item.method===candidate.method);return !method||!!methodReason(method.method);});
  const comparisonDesign=recommendations.includes('paired_t')?'paired':recommendations.includes('anova')?'many_groups':recommendations.includes('ttest')?'two_groups':undefined;
  const sequenceKind=comparisonDesign?'comparison':recommendations.some(method=>['autoregression','seasonal_decompose'].includes(method))?'time':recommendations.some(method=>['regression','correlation'].includes(method))?'regression':'descriptive';
  function methodReason(method:AnalysisMethod){
    return !dataset?t('Select a dataset to configure a method.'):!catalogReady?t('Loading analysis menu…'):!availableMethods.includes(method)?t('Not available on this server'):methodSampleReason(method,dataset.rows)||unavailableReason(availability?.methods[method],t);
  }
  return <section className="analysis-guide" aria-label={t('Analysis guide')}>
    <div className="guide-toolbar">
      <div className="guide-stages" aria-label={t('Analysis workflow')}><span className={!current.path.length?'active':''} aria-current={!current.path.length?'step':undefined}><Compass size={15} aria-hidden="true"/>{t('Question')}</span><ChevronRight size={13} aria-hidden="true"/><span className={current.path.length&&!result?'active':''} aria-current={current.path.length&&!result?'step':undefined}>{t('Study design')}</span><ChevronRight size={13} aria-hidden="true"/><span className={result?'active':''} aria-current={result?'step':undefined}>{t('Method and checks')}</span></div>
      {!!current.path.length&&<button type="button" className="text-button" onClick={()=>onChange({})}><RotateCcw size={14}/>{t('Start over')}</button>}
    </div>
    <div className="guide-workspace">
    <aside className="guide-context" data-empty={!current.path.length} aria-label={t('Your decision path')}>
      <h2>{t('Question and design')}</h2>
      <p className="guide-context-intro">{t(current.path.length?'Review or change any answer. Later questions update to match.':'Choose a question, refine the study design, then compare methods.')}</p>
      {!!current.path.length&&<nav className="guide-answer-trail" aria-label={t('Your answers')}>{current.path.map((step,i)=><button type="button" key={step.node_id} onClick={()=>onChange(rewindGuide(spec,answers,step.node_id))} aria-label={tx('Change answer: {0}',[`${t(step.title)} · ${t(step.label)}`]).join('')}>
        <span className="guide-answer-number" aria-hidden="true">{i+1}</span>
        <span className="guide-answer-content"><small>{t(step.title)}</small><strong>{t(step.label)}</strong></span>
        <ArrowLeft size={14} aria-hidden="true"/>
      </button>)}</nav>}
      <div className="guide-current-step" aria-current="step"><span>{result?t('Method and checks'):tx('Question {0}',[current.path.length+1])}</span><strong>{t(current.node.title)}</strong></div>
    </aside>
    <div className="panel guide-question-panel">
      <div className="guide-question-heading"><div><span className="guide-question-position">{result?t('Method and checks'):tx('Question {0}',[current.path.length+1])}</span><h2 ref={heading} tabIndex={-1}>{t(current.node.title)}</h2>{current.node.kind==='question'&&current.node.help&&<p>{t(current.node.help)}</p>}</div>{!root&&<button type="button" className="icon-button" aria-label={t('Previous question')} title={t('Previous question')} onClick={()=>onChange(rewindGuide(spec,answers,current.path[current.path.length-1].node_id))}><ArrowLeft size={18}/></button>}</div>
      {current.node.kind==='question'?<div className={`guide-options ${root?'guide-goals':''}`}>{current.node.options.map(option=>{const Icon=root?(goalIcons[option.value]||Compass):null;return <button type="button" className="guide-option" key={option.value} data-guide-option={option.value} onClick={()=>onChange(answerGuide(spec,answers,current.node_id,option.value))}>{Icon&&<span className="guide-goal-icon"><Icon size={23} aria-hidden="true"/></span>}<span className={root?'guide-option-copy':undefined}>{root?<><strong>{t(option.label)}</strong>{goalExamples[option.value]&&<small>{t(goalExamples[option.value])}</small>}</>:t(option.label)}</span><ArrowRight size={16} aria-hidden="true"/></button>;})}</div>:<>
        {result?.status==='clarify'&&<p className="guide-clarification" role="status"><Info size={16} aria-hidden="true"/>{t('Check the study design before choosing an inferential test. You can still explore the data.')}</p>}
        <p className="guide-launch-note">{t('Setup opens the analysis settings; it does not run the analysis.')}</p>
        <div className="guide-candidates" aria-label={t('Methods suggested from your answers')}>{result?.recommendations.map(candidate=>{const method=methods.find(item=>item.method===candidate.method);if(!method)return null;const reason=methodReason(method.method);return <article className="guide-candidate" key={candidate.method}><div className="guide-method-title"><method.icon size={20} aria-hidden="true"/><h3>{method.label}</h3></div><div className="guide-candidate-rationale"><h4>{t('Why this method fits')}</h4><p>{t(candidate.reason)}</p></div>{candidate.method==='descriptive'&&descriptiveColumn&&<p className="guide-explored-column">{tx('Selected in Data explorer: {0}',[<bdi key="column">{descriptiveColumn}</bdi>])}</p>}{reason&&dataset&&catalogReady&&<p className="guide-candidate-unavailable">{reason}</p>}{reason?<button type="button" className="button" data-guide-method={candidate.method} disabled title={reason}>{t('Unavailable')}</button>:<ExplainedButton type="button" className="button" data-guide-method={candidate.method} aria-label={tx('Set up {0}',[method.label]).join('')} onClick={()=>onChoose(method.method)}>{t('Set up this method')}<ArrowRight size={15} aria-hidden="true"/></ExplainedButton>}</article>;})}</div>
        {allRecommendationsUnavailable&&dataset&&catalogReady&&availableMethods.includes('descriptive')&&!methodReason('descriptive')&&<button type="button" className="button primary" data-guide-recovery="descriptive" onClick={()=>onChoose('descriptive')}>{t('Describe the data')}<ArrowRight size={15} aria-hidden="true"/></button>}
        {!dataset?<div className="guide-dataset-needed"><p>{t('Select a dataset to configure a method.')}</p><button type="button" className="button primary" onClick={onManage}>{t('Open data management')}</button></div>:!catalogReady&&<p role="status" className="small-note">{t('Loading analysis menu…')}</p>}
        <div className="guide-result-notes">{!!result?.checks.length&&<section><h3><Check size={15} aria-hidden="true"/>{t('Before you run')}</h3><ul>{result.checks.map(note=><li key={note}>{t(note)}</li>)}</ul></section>}{!!result?.next_steps.length&&<section><h3><BookOpen size={15} aria-hidden="true"/>{t('After the result')}</h3><ul>{result.next_steps.map(note=><li key={note}>{t(note)}</li>)}</ul></section>}</div>
      </>}
    </div>
    </div>
    <AnalysisSequences key={`${dataset?.id}:${current.node_id}`} initialKind={sequenceKind} initialDesign={comparisonDesign} dataset={dataset} reason={methodReason} onLaunch={onAnalysisSequence} onRegressionSequence={onRegressionSequence}/>
    <div className="guide-bottom"><button type="button" className="text-button" onClick={dataset?onExplore:onManage}><BarChart3 size={15}/>{t(dataset?'Inspect data and distributions':'Add or select data')}</button><details className="guide-sources"><summary>{t('How methods are suggested')}</summary><p>{t('Suggestions follow your question and study design. Column types and a normality test cannot determine the right method on their own.')}</p><ul>{spec.sources.map(source=><li key={source.url}><a href={source.url} target="_blank" rel="noopener noreferrer">{t(source.title)}</a></li>)}</ul></details></div>
  </section>;
}
