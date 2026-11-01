export type Cell = string | number | boolean | null;
export type Column = { name: string; dtype: string; numeric: boolean; missing: number; unique: number };
export type DatasetInfo = { id: string; name: string; created_at: string; rows: number; column_count: number };
export type Dataset = Omit<DatasetInfo, 'column_count'> & { columns: Column[]; summary: { column: string; count: number; mean: number | null; min: number | null; max: number | null }[]; preview: Record<string, Cell>[] };
export const chartKinds = ['bar', 'line', 'area', 'horizontal', 'stacked', 'scatter', 'bubble', 'histogram', 'box', 'pie', 'donut', 'heatmap', 'radar', 'funnel', 'treemap', 'waterfall'] as const;
export type ChartKind = typeof chartKinds[number];
export type ChartConfig = {
  kind: ChartKind; title: string; x: string; y: string; group: string; size: string;
  aggregation: 'sum' | 'mean' | 'count' | 'median' | 'min' | 'max'; bins: number; color: string;
  filter_column: string; filter_op: 'contains' | 'eq' | 'gt' | 'lt'; filter_value: string;
};
export type ChartResult = { kind: ChartKind; source_rows: number; data: unknown[]; labels?: string[]; note?: string; truncated?: boolean };
export type Widget = { id: string; datasetId: string; config: ChartConfig; wide: boolean };
export type Board = { id: string; name: string; widgets: Widget[] };
export type AnalysisMethod = 'descriptive' | 'correlation' | 'ttest' | 'anova' | 'regression' | 'kmeans' | 'dbscan' | 'pca' | 'isolation_forest';
export type AnalysisConfig = { method: AnalysisMethod; features: string[]; target: string; group: string; k: number; eps: number; min_samples: number; contamination: number; correlation: 'pearson' | 'spearman' };
export type ResultTable = { title: string; columns: string[]; rows: Record<string, Cell>[] };
export type AnalysisResult = { parameters: AnalysisConfig; method: AnalysisMethod; source_rows: number; used_rows: number; dropped_rows: number; tables: ResultTable[]; metrics: { label: string; value: number | null }[]; plot: ChartResult | null; notes: string[] };
export const initialChart: ChartConfig = { kind: 'bar', title: '카테고리별 매출', x: '', y: '', group: '', size: '', aggregation: 'sum', bins: 15, color: '#6c5ce7', filter_column: '', filter_op: 'contains', filter_value: '' };
