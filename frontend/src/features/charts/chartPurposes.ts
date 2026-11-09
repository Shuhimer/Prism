import type {ChartKind} from '../../types';
/** Short selected-purpose/accessibility text; stored chart IDs remain unchanged. */
export const chartPurpose:Record<ChartKind,string>={
 forest:'Compare supplied estimates and intervals; each source row stays separate.',
 bar:'Compare aggregated values across categories.',horizontal:'Compare category values with space for long labels.',
 line:'Follow aggregated values over an ordered axis; optionally compare series.',area:'Follow values over an ordered axis with a filled baseline.',
 stacked:'Compare additive category totals and their components.',grouped:'Compare series side by side within each category.',percent_stacked:'Compare nonnegative component shares within each category.',
 stacked_area:'Follow additive component totals across an ordered axis.',multi_line:'Compare multiple measured series across an ordered axis.',combo:'Compare supplied bar and line measures with explicit units.',
 scatter:'Inspect the relationship between two measured coordinates.',bubble:'Inspect two coordinates and an additional size measure.',histogram:'Inspect measurement frequencies across bins.',
 box:'Compare quartiles, whiskers and bounded displayed outliers.',violin:'Compare smoothed measurement distributions and their spread.',kde:'Compare smoothed probability density curves in measurement units.',
 pie:'Compare nonnegative parts of a category total.',donut:'Compare nonnegative parts of a category total in a ring.',
 heatmap:'Inspect correlations among numeric columns; this is not an aggregated category matrix.',matrix_heatmap:'Compare an aggregated measure across two category dimensions.',density2d:'Inspect binned observation density across two measured coordinates.',
 radar:'Compare category measures around a common radial scale.',funnel:'Compare values across named stages; the chart does not infer conversion.',treemap:'Compare category magnitudes through nested rectangles.',waterfall:'Inspect signed contributions and their cumulative total.',
 interval:'Display supplied lower and upper envelopes across an ordered axis; no confidence interval is fitted.',pareto:'Compare category contributions and their cumulative share.',bullet:'Compare an observed measure with a supplied target.',
 sankey:'Inspect directed acyclic flows between source and target categories.',network:'Inspect directed relationships, including cycles and self-links.',sunburst:'Inspect supplied category hierarchy levels and their values.',
 calendar:'Inspect daily aggregated values on a calendar.',parallel:'Inspect multiple measured coordinates for each displayed observation.',scatter_matrix:'Inspect pairwise relationships among selected measurements.',geo:'Locate observations using supplied longitude and latitude.',
 ecdf:'Inspect cumulative measurement proportions with an explicit exact or binned display policy.',qq:'Compare full measurement quantiles with a theoretical normal reference.',
 dumbbell:'Compare two complete-pair category means and their signed change.',mosaic:'Compare joint category counts through count-proportional tile areas.',candlestick:'Inspect supplied open, close, low and high at unique times.',
 bland_altman:'Inspect paired measurement differences and classical agreement limits, not confidence intervals.',bump:'Follow category ranks over periods with competition ties and explicit gaps.',
 acf:'Inspect marginal dependence across regular observation lags.',pacf:'Inspect conditional dependence across regular observation lags.',gantt:'Inspect supplied task start and end times, resources and milestones.',
 missingness:'Inspect exact NULL intersections or co-missing counts; blank and nonfinite values have separate policies.',
};
