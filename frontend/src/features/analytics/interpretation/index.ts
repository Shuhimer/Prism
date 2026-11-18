import {t, tx} from '../../../i18n';
import type {AnalysisResult, DiagnosticKey} from '../../../types';
import {diagnosticNumber} from '../diagnosticPresentation';
import {interpretModels} from './models';
import {interpretStatistics} from './statistics';

const diagnosticReadings: Record<DiagnosticKey, string> = {
  reliability: 'Compare the predicted chance with the observed fraction in each group. Points close to the diagonal indicate closer agreement.',
  precision_recall: 'Follow the curve to see how finding more positive cases changes the fraction of positive predictions that are correct.',
  roc: 'Follow the curve to compare the fraction of positive cases detected with the fraction of negative cases incorrectly flagged.',
  residual_vs_fitted: 'Points above zero are underpredictions. Look for regions where errors stay on one side of zero.',
  residual_distribution: 'The bins show how often errors of different sizes occurred. Positive errors mean the observed value exceeded the prediction.',
  residual_qq: 'Compare the residual points with the reference line. Departures near the ends show where the error distribution differs from the normal reference.',
};

function interpretDiagnostic(result: AnalysisResult, key: DiagnosticKey): string[] {
  const metricName = {
    reliability: 'Brier score', precision_recall: 'Average precision', roc: 'ROC AUC',
    residual_vs_fitted: 'Mean residual', residual_distribution: 'Mean residual', residual_qq: 'Mean residual',
  }[key];
  const metric = result.metrics.find(item => item.label === metricName);
  const reading = diagnosticReadings[key];
  if (!reading) return [];
  if (metric?.value == null || !Number.isFinite(metric.value) ||
      [metric.status, metric.value_status].some(status => status && !['finite', 'available', 'computed'].includes(status))) {
    return [t(reading)];
  }
  return [formatText('The recorded {0} is {1}.', [t(metricName), diagnosticNumber(metric.value)]), t(reading)];
}

function formatText(key: string, values: (string | number)[]): string {
  return tx(key, values).join('');
}

/** Read the selected saved artifact. This never queries the dataset or a model provider. */
export function interpretAnalysisResult(result: AnalysisResult): string[] {
  if (result.diagnostic_key) return interpretDiagnostic(result, result.diagnostic_key);
  const entries = result.column_results;
  if (entries?.length) {
    const succeeded = entries.filter(entry => entry.status === 'succeeded').length;
    return [formatText('{0} of {1} columns produced results. Each column was analyzed separately.', [succeeded, entries.length])];
  }

  if (!result.metrics.length && !result.tables.length && !result.plot) {
    return [t('This saved view has no measurements to interpret.')];
  }
  const statistics = interpretStatistics(result, t, formatText);
  if (statistics.length) return statistics;
  const models = interpretModels(result, t, formatText);
  return models.length ? models : [t('This view has insufficient recorded evidence for a numerical interpretation.')];
}
