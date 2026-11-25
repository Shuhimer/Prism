import {BookOpen,ChevronDown} from 'lucide-react';
import {t} from '../../i18n';
import type {AnalysisMethod} from '../../types';
import catalog from './analysisCatalog.generated.json';
import './resultReadingGuide.css';

type Reading={summary:string;checks:string[]};
const inference:Reading={
  summary:'Check what quantity the test compares, then read the estimates and p-value together.',
  checks:[
    'Check the groups, matched observations and rows actually used.',
    'Review effect estimates and confidence intervals where provided; a small p-value does not measure importance.',
    'A large p-value does not establish equality. Consider sample size, assumptions and multiple comparisons.',
  ],
};
const readings:Record<string,Reading>={
  binomial_test:{summary:'Read the success definition, estimated proportion and exact interval together.',checks:['Confirm the success category and null success probability were specified before testing.','The exact interval is pointwise and follows the selected alternative.','Independent binary observations are required. A p-value does not measure effect importance.']},
  sign_test:{summary:'Read the counts above and below the reference median, with ties and excluded observations.',checks:['Each selected column is a separate one-sample sign test; paired data require a prepared difference column.','Ties at the null median are excluded. The test concerns sign balance among non-ties.','The exact interval describes the positive-sign probability among non-ties, not a median interval. Review Holm-adjusted p-values for multiple columns.']},
  chi_square_gof:{summary:'Compare observed and expected counts against the complete null distribution you supplied.',checks:['Include null categories with zero observations; observed frequencies must not define the null probabilities.','Check the reported p-value calculation; automatic mode uses Monte Carlo when expected counts are too small for the chi-square approximation.','The degrees of freedom assume no null-distribution parameters were estimated from these data.']},
  poisson_regression:{summary:'Predictions are conditional mean counts; individual outcomes need not equal the predicted mean.',checks:['Confirm the target contains nonnegative integer counts and observations are independent.','Review held-out Poisson deviance and Pearson dispersion; overdispersion can invalidate model-based intervals.','Coefficient intervals are pointwise model-based Wald intervals. Exposure offsets and causal effects are not supported.']},
  mean_interval:{summary:'Read the mean estimate and its interval; this analysis does not provide a hypothesis-test p-value.',checks:[
    'Confirm independent, representative observations and the selected resampling settings.',
    'Intervals are pointwise and approximate; a constant sample does not establish zero population uncertainty.',
    'Interpret the interval with the units, sample size and missing observations.',
  ]},
  bayesian_mean:{summary:'Read the posterior estimate and credible interval together with the prior assumptions.',checks:[
    'Review the prior and the likelihood model used for the calculation.',
    'A credible interval has a Bayesian interpretation conditional on the model and prior.',
    'Check sensitivity to reasonable assumptions and the observations used.',
  ]},
  omnibus:{...inference,summary:'An overall group test does not identify which particular groups differ.'},
  descriptive:{summary:'Start with valid counts, typical values and the spread of the data.',checks:[
    'Review missing values and which rows or sample were included.',
    'Compare mean and median, spread and the distribution plot; one average can hide subgroups.',
    'Use summaries to refine your question before selecting a test or prediction target.',
  ]},
  normality:{summary:'A large normality p-value does not prove a normal distribution.',checks:[
    'Inspect the Q-Q plot, outliers and sample size alongside the test.',
    'Check the quantity relevant to your method, such as paired differences or regression residuals.',
    'Choose the next method using the study design and the quantity you want to estimate.',
  ]},
  vif:{summary:'A VIF near 1 indicates little linear overlap with the other selected predictors.',checks:[
    'Larger values indicate greater inflation of coefficient variance. Consider predictor roles and coefficient precision when interpreting them.',
    'An unbounded value indicates linear dependence in the selected cohort. Limited rows can force this. A constant predictor has no variation to explain.',
    'Check the complete observation count and the set of predictors used to compute each factor.',
  ]},
  relationships:{summary:'Read direction, strength and the shape of the relationship together.',checks:[
    'Inspect the scatter plot for outliers, subgroups and nonlinear patterns.',
    'Check the number of complete observations and the correlation definition.',
    'An association alone does not establish a causal effect.',
  ]},
  testing:inference,
  prediction:{summary:'Check prediction error on the recorded evaluation data before interpreting coefficients.',checks:[
    'Confirm whether the reported scores use held-out data or training data, and whether the split matches time or grouped observations.',
    'Use residual diagnostics to look for patterns and influential observations.',
    'Coefficients, feature importance and simulations describe the fitted model; they do not establish causal effects.',
  ]},
  classification:{summary:'Read class-specific errors and the evaluation design alongside overall accuracy.',checks:[
    'Check class balance, the positive class and the confusion matrix where available.',
    'Evaluate performance on observations not used for fitting or tuning.',
    'Confirm that the split respects repeated subjects, groups or time order.',
  ]},
  temporal:{summary:'Check time order, cadence and the evaluation horizon before using a forecast.',checks:[
    'Review missing periods, repeated timestamps and the selected time window.',
    'Separate a retrospective pattern description from a forecast of future observations.',
    'Review residual patterns and time-based validation where supported.',
  ]},
  clustering:{summary:'Treat clusters as patterns to investigate, not verified real-world classes.',checks:[
    'Review feature scaling, distance assumptions and excluded observations.',
    'Compare cluster sizes, profiles and stability across reasonable settings.',
    'Validate the patterns using domain knowledge before assigning business meaning.',
  ]},
  anomalies:{summary:'Investigate flagged observations or change points in their data context.',checks:[
    'Check the selected rows, time order and sensitivity settings.',
    'Separate data-quality problems from meaningful unusual observations.',
    'A retrospective change candidate is not proof of a cause or a calibrated live alarm.',
  ]},
  dimension_reduction:{summary:'Use the reduced representation to explore structure while checking what information is lost.',checks:[
    'Review scaling and the chosen number of components or embedding dimensions.',
    'Inspect reconstruction or explained-variation evidence where supported.',
    'Distances or groups in an embedding need validation in the original variables.',
  ]},
  patterns:{summary:'Read support, confidence and lift together before using an association rule.',checks:[
    'Check how transactions and item membership were defined.',
    'Look for rare patterns and the number of rules searched.',
    'Validate on other data; co-occurrence does not establish causation.',
  ]},
  survival:{summary:'Read event counts, censoring and time-related estimates together.',checks:[
    'Verify duration units, event coding and the meaning of censored observations.',
    'Review uncertainty where reported and the number still at risk.',
    'For proportional-hazards models, check the model assumptions before interpreting hazard ratios.',
  ]},
  optimization:{summary:'Check feasibility and constraint meanings before acting on an optimal solution.',checks:[
    'Review the objective, units, variable bounds and constraint directions.',
    'Read solver status and feasibility evidence, including tolerances.',
    'An optimum is conditional on the supplied model and assumptions.',
  ]},
};

/** Reading prompts, never conclusions inferred from a p-value or a score. */
export function ResultReadingGuide({method}:{method:AnalysisMethod}){
  const category=catalog.categories.find(group=>(group.methods as string[]).includes(method))?.id;
  const special=['binomial_test','sign_test','chi_square_gof','poisson_regression','vif'].includes(method)?method:method==='bootstrap_mean_ci'?'mean_interval':method==='bayesian_mean'?'bayesian_mean':['anova','welch_anova','kruskal','friedman'].includes(method)?'omnibus':['normality','dagostino_normality','anderson_normality'].includes(method)?'normality':undefined;
  const reading=readings[special||category||''];
  if(!reading)return null;
  return <details key={method} className="analysis-reading-guide">
    <summary><BookOpen size={17} aria-hidden="true"/><span>{t('Read this result')}</span><ChevronDown size={14} aria-hidden="true"/></summary>
    <div><p>{t(reading.summary)}</p><ol>{reading.checks.map(check=><li key={check}>{t(check)}</li>)}</ol></div>
  </details>;
}
