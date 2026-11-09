import {additionalIds} from './additionalMethods';
/** Evaluation evidence is recorded by the server, never inferred from metric names. */
export type EvaluationEvidence = {
  schema_version?: number;
  evaluation_kind?: 'holdout' | 'training' | 'fitted_without_validation' | string;
  assumption_status?: string;
  observation_unit?: string;
  split?: string;
  train_rows?: number;
  test_rows?: number;
  seed?: number | null;
  requested_test_fraction?: number | null;
  actual_test_fraction?: number | null;
};
export const randomHoldoutMethods = new Set([...additionalIds('regression','classification'),
  'regression', 'regression_compare', 'ridge', 'lasso', 'elasticnet', 'huber',
  'quantile_regression', 'random_forest_regression', 'gradient_boosting_regression',
  'svr', 'pls_regression', 'logistic_classification', 'random_forest_classification',
  'gradient_boosting_classification',
]);
const kinds: Record<string, string> = {
  holdout: 'Holdout evaluation', training: 'Training-data evaluation',
  fitted_without_validation: 'Fitted without validation',
};
const splits: Record<string, string> = {
  random_holdout: 'Random holdout', stratified_random_holdout: 'Stratified random holdout',
  independent_random_holdout: 'Shared random holdout',
  deterministic_hash_holdout: 'Deterministic hash holdout',
  chronological_one_step: 'Chronological one-step holdout',
  resubstitution: 'Training data reused', none: 'No validation split',
};
const assumptions: Record<string, string> = {
  unverified_assumptions: 'Independence not specified',
  declared_independent: 'Independence declared by user',
  method_specific: 'Method-specific assumptions',
};
export function evaluationView(result: {method: string; evaluation?: EvaluationEvidence}) {
  if (!result.evaluation && !randomHoldoutMethods.has(result.method) &&
      !['autoregression', 'cox_ph'].includes(result.method)) return null;
  const evidence = result.evaluation;
  const label = evidence?.evaluation_kind && kinds[evidence.evaluation_kind];
  if (!label) return {label: 'Evaluation evidence not recorded', legacy: true, facts: []};
  const facts: {label: string; value: string | number; format?: 'count' | 'percent'}[] = [];
  if (evidence.assumption_status && assumptions[evidence.assumption_status])
    facts.push({label: 'Assumptions', value: assumptions[evidence.assumption_status]});
  if (evidence.split && splits[evidence.split]) facts.push({label: 'Validation split', value: splits[evidence.split]});
  for (const [key, title] of [['train_rows', 'Training rows'], ['test_rows', 'Evaluation rows'], ['seed', 'Random seed']] as const) {
    const value = evidence[key];
    if (typeof value === 'number' && Number.isSafeInteger(value) && value >= 0)
      facts.push({label: title, value, format: 'count'});
  }
  for (const [key, title] of [['requested_test_fraction', 'Requested holdout'], ['actual_test_fraction', 'Actual holdout']] as const) {
    const value = evidence[key];
    if (typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 1 &&
        (key !== 'actual_test_fraction' || evidence.evaluation_kind === 'holdout'))
      facts.push({label: title, value, format: 'percent'});
  }
  return {label, legacy: false, facts};
}
