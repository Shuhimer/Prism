import {Info} from 'lucide-react';
import {t,tx} from '../../i18n';
import {analysisGuide} from '../../analysisGuide';
import type {AnalysisMethod} from '../../types';
import catalog from './analysisCatalog.generated.json';

const designQuestions: Record<string,string> = {
  descriptive: "Which values represent missing data, and which units should be compared?",
  relationships: "Do the selected measurements come from the same observational unit? Inspect their scatter before interpreting a coefficient.",
  testing: "What difference or reference are you testing? Identify independent groups or matched observations before selecting columns.",
  prediction: "Which outcome are you explaining or predicting? Keep identifiers and information obtained after the outcome out of the predictors.",
  classification: "What does each class mean, and how many examples of each class will remain for evaluation?",
  clustering: "Which measurements define similarity for this question? Check their units and redundant measurements before grouping rows.",
  temporal: "What defines one time step? Check gaps, duplicate timestamps and whether several series were combined.",
  anomalies: "What is the expected baseline? Consider whether seasonality, a unit change or a different group explains unusual values.",
  patterns: "What does one transaction represent, and how is the presence or absence of each item recorded?",
  dimension_reduction: "Which variables describe comparable observations? Check units and remove identifiers before combining dimensions.",
  optimization: "Which columns represent decisions, and does each row encode a constraint in the same units as the objective?",
  survival: "When does follow-up begin, and which value records an event versus censoring?",
};
const questionByMethod = new Map(catalog.categories.flatMap(category =>
  category.methods.map(method => [method, designQuestions[category.id]] as const)
));

export type FeaturePolicy={mode:string;minimum:number;maximum:number|null;description:string};
export function featurePolicyLabel(policy:FeaturePolicy){
  switch(policy.mode){
    case 'descriptive':return t('Type-aware summaries · all columns allowed');
    case 'independent':return tx('Analyze each column separately · up to {0} columns',[policy.maximum]);
    case 'binary_paired':return t('Two matched binary columns · shared state coding');
    case 'categorical_single':return t('One categorical column · text, boolean or numeric codes');
    case 'categorical_pair':return t('Two categorical columns · text or numeric category codes');
    case 'paired':return t('Select exactly two matched columns');
    case 'ordered':return t('One measured column · order columns selected separately');
    case 'ordered_joint':return tx('Joint measured columns: {0}–{1} · order columns selected separately',[policy.minimum,policy.maximum]);
    case 'survival':return t('Duration and event columns · no predictors required');
    default:return tx('Joint analysis · select {0}–{1} columns',[policy.minimum,policy.maximum]);
  }
}
export function MethodGuidance({method,description,policy}:{method:AnalysisMethod;description:string;policy?:FeaturePolicy}){
  const guide=analysisGuide[method];
  let question=questionByMethod.get(method);
  if(['normality','anderson_normality','dagostino_normality','qq'].includes(method))
    question='What needs a normality check for your question: raw measurements, paired differences or fitted residuals?';
  if(method==='vif')
    question='Choose the predictors that will enter the model together. Keep the outcome out of this diagnostic.';
  if(method==='mutual_information')
    question='Which numeric target do you want to screen predictors against?';
  if(method==='mixed_effects')
    question='Which identifier links observations from the same subject or group? Check how many groups and observations per group are available.';
  return <div className="analysis-method-guidance">
    {method==='ks_2samp'&&<p className="small-note">{t('Compare independent groups, one measured column at a time. Ties or discrete values affect continuous-null p-value calibration; displayed ECDF steps do not determine the test.')}</p>}
    {method==='gaussian_mixture'&&<p className="small-note">{t('Responsibilities describe membership within the fitted model, not confidence in true classes. AIC/BIC compare models on the same standardized cohort.')}</p>}
    {method==='fisher_exact'&&<p className="small-note">{t('Independent observations · two categories per column. Fisher p and equal-tailed conditional intervals use different definitions; do not treat them as exact inverses.')}</p>}
    {method==='mcnemar'&&<p className="small-note">{t('Each row is the same subject before and after, using the same state coding. Select the positive state explicitly; either occasion may be constant.')}</p>}
    {method==='chi_square'&&<p className="small-note">{t('Pearson independence test · observed and expected counts; sparse expected cells can make the p-value unreliable.')}</p>}
    {policy&&<p className="analysis-input-rule"><Info size={14} aria-hidden="true"/>{method==='mutual_information'?t('Select predictors or assess all numeric predictors'):featurePolicyLabel(policy)}</p>}
    {(guide||policy)&&<details key={method} className="method-help"><summary>{t('Method background and references')}</summary>
      <p className="small-note">{description}</p>
      {question&&<p>{t(question)}</p>}
      {policy&&<p className="small-note">{t(policy.description)}</p>}
      {guide&&<div className="tip"><Info size={15}/><p>{guide.text} <a href={guide.url} target="_blank" rel="noopener noreferrer">{t('공식 이론·방법 문서')}</a></p></div>}
    </details>}
  </div>;
}
