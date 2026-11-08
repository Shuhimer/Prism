import type {DatasetQuality} from './features/datasets/quality';
import { t } from './i18n';
import type { ManagedSourceSummary } from './managedSources';
export type Cell = string | number | boolean | null;
export type Column = { name: string; dtype: string; numeric: boolean; missing: number; unique: number; unique_approximate?: boolean };
export type DatasetInfo = { classification?: 'source' | 'derived' | 'unknown'; lineage?: { operation: 'join' | 'pivot' | 'preparation' | 'model' | null; parents: { id: string; name: string }[]; status: 'complete' | 'partial' | 'unknown' }; id: string; name: string; created_at: string; rows: number; column_count: number; managed_source?: ManagedSourceSummary; pinned_dependencies?: { dataset_id: string; version_id: string }[]; kind?: 'file' | 'join' | 'pivot' };
export type Dataset = Omit<DatasetInfo, 'column_count'> & { quality?:DatasetQuality; columns: Column[]; summary: { column: string; count: number; mean: number | null; min: number | null; max: number | null; median?:number|null; std?:number|null; median_approximate?:boolean }[]; preview: Record<string, Cell>[]; preview_columns?: string[]; total_columns?: number; preview_truncated_columns?: boolean };
export const chartKinds = ['bar', 'line', 'area', 'horizontal', 'stacked', 'scatter', 'bubble', 'histogram', 'box', 'pie', 'donut', 'heatmap', 'radar', 'funnel', 'treemap', 'waterfall', 'grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','violin','kde','interval','pareto','bullet','sankey','sunburst','calendar','parallel','scatter_matrix','geo'] as const;
export type ChartKind = typeof chartKinds[number];
export type ChartConfig = {
  metric?:{id:string;version:number};
  cross_filters?:CrossFilter[];
  series_mode?:'single'|'group';measures?:string[];dimensions?:string[];secondary_y?:string;lower?:string;upper?:string;target?:string;
  x_type?:'auto'|'category'|'value'|'time';time_unit?:'raw'|'hour'|'day'|'week'|'month'|'quarter'|'year';time_zone?:string;
  sort_by?:'x'|'value';sort_desc?:boolean;bandwidth?:number;max_points?:number;point_mode?:'sample'|'full';

  kind: ChartKind; title: string; x: string; y: string; group: string; size: string;
  aggregation: 'sum' | 'mean' | 'count' | 'median' | 'min' | 'max'; bins: number; color: string;
  filter_column: string; filter_op: 'contains' | 'eq' | 'gt' | 'lt'; filter_value: string;
};
export type CrossFilter = { column: string; operator: 'in' | 'range'; values?: (string | null)[]; lower?: number | null; upper?: number | null; upper_inclusive?: boolean };
export type ChartSelection = { label: string; conditions: CrossFilter[]; bounds?: [[number, number], [number, number]] };
export type ResultBasis = { evidence_status?:string; mode?:string; input_token?:string; conditions_token?:string; computed_at?:string; source_as_of?:string|null; filter_count?:number; sampled?:boolean|null; used_rows?:number|null; dropped_rows?:number|null };
export type ChartResult = { metric?:{name:string;version:number;unit?:string;created_at?:string;physical_version_id?:string;data_policy?:string;scope_note?:string}; change_points?:number[]; extended?:boolean;time_zone?:string;y_time_zone?:string;time_unit?:string;group_axis_type?:string;y_axis_type?:'time'|'value';years?:string[];nodes?:{name:string}[];dimensions?:{name:string;type:string;time_zone?:string}[]; surface?:import('./features/analytics/ResponseSurface').SurfaceData; value_min?:number; value_max?:number; value_format?:'count'; basis?:ResultBasis; step?: 'end'; x_label?: string; y_label?: string; x_axis_type?: 'category' | 'value' | 'time'; x_axis_scale?: boolean; kind: ChartKind; source_rows: number; total_rows?: number; data: unknown[]; selections?: ChartSelection[]; empty?: boolean; labels?: string[]; note?: string; truncated?: boolean };
export type CanvasRect = { x: number; y: number; w: number; h: number; z: number };
export type Widget = { columnIndex?: number; showTitle?: boolean; insightRunId?:string; insightSaved?:boolean; sharedBoardId?: string; placed?: boolean; agentColumns?: string[]; agentPrompt?: string; kind?: 'agent' | 'chart' | 'analysis' | 'table' | 'text' | 'markdown' | 'image' | 'background'; tableColumns?: string[]; content?: string; layout?: CanvasRect; runId?: string; view?: 'summary' | 'plot' | 'table'; tableIndex?: number; id: string; datasetId: string; config: ChartConfig; wide: boolean };
export type Board = { relationshipRevision?:number; relationshipRoutes?:import("./features/relationships/model").RelationshipRoute[]; shared?: boolean; role?: 'owner' | 'editor' | 'viewer'; visibility?: 'restricted' | 'workspace'; id: string; name: string; widgets: Widget[]; revision?: number };
export type AnalysisMethod = 'logistic_classification' | 'random_forest_classification' | 'gradient_boosting_classification' | 'autoregression' | 'association_rules' | 'kaplan_meier' | 'cox_ph' | 'regression_compare' | 'descriptive' | 'correlation' | 'ttest' | 'anova' | 'regression' | 'kmeans' | 'dbscan' | 'pca' | 'isolation_forest' | 'ecdf' | 'qq' | 'normality' | 'mannwhitney' | 'kruskal' | 'lof' | 'onesample_t' | 'paired_t' | 'wilcoxon' | 'levene' | 'friedman' | 'hotelling' | 'kendall' | 'ridge' | 'lasso' | 'elasticnet' | 'huber' | 'quantile_regression' | 'random_forest_regression' | 'gradient_boosting_regression' | 'svr' | 'pls_regression' | 'cusum' | 'pettitt' | 'ruptures';
export type AnalysisConfig = { change_points?:import('./features/analytics/ChangePointOptions').ChangePointSettings; hyperparameters?: import('./features/analytics/AnalysisOptions').Hyperparameters; tuning?:{enabled?:boolean;folds?:number;trials?:number}; event_column?:string; scenario_run_id?:string; observation_unit?:'unknown'|'independent'|'time'|'grouped'; alpha?: number; quantile?: number; null_mean?: number; order_column?: string; order_columns?: string[]; persist_model?: boolean; method: AnalysisMethod; features: string[]; target: string; group: string; k: number; eps: number; min_samples: number; contamination: number; correlation: 'pearson' | 'spearman'; execution_mode?: 'auto' | 'exact' | 'sample' | 'latest'; sample_size?: number };
export type ResultTable = { title: string; columns: string[]; rows: Record<string, Cell>[] };
export type AnalysisRun = { id: string; created_at: string; result: AnalysisResult };
export type AnalysisRunInfo = { id: string; created_at: string; dataset_id: string; method: AnalysisMethod; parameters: AnalysisConfig };
export type AnalysisResult = { applied_parameters?:{estimator:string;parameters:Record<string,string|number|boolean|null>;execution?:string;passes?:number}; automatic_selection?:{strategy:string;population_rows?:number;eligible_rows?:number|null;selected_rows?:number;limit?:number|null;effective_mode?:string;excluded_invalid_rows?:number|null;unselected_eligible_rows?:number;seed?:number|null}; analysis_window?:{policy:string;selected_rows:number;population_rows:number;excluded_older_rows:number;first_order_key?:string;last_order_key?:string}; evaluation?: import('./features/analytics/evaluation').EvaluationEvidence; column_results?: {column:string;status: string;error?:string;result?:AnalysisResult}[]; simulation?: import('./features/analytics/ScenarioPanel').ScenarioModel; basis?:ResultBasis; model_id?: string; output_dataset_id?: string; source_snapshot_dataset_id?: string; dataset_id?: string; provenance?: { schema_version: number; definition_sha256: string; seed: number; versions: Record<string, string>; snapshot: boolean }; parameters: AnalysisConfig; method: AnalysisMethod; source_rows: number; used_rows: number|null; dropped_rows: number|null; tables: ResultTable[]; metrics: { label: string; value: number | null }[]; plot: ChartResult | null; notes: string[] };
export const initialChart: ChartConfig = { kind: 'bar', get title(){return t("카테고리별 매출");}, x: '', y: '', group: '', size: '', aggregation: 'sum', bins: 15, color: '#6c5ce7', filter_column: '', filter_op: 'contains', filter_value: '' };
export type Job = { poll_url?: string; cancel_url?: string; id: string; kind: string; status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled'; created_at: string; updated_at: string; result: { measurements?:{worker_queue_ms?:number;worker_execute_ms?:number;submission_to_attempt_ms?:number|null}; dataset_id?: string; analysis?: AnalysisResult; value?: unknown; download_url?: string; filename?: string } | null; error: string | null };


/** Secure UUID v4, including HTTP contexts that omit Crypto.randomUUID. */
export function uuid(): string {
  const secure = globalThis.crypto;
  if (typeof secure?.randomUUID === 'function') return secure.randomUUID();
  if (typeof secure?.getRandomValues !== 'function') {
    throw new Error(t("안전한 ID를 생성할 수 없습니다. 암호학적 난수를 지원하는 브라우저를 사용해 주세요."));
  }
  const bytes = secure.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, value => value.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

/** Explicit preferences win; chart widgets show their title by default. */
export function widgetTitleVisible(widget: Pick<Widget, "kind" | "showTitle">): boolean {
  return widget.showTitle ?? (widget.kind === undefined || widget.kind === "chart");
}
