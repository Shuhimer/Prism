import { Sheet, FileQuestion, GitMerge, Layers3, Table2, Workflow, WandSparkles } from 'lucide-react';
import type { DatasetInfo } from '../../types';
import { t } from '../../i18n';
import { SourceTypeIcon, sourceTypeIcons, sourceTypeLabels } from '../connections/SourceTypeIcon';
import { datasetOriginKind } from './managementModel';
import './datasetOriginIcon.css';

const operationIcons = {join: GitMerge, pivot: Table2, preparation: WandSparkles, model: Workflow, derived: Layers3, source: Sheet, unknown: FileQuestion};
const labels: Record<string, string> = {join:'Join', pivot:'Pivot', preparation:'Data preprocessing', model:'Analysis model', derived:'Derived', source:'Source', unknown:'Unknown origin'};
/** Compact provenance cue with an accessible label, separate from the dataset name. */
export function DatasetOriginIcon({dataset}: {dataset: DatasetInfo}) {
  const kind = datasetOriginKind(dataset);
  const knownConnector = Object.hasOwn(sourceTypeIcons, kind);
  const Icon = operationIcons[kind as keyof typeof operationIcons] || FileQuestion;
  const label = t(sourceTypeLabels[kind] || labels[kind] || 'Unknown origin');
  return <span className="dataset-origin-icon" role="img" aria-label={label} title={label}>{knownConnector ? <SourceTypeIcon kind={kind} size={16}/> : <Icon size={16} aria-hidden="true" focusable="false"/>}</span>;
}
