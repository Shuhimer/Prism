import { BarChart3, TrendingUp, AreaChart, AlignHorizontalJustifyCenter, Layers3, ScatterChart, CircleDot, ChartNoAxesColumnIncreasing, ChartCandlestick, PieChart, CircleDashed, Grid2X2, Radar, Filter as Funnel, LayoutGrid, BarChart3 as ChartWaterfall, Sigma, GitCompareArrows, TestTubeDiagonal, Network, ChartSpline, Boxes, ScanSearch, ScanLine, Split } from 'lucide-react';
import type { ChartKind, AnalysisMethod } from './types';
export const chartCatalog = [
  { kind: 'bar', label: '막대', en: 'Bar', icon: BarChart3 }, { kind: 'line', label: '선', en: 'Line', icon: TrendingUp },
  { kind: 'area', label: '영역', en: 'Area', icon: AreaChart }, { kind: 'horizontal', label: '가로 막대', en: 'Horizontal', icon: AlignHorizontalJustifyCenter },
  { kind: 'stacked', label: '누적 막대', en: 'Stacked', icon: Layers3 }, { kind: 'scatter', label: '산점도', en: 'Scatter', icon: ScatterChart },
  { kind: 'bubble', label: '버블', en: 'Bubble', icon: CircleDot }, { kind: 'histogram', label: '히스토그램', en: 'Histogram', icon: ChartNoAxesColumnIncreasing },
  { kind: 'box', label: '상자그림', en: 'Box plot', icon: ChartCandlestick }, { kind: 'pie', label: '원형', en: 'Pie', icon: PieChart },
  { kind: 'donut', label: '도넛', en: 'Donut', icon: CircleDashed }, { kind: 'heatmap', label: '히트맵', en: 'Heatmap', icon: Grid2X2 },
  { kind: 'radar', label: '레이더', en: 'Radar', icon: Radar }, { kind: 'funnel', label: '퍼널', en: 'Funnel', icon: Funnel },
  { kind: 'treemap', label: '트리맵', en: 'Treemap', icon: LayoutGrid }, { kind: 'waterfall', label: '폭포', en: 'Waterfall', icon: ChartWaterfall },
] satisfies { kind: ChartKind; label: string; en: string; icon: typeof BarChart3 }[];
export const methods = [
  { method: 'ecdf', label: '누적분포 (ECDF)', desc: '구간 설정 없이 관측값의 누적 비율 비교', icon: ChartSpline, mining: false },
  { method: 'qq', label: '정규 Q-Q 그림', desc: '이론 정규 분위수와 관측 분위수 비교', icon: ScatterChart, mining: false },
  { method: 'normality', label: '정규성 검정', desc: 'Shapiro–Wilk · 3~5,000개 유효 관측', icon: TestTubeDiagonal, mining: false },
  { method: 'mannwhitney', label: 'Mann–Whitney U', desc: '두 독립 집단의 순위 기반 분포 비교', icon: TestTubeDiagonal, mining: false },
  { method: 'kruskal', label: 'Kruskal–Wallis', desc: '여러 독립 집단의 순위 기반 비교', icon: Split, mining: false },
  { method: 'lof', label: 'Local Outlier Factor', desc: '주변 관측의 밀도와 비교한 국소 이상치', icon: ScanSearch, mining: true },
  { method: 'descriptive', label: '기술 통계', desc: '분포, 사분위수, 왜도와 결측값', icon: Sigma, mining: false },
  { method: 'correlation', label: '상관 분석', desc: 'Pearson · Spearman 상관관계', icon: GitCompareArrows, mining: false },
  { method: 'ttest', label: 'Welch t 검정', desc: '두 독립 집단의 평균 비교', icon: TestTubeDiagonal, mining: false },
  { method: 'anova', label: '일원 ANOVA', desc: '여러 집단의 평균 비교', icon: Split, mining: false },
  { method: 'regression', label: '선형 회귀', desc: '다중 변수 예측과 계수 분석', icon: ChartSpline, mining: false },
  { method: 'kmeans', label: 'K-Means', desc: '유사한 관측값의 군집 탐색', icon: Boxes, mining: true },
  { method: 'dbscan', label: 'DBSCAN', desc: '밀도 기반 군집과 노이즈 탐색', icon: Network, mining: true },
  { method: 'pca', label: 'PCA', desc: '주성분으로 차원을 축소', icon: ScanLine, mining: true },
  { method: 'isolation_forest', label: 'Isolation Forest', desc: '데이터의 이상 관측값 탐지', icon: ScanSearch, mining: true },
] satisfies { method: AnalysisMethod; label: string; desc: string; icon: typeof Sigma; mining: boolean }[];
