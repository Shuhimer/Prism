import type {AnalysisMethod, AnalysisResult, DiagnosticKey} from '../../../types';

export type RegressionSequenceMethod = Extract<AnalysisMethod, 'correlation' | 'vif' | 'regression'>;
export type RegressionSequenceInputs = {target: string; features?: readonly string[]};

export const regressionSequenceSteps = [
  {
    id: 'correlation',
    label: 'Correlation matrix',
    reason: 'Look for strong pairwise relationships among candidate predictors.',
  },
  {
    id: 'vif',
    label: 'Variance inflation factors (VIF)',
    reason: 'Check how well the other predictors jointly explain each predictor.',
  },
  {
    id: 'regression',
    label: 'Linear regression',
    reason: 'Choose the outcome and fit a model with the predictors you want to keep.',
  },
  {
    id: 'diagnostics',
    label: 'Residual diagnostics',
    reason: 'Look for patterns in residuals from the fitted model’s recorded evaluation.',
  },
] as const;

export function regressionSequenceSetup(
  method: RegressionSequenceMethod,
  inputs: RegressionSequenceInputs,
  numericColumns: readonly string[],
): {target: string; features: string[]} {
  const available = new Set(numericColumns);
  const target = available.has(inputs.target) ? inputs.target : '';
  const predictors = (inputs.features ?? []).filter(name => name !== target && available.has(name));
  return {target: method === 'regression' ? target : '', features: [...new Set(predictors)]};
}

export function residualDiagnostic(result: AnalysisResult): DiagnosticKey | undefined {
  const residualKeys = ['residual_vs_fitted', 'residual_distribution', 'residual_qq'] as const;
  return residualKeys.find(key => result.diagnostics?.[key]?.status === 'available')
    ?? residualKeys.find(key => result.diagnostics?.[key]);
}
