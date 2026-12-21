import type {AnalysisResult} from '../../../types';
import {pValueText} from '../analysisPresentation';

/** Locale templates used by evidence-derived statistical explanations. */
export const statisticsInterpretationMessages: Record<string,string> = {
  interpretationStatHolmUnknownFound: 'The data support {0} (Holm-adjusted {1}; conventional threshold 0.05). The adjustment family size is not recorded.',
  interpretationStatHolmUnknownNotFound: 'The data do not clearly establish {0} (Holm-adjusted {1}; conventional threshold 0.05). The adjustment family size is not recorded.',
  interpretationMeanPairNamed: '{0} minus {1} mean difference',
  interpretationMeanDifference: 'mean difference',
  interpretationMeanReferenceNamed: 'a difference between the mean and reference mean {0}',
  interpretationApproximateQuantiles: 'Reported medians are approximate in this result.',
  interpretationCorrelationUnknown: '{0} and {1}: reported correlation {2}, based on {3} valid pairs. The correlation method is not recorded.',
  interpretationCoverage: 'Showing {0} of {1} recorded columns; see the full table for all results.',
  interpretationCoxCoverage: 'Showing {0} of {1} recorded predictors; see the full coefficient table.',
  interpretationStatFound: 'The data support {0} ({1}, conventional threshold 0.05).',
  interpretationStatNotFound: 'The data do not clearly establish {0} ({1}, conventional threshold 0.05); this does not prove no difference.',
  interpretationStatHolmFound: 'The data support {0} (Holm-adjusted {1} across {2} requested tests; conventional threshold 0.05).',
  interpretationStatHolmNotFound: 'The data do not clearly establish {0} (Holm-adjusted {1} across {2} requested tests; conventional threshold 0.05); this does not prove no difference.',
  interpretationFindingNonNormalDistribution: 'a departure from a normal distribution',
  interpretationFinding_onesample_t: 'a difference between the mean and reference mean',
  interpretationGroupMeanDifference: "There is evidence that the mean of {0} differs across groups of {1} ({2}).",
  interpretationGroupMeanInconclusive: "There is insufficient evidence that the mean of {0} differs across groups of {1} ({2}). This does not establish that the means are equal.",
  interpretationGroupP: "{0}, threshold 0.05",
  interpretationGroupHolmP: "Holm-adjusted {0} across {1} requested tests, threshold 0.05",
  interpretationGroupHolmPUnknown: "Holm-adjusted {0}, threshold 0.05, family size unrecorded",
  interpretationTwoGroup_anova: "This test directly compares the means of the two groups. It assumes independent observations, normal group errors and equal population variances.",
  interpretationTwoGroup_welch_anova: "This Welch test directly compares the means of the two groups. The observations must be independent; the group variances may differ.",
  interpretationFindingGroupMeanDifference: 'a difference between group means',
  interpretationFinding_paired_t: 'a nonzero average paired difference',
  interpretationFinding_binomial_test: 'a departure from the specified success probability',
  interpretationFindingCategoricalAssociation: 'an association between the categorical variables',
  interpretationFinding_chi_square_gof: 'a departure from the specified category probabilities',
  interpretationFindingGroupVarianceDifference: 'a difference between group variances',
  interpretationFinding_sign_test: 'an imbalance above versus below the reference median',
  interpretationFindingGroupRankOrDistributionDifference: 'a difference in the groups’ distributions or ranks',
  interpretationFinding_wilcoxon: 'a shift in the paired differences from zero',
  interpretationFinding_mcnemar: 'a change in the positive-state proportion between matched observations',
  interpretationFinding_friedman: 'a difference in ranks across repeated conditions',
  interpretationFinding_ks_2samp: 'a difference between the distributions',
  interpretationFinding_hotelling: 'a difference between the mean vector and reference vector',
  interpretationFinding_kendall: 'a rank association between the two columns',
  interpretationColumn: '{0}: {1}',
  interpretationColumnFailed: '{0}: analysis was unavailable; no conclusion is drawn for this column.',
  interpretationTestEvidence: 'The reported p-value is {0}. At the conventional 0.05 threshold, this provides evidence against the test’s null hypothesis, subject to its assumptions.',
  interpretationTestNoEvidence: 'The reported p-value is {0}. At the conventional 0.05 threshold, this does not provide clear evidence against the null hypothesis; it does not establish equality or prove the null.',
  interpretationTestUnavailable: 'The test probability is unavailable ({0}); the descriptive results do not establish a statistically supported difference.',
  interpretationHolm: 'This conclusion uses the Holm-adjusted p-value across {0} requested column tests.',
  interpretationPZero: 'The reported probability rounded or underflowed to zero; this does not mean the null hypothesis has zero probability.',
  interpretationPMeaning: 'A p-value describes compatibility with a null model, not the probability that a hypothesis is true or the size or practical importance of an effect. Sampling and test assumptions still need review.',
  interpretationDescriptiveNumeric: '{0}: {1} valid values; mean {2}, reported median {3}, and observed range {4} to {5}.',
  interpretationDescriptiveCount: '{0}: {1} valid values; reported distinct count {2}. Check the table for approximation flags.',
  interpretationApproximateUnique: 'Distinct-value counts are approximate in this result.',
  interpretationShapiroLarge: 'More than 5,000 observations were used; the Shapiro–Wilk p-value calibration needs extra caution at this size.',
  interpretationECDF: 'The empirical distribution describes {0} valid observations of {1}; its height is the fraction at or below a measurement. It does not establish a population distribution.',
  interpretationQQ: "The plot compares {0} valid observations of {1} with the quantiles of a normal distribution.",
  interpretationQQReading: "Look for systematic curvature or departures at either tail. Points close to the reference line are consistent with normality but do not prove it.",
  interpretationDistributionConstant: 'The observed values are constant or contain only one observation, so this plot cannot establish a distributional shape.',
  interpretationDistributionDisplay: 'The display contains {0} points for {1} analyzed observations. Binning or thinning the display does not change the underlying analyzed counts or ranks.',
  interpretationDistributionFit: 'The fitted distribution has a descriptive KS distance of {0} from the selected observations; smaller distances mean closer fitted CDFs on these data. Parameters were fitted to these same data, so this is not a calibrated goodness-of-fit p-value or proof of the distribution.',
  interpretationCorrelation: '{0} and {1}: {2} correlation {3}, based on {4} valid pairs. Positive values indicate increasing together; negative values indicate opposite ordering or direction. Values near zero can still hide other relationships.',
  interpretationCorrelationScope: 'The largest absolute available pairwise correlations are shown. Different pairs may use different rows; correlation does not establish causation and no significance test is reported here.',
  interpretationKendall: 'Kendall tau-b is {0}, describing the direction and agreement of the two columns’ rankings with ties accounted for. This association does not establish causation.',
  interpretationNull_normality: 'A large p-value does not prove normality; check the Q–Q plot.',
  interpretationNull_dagostino_normality: 'A large p-value does not prove normality. Small samples limit this test’s calibration.',
  interpretationNull_onesample_t: 'Observations should be independent and representative, with an appropriate mean approximation.',
  interpretationNull_ttest: 'Groups must be independent and representative; equal variances are not required.',
  interpretationNull_paired_t: 'Rows must represent matched observations; this concerns their within-row differences.',
  interpretationNull_anova: "This overall test asks whether at least one group mean differs. Use pairwise comparisons to identify which groups differ. It assumes independent observations, normal group errors and equal population variances.",
  interpretationNull_welch_anova: "Welch ANOVA tests whether at least one group mean differs. Use pairwise comparisons to identify which groups differ. Observations must be independent; the group variances may differ.",
  interpretationNull_binomial_test: 'This concerns the selected success category and requested alternative.',
  interpretationNull_chi_square: 'Check expected cell counts. Association does not establish causation.',
  interpretationNull_chi_square_gof: 'Check expected counts and the reported calibration method.',
  interpretationNull_fisher_exact: 'This concerns the selected 2×2 table; association does not establish causation.',
  interpretationNull_levene: 'This median-centered variance test cannot prove equal variances.',
  interpretationNull_bartlett: 'This test is sensitive to nonnormal data; a large p-value does not prove equal variances.',
  interpretationNull_sign_test: 'Ties are excluded from the effective sample.',
  interpretationNull_mannwhitney: 'Without similar distribution shapes, this is not simply a difference in medians.',
  interpretationNull_wilcoxon: 'A location-shift interpretation requires symmetric differences; zero differences are omitted.',
  interpretationNull_kruskal: 'This covers included groups only, does not identify differing pairs, and is not simply a median comparison.',
  interpretationNull_mcnemar: 'This compares discordant transitions within matched observations, not independent groups.',
  interpretationNull_friedman: 'Rows must be matched subjects; this does not identify differing condition pairs.',
  interpretationNull_ks_2samp: 'Ties can affect probability calibration; check the reported method and tie status.',
  interpretationNull_hotelling: 'Independent rows and multivariate normality are assumed; this does not identify individual differing variables.',
  interpretationNull_kendall: 'Rank association does not establish causation.',
  interpretationMeanEffect: 'The estimated {0} is {1}; its reported {2}% pointwise confidence interval is {3} to {4}. This interval describes uncertainty in the mean effect, not the range of individual observations.',
  interpretationMeanFirstSecond: 'mean difference (first minus second)',
  interpretationMeanSingle: 'mean',
  interpretationBootstrap: 'The estimated mean is {0}; the {1}% bootstrap confidence interval is {2} to {3}. It is an approximate pointwise interval under the resampling assumptions, not an interval containing that percentage of observations or simultaneous coverage across columns.',
  interpretationBootstrapConstant: 'All selected measurements are identical. A collapsed bootstrap interval reflects this resampled cohort and does not prove zero population uncertainty.',
  interpretationBootstrapTail: 'The bootstrap receipt flags limited tail resolution, so the interval endpoints need caution.',
  interpretationBayesian: 'The posterior mean is {0}, with a {1}% credible interval from {2} to {3}, conditional on the normal–inverse-gamma model and specified prior. Review sensitivity to the prior; this is a pointwise Bayesian interval.',
  interpretationAnderson: 'At the tabulated {0}% significance level, the Anderson–Darling statistic {1} {2} the normal-reference critical value {3}. This approximate per-column comparison supplies no p-value or cross-column adjustment.',
  interpretationAndersonFound: 'The data show evidence of departure from normality at the tabulated 5% level (Anderson–Darling statistic {0}, critical value {1}). This approximate per-column comparison supplies no p-value or cross-column adjustment.',
  interpretationAndersonNotFound: 'The data do not clearly establish departure from normality at the tabulated 5% level (Anderson–Darling statistic {0}, critical value {1}). This does not prove normality; no cross-column adjustment is available.',
  interpretationExceeds: 'exceeds',
  interpretationDoesNotExceed: 'does not exceed',
  interpretationKM: 'The Kaplan–Meier estimate uses {0} complete observations: {1} events and {2} right-censored observations. Censoring means the event time was not observed during follow-up; it is not an event or proof the event never happens.',
  interpretationKMAssumptions: 'The curve estimates remaining event-free under independent censoring. No confidence band or extrapolation beyond observed follow-up is supplied; thinned displays can omit intermediate jumps.',
  interpretationCox: '{0}: fitted hazard ratio {1} per standardized unit, holding other predictors fixed. Above 1 means a higher fitted event rate; below 1 means lower. This is not a probability ratio or causal effect.',
  interpretationCoxLimits: 'Cox assumes proportional hazards and non-informative censoring. No coefficient confidence intervals, assumption tests, or out-of-sample survival check are computed.',
};

const sharedFindingMessages: Partial<Record<AnalysisResult['method'],string>> = {
  normality: 'interpretationFindingNonNormalDistribution',
  dagostino_normality: 'interpretationFindingNonNormalDistribution',
  ttest: 'interpretationFindingGroupMeanDifference',
  anova: 'interpretationFindingGroupMeanDifference',
  welch_anova: 'interpretationFindingGroupMeanDifference',
  chi_square: 'interpretationFindingCategoricalAssociation',
  fisher_exact: 'interpretationFindingCategoricalAssociation',
  levene: 'interpretationFindingGroupVarianceDifference',
  bartlett: 'interpretationFindingGroupVarianceDifference',
  mannwhitney: 'interpretationFindingGroupRankOrDistributionDifference',
  kruskal: 'interpretationFindingGroupRankOrDistributionDifference',
};

type RecordValue = Record<string,unknown>;
const object = (v:unknown):RecordValue => v && typeof v==='object' && !Array.isArray(v) ? v as RecordValue : {};
const finite = (v:unknown):v is number => typeof v==='number' && Number.isFinite(v);
const fmt = (v:number) => v===0 ? '0' : Math.abs(v)<0.0001 || Math.abs(v)>=1e7 ? v.toExponential(3) : String(Number(v.toPrecision(5)));
const usable = (status:unknown) => typeof status!=='string' || !/unavailable|overflow|invalid|failed|error/i.test(status);

function validInterval(receipt:RecordValue,estimate:string,lower:string,upper:string,level:string):boolean {
  return [estimate,lower,upper,level].every(k=>finite(receipt[k])&&usable(receipt[k+'_status']))
    && (receipt[lower] as number)<=(receipt[upper] as number)
    && (receipt[level] as number)>0 && (receipt[level] as number)<1;
}

function describeColumns(result:AnalysisResult,t:(key:string)=>string,tx:(key:string,values:(string|number)[])=>string):string[] {
  const recorded=result.tables?.[0]?.rows ?? [];
  const metadata=object(result);
  const features = result.parameters?.features;
  const requestedOrder = new Map(Array.isArray(features) ? features.map((column, i) => [column, i] as const) : []);
  type Reading = {row: RecordValue; column: string; count: number; numeric: boolean; rank: number; order: number};
  const readings: Reading[] = [];

  for (const [i, candidate] of recorded.entries()) {
    const row = object(candidate);
    if (typeof row.column !== 'string' || !finite(row.count) || !Number.isInteger(row.count) || row.count < 1 ||
        !usable(row.status) || !usable(row.count_status)) continue;
    const numeric = ['mean', '50%', 'min', 'max'].every(key => finite(row[key]) && usable(row[key + '_status'])) &&
      (row.min as number) <= (row['50%'] as number) && (row['50%'] as number) <= (row.max as number);
    if (!numeric && !(finite(row.unique) && Number.isInteger(row.unique) && row.unique >= 0 && row.unique <= row.count && usable(row.unique_status))) continue;

    // Keep the result table in schema order. Only this short reading prioritizes
    // varying measurements, then constant measurements, then distinct counts.
    const requestIndex = requestedOrder.get(row.column);
    const rank = (requestedOrder.size && requestIndex === undefined ? 3 : 0) +
      (numeric ? (row.min === row.max ? 1 : 0) : 2);
    const reading = {row, column: row.column, count: row.count, numeric, rank, order: requestIndex ?? i};
    const before = readings.findIndex(item => rank < item.rank || (rank === item.rank && reading.order < item.order));
    if (before >= 0) readings.splice(before, 0, reading);
    else if (readings.length < 2) readings.push(reading);
    if (readings.length > 2) readings.pop();
    if (readings.length === 2 && readings[1].rank === 0 && (!requestedOrder.size || readings[1].order === 1)) break;
  }

  if (!readings.length) return [];
  let coverage = tx('interpretationCoverage', [readings.length, recorded.length]);
  if (readings.some(item => !item.numeric) && metadata.approximate_unique === true) coverage += ' ' + t('interpretationApproximateUnique');
  if (readings.some(item => item.numeric) && metadata.approximate_quantiles === true) coverage += ' ' + t('interpretationApproximateQuantiles');
  const findings = readings.map(({row,column,count,numeric}) => numeric
    ? tx('interpretationDescriptiveNumeric', [column,count,...['mean','50%','min','max'].map(key => fmt(row[key] as number))])
    : tx('interpretationDescriptiveCount', [column,count,row.unique as number]));
  return [...findings, coverage];
}

export function interpretStatistics(result:AnalysisResult,t:(key:string)=>string,tx:(key:string,values:(string|number)[])=>string):string[] {
  const method=String(result.method), rows=(title:string)=>result.tables?.find(table=>table.title===title)?.rows ?? [];
  if(!['descriptive','ecdf','qq','distribution_fit','correlation','bootstrap_mean_ci','bayesian_mean','anderson_normality','kaplan_meier','cox_ph'].includes(method) && !('interpretationNull_'+method in statisticsInterpretationMessages)) return [];
  const metric=(label:string)=>result.metrics?.find(item=>item.label===label);
  const value=(label:string)=>metric(label)?.value;
  const record=object(result), params=object(result.parameters);
  if(result.column_results?.length) return []; // Family summary and selected child are presented by the caller.
  if(method==='descriptive') return describeColumns(result,t,tx);
  if(method==='ecdf' || method==='qq') {
    const d=object(result.distribution_diagnostic);
    if(!finite(d.selected_rows) || d.selected_rows<1 || typeof d.feature!=='string') return [];
    const lines=[tx(method==='ecdf'?'interpretationECDF':'interpretationQQ',[d.selected_rows,d.feature])];
    if(method==='qq' && d.constant_or_singleton!==true) lines.push(t('interpretationQQReading'));
    if(d.constant_or_singleton===true) lines.push(t('interpretationDistributionConstant'));
    if(finite(d.displayed_points) && d.displayed_points!==d.selected_rows) lines.push(tx('interpretationDistributionDisplay',[d.displayed_points,d.selected_rows]));
    return lines;
  }
  if(method==='distribution_fit') {const d=value('Fitted CDF KS distance (no p-value)'); return finite(d) && d>=0 && d<=1 ? [tx('interpretationDistributionFit',[fmt(d)])] : [];}
  if(method==='correlation') {
    const matrix=result.tables?.[0]?.rows ?? [], counts=rows('Pairwise observation counts');
    const pairs:{a:string;b:string;r:number;n:number}[]=[];
    matrix.forEach((row,i)=>{if(typeof row.column!=='string')return; matrix.slice(i+1).forEach(other=>{
      const b=other.column;if(typeof b!=='string')return;const r=row[b],n=counts.find(c=>c.column===row.column)?.[b];
      if(finite(r)&&Math.abs(r)<=1&&finite(n)&&n>=3)pairs.push({a:row.column as string,b,r,n});
    });});
    return pairs.length ? [...pairs.sort((a,b)=>Math.abs(b.r)-Math.abs(a.r)).slice(0,2).map(pair=>params.correlation==='spearman'||params.correlation==='pearson'
      ? tx('interpretationCorrelation',[pair.a,pair.b,params.correlation==='spearman'?'Spearman':'Pearson',fmt(pair.r),pair.n])
      : tx('interpretationCorrelationUnknown',[pair.a,pair.b,fmt(pair.r),pair.n])),t('interpretationCorrelationScope')] : [];
  }
  if(method==='bootstrap_mean_ci') {
    const b=object(result.bootstrap_interval);
    if(!validInterval(b,'estimate','lower','upper','confidence_level'))return [];
    return [tx('interpretationBootstrap',[fmt(b.estimate as number),fmt((b.confidence_level as number)*100),fmt(b.lower as number),fmt(b.upper as number)]),...(b.constant===true?[t('interpretationBootstrapConstant')]:[]),...(b.low_tail_resolution===true?[t('interpretationBootstrapTail')]:[])];
  }
  if(method==='bayesian_mean') {
    const b=object(rows('Normal–inverse-gamma posterior')[0]);
    if(!validInterval(b,'posterior_mean','credible_lower','credible_upper','credible_level') || !usable(b.numeric_status)) return [];
    return [tx('interpretationBayesian',[fmt(b.posterior_mean as number),fmt((b.credible_level as number)*100),fmt(b.credible_lower as number),fmt(b.credible_upper as number)])];
  }
  if(method==='anderson_normality') {
    const a=value('Anderson–Darling A²'), levels=rows('Normal-reference critical levels');
    const level=levels.find(row=>row.significance_percent===5);
    if(!finite(a)||a<0||!level||!finite(level.critical_value)||level.critical_value<0)return [];
    return [tx(a>level.critical_value?'interpretationAndersonFound':'interpretationAndersonNotFound',[fmt(a),fmt(level.critical_value)])];
  }
  if(method==='kaplan_meier') {
    const s=object(result.survival);
    return [s.used_rows,s.events,s.censored].every(v=>finite(v)&&Number.isInteger(v)&&v>=0) && (s.used_rows as number)>0 && (s.events as number)+(s.censored as number)===s.used_rows ? [tx('interpretationKM',[s.used_rows as number,s.events as number,s.censored as number]),t('interpretationKMAssumptions')] : [];
  }
  if(method==='cox_ph') {
    const coefficients=rows('Cox PH coefficients (standardized predictors)').filter(row=>typeof row.feature==='string'&&finite(row.hazard_ratio)&&row.hazard_ratio>0);
    return coefficients.length ? [...coefficients.slice(0,1).map(row=>tx('interpretationCox',[row.feature as string,fmt(row.hazard_ratio as number)])),tx('interpretationCoxCoverage',[1,coefficients.length]),t('interpretationCoxLimits')] : [];
  }
  const nullKey='interpretationNull_'+method;
  if(!(nullKey in statisticsInterpretationMessages)) return [];
  const receipt=object(result.mean_inference ?? result.welch_test ?? result.ks_test ?? result.hotelling ?? result.inference ?? record.anova_test);
  const metricsRow=object(rows('Metrics')[0]);
  const adjusted=metric('p-value (Holm)'), raw=metric('p-value') ?? metric('p-value (asymptotic)') ?? metric('p-value (exact two-sided)');
  const adjustedFamily=!!adjusted || result.multiple_testing?.method==='Holm';
  const p=adjustedFamily ? adjusted?.value : raw?.value ?? receipt.p_value ?? metricsRow.p_value;
  const chosenMetric=adjustedFamily?adjusted:raw;
  const statuses=[receipt.p_status,receipt.p_value_status,raw?.status,raw?.value_status,chosenMetric?.status,chosenMetric?.value_status,metricsRow.p_status];
  const status=statuses.find(item=>!usable(item));
  const unavailable=!usable(receipt.test_status)||status!==undefined||!finite(p)||p<0||p>1;
  const hasEvidence=raw || adjusted || Object.keys(receipt).length || finite(metricsRow.p_value);
  if(!hasEvidence)return [];
  if(unavailable) {
    const reason=String(!usable(receipt.test_status)?receipt.test_status:status ?? 'unavailable');
    const groupReasons: Record<string,string> = {
      unavailable_group_size: 'Insufficient group observations',
      unavailable_zero_variance: 'Zero within-group variance',
      unavailable_zero_within_variance: 'Zero within-group variance',
      unavailable_numerical: 'Numerical test unavailable',
      unavailable: 'Unavailable',
    };
    return [tx('interpretationTestUnavailable',[t(groupReasons[reason] || reason)])];
  }
  const reference=finite(receipt.null_mean)?receipt.null_mean:params.null_mean;
  const omnibus = method==='welch_anova' || method==='anova';
  const measure = receipt.feature ?? (Array.isArray(params.features) ? params.features[0] : null);
  const group = receipt.group_column ?? params.group;
  const finding=method==='onesample_t'&&finite(reference)?tx('interpretationMeanReferenceNamed',[fmt(reference)]):t(sharedFindingMessages[result.method] ?? 'interpretationFinding_'+method);
  const familySize=result.multiple_testing?.family_size;
  const knownFamily=finite(familySize)&&Number.isInteger(familySize)&&familySize>=1;
  const conclusion=adjustedFamily ? (knownFamily?(p<0.05?'interpretationStatHolmFound':'interpretationStatHolmNotFound'):(p<0.05?'interpretationStatHolmUnknownFound':'interpretationStatHolmUnknownNotFound')) : (p<0.05?'interpretationStatFound':'interpretationStatNotFound');
  const namedGroups=(omnibus||method==='ttest')&&typeof measure==='string'&&!!measure&&typeof group==='string'&&!!group;
  const pText=pValueText(p)??String(p);
  const evidence=adjustedFamily?(knownFamily?'interpretationGroupHolmP':'interpretationGroupHolmPUnknown'):'interpretationGroupP';
  const lines=[namedGroups ? tx(p<0.05?'interpretationGroupMeanDifference':'interpretationGroupMeanInconclusive',
      [measure, group, tx(evidence, [pText, knownFamily?familySize:''])])
    : tx(conclusion,[finding,pText,knownFamily?familySize:''])];
  if(method==='kendall') {const tau=value('Kendall tau-b');if(finite(tau)&&Math.abs(tau)<=1)lines.push(tx('interpretationKendall',[fmt(tau)]));}
  if(['onesample_t','ttest','paired_t'].includes(method) && validInterval(receipt,'estimate','ci_lower','ci_upper','confidence_level')) {
    const first=method==='paired_t'?receipt.first_feature:receipt.first_group,second=method==='paired_t'?receipt.second_feature:receipt.second_group;
    const effect=method==='onesample_t'?t('interpretationMeanSingle'):receipt.direction==='first_minus_second'
      ? typeof first==='string'&&typeof second==='string'?tx('interpretationMeanPairNamed',[first,second]):t('interpretationMeanFirstSecond')
      : t('interpretationMeanDifference');
    lines.push(tx('interpretationMeanEffect',[effect,fmt(receipt.estimate as number),fmt((receipt.confidence_level as number)*100),fmt(receipt.ci_lower as number),fmt(receipt.ci_upper as number)]));
  }
  const twoGroups = omnibus && (receipt.group_count===2 || Array.isArray(receipt.groups) && receipt.groups.length===2);
  let caveat=t(twoGroups?'interpretationTwoGroup_'+method:nullKey);
  if(method==='normality' && finite(result.used_rows) && result.used_rows>5000)caveat+=' '+t('interpretationShapiroLarge');
  if(p===0)caveat+=' '+t('interpretationPZero');
  lines.push(caveat);
  return lines.slice(0,3);
}
