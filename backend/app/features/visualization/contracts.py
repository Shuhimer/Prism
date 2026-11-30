"""Chart-specific input roles shared by execution and assistant validation."""
from fastapi import HTTPException
from ... import engine

NEW_KINDS = {'forest','missingness','pacf','qq','network','gantt','acf','bump','bland_altman','candlestick','mosaic','dumbbell','ecdf','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','violin','kde','interval','pareto','bullet','sankey','sunburst','calendar','parallel','scatter_matrix','geo'}
TIME_X = {'pacf','gantt','acf','bump','candlestick','bullet','waterfall','line','area','bar','horizontal','stacked','scatter','bubble','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','interval','calendar','box','violin'}
POINTS = {'scatter','bubble','density2d'}
DISTRIBUTIONS = {'qq','ecdf','histogram','box','violin','kde'}
MULTI = {'line','area','grouped','percent_stacked','stacked_area','multi_line','combo'}
DIMENSIONS = {'missingness','heatmap','sunburst','parallel','scatter_matrix'}
NO_X = {'missingness','qq','ecdf','histogram','kde','heatmap','sunburst','parallel','scatter_matrix'}
GROUP_REQUIRED = {'network','gantt','bump','mosaic','stacked','grouped','percent_stacked','stacked_area','matrix_heatmap','sankey'}


def validate(config, columns):
    def exists(name, role):
        if not name or name not in columns:raise HTTPException(422,f'Select an existing {role} column.')
    def numeric(name, role):
        exists(name,role)
        if not engine.numeric(columns[name]):raise HTTPException(422,f'{role} must be numeric: {name}')
    for name in [*config.measures,*config.dimensions,config.lower,config.upper,config.target,config.secondary_y,config.filter_column]:
        if name:exists(name,'configured')
    if config.kind not in NO_X and config.kind not in {'box','violin'}:exists(config.x,'X')
    if config.kind in {'box','violin'} and config.x:exists(config.x,'group')
    if config.kind not in {'missingness','network','gantt','mosaic','heatmap','parallel','scatter_matrix'}:
        if config.kind in POINTS and engine.temporal(columns.get(config.y,'')):pass
        elif config.aggregation=='count' and config.kind not in POINTS|DISTRIBUTIONS|{'interval','bullet','geo'}:exists(config.y,'counted measure')
        else:numeric(config.y,'Y measure')
    if config.kind in POINTS:
        if config.x_type=='category':raise HTTPException(422,'Point charts require continuous numeric/time coordinates.')
        if not (engine.numeric(columns[config.x]) or engine.temporal(columns[config.x])):raise HTTPException(422,'Point X must be numeric or a typed date/time column.')
    if config.kind=='geo':
        numeric(config.x,'longitude');numeric(config.y,'latitude')
    if config.size and config.kind in {'bubble','scatter','geo'}:numeric(config.size,'size')
    if config.group:exists(config.group,'group')
    if config.kind in GROUP_REQUIRED and not config.measures:exists(config.group,'group')
    if config.kind=='sankey':exists(config.group,'target node')
    if config.kind=='matrix_heatmap':exists(config.group,'matrix row')
    if config.kind=='missingness':
        maximum=8 if config.missingness_view=='patterns' else 20
        if not 2<=len(config.dimensions)<=maximum:raise HTTPException(422,f'Missingness {config.missingness_view} requires 2–{maximum} distinct dimensions.')
        if config.metric is not None or config.group or config.measures:raise HTTPException(422,'Missingness uses selected dimensions without saved metric formulas or grouping.')
    if config.kind=='qq':
        from ..analytics.categorical import allowed_dtype
        if config.group and not allowed_dtype(columns[config.group]):raise HTTPException(422,'QQ comparison groups require scalar categorical values.')
        if config.metric is not None:raise HTTPException(422,'Normal QQ does not support saved metric formulas.')
        if config.max_points>20000:raise HTTPException(422,'QQ supports at most 20,000 deterministic display points; full source ranks are retained on the server.')
    if config.kind=='network':
        from ..analytics.categorical import allowed_dtype
        exists(config.group,'target node')
        if not all(allowed_dtype(columns[name]) for name in [config.x,config.group]):raise HTTPException(422,'Network source/target need scalar text, boolean or numeric node identities.')
        if config.y:numeric(config.y,'optional edge weight')
        if config.metric is not None:raise HTTPException(422,'Network does not support saved metric formulas.')
        if config.time_unit!='raw' or config.x_type not in {'auto','category'}:raise HTTPException(422,'Network node identities are categorical; time buckets/continuous axes are unsupported.')
    if config.kind=='gantt':
        from ..analytics.categorical import allowed_dtype
        exists(config.group,'task label')
        for name in [config.x,config.y]:
            exists(name,'time endpoint')
            if not engine.temporal(columns[name]):raise HTTPException(422,'Gantt start/end require typed date or timestamp columns.')
        for name in [config.group,*([config.resource] if config.resource else [])]:
            exists(name,'task/resource label')
            if not allowed_dtype(columns[name]):raise HTTPException(422,'Gantt task/resource labels require scalar text, boolean or numeric-code columns.')
        if config.metric is not None or config.measures or config.dimensions:raise HTTPException(422,'Gantt uses supplied typed-time endpoints and task/resource labels without metric formulas or extra measures.')
        if config.x_type not in {'auto','time'} or config.time_unit!='raw':raise HTTPException(422,'Gantt preserves supplied intervals without time buckets or categorical compression.')
    if config.kind in {'acf','pacf'}:
        if config.metric is not None or config.group or config.measures or config.dimensions:raise HTTPException(422,'ACF uses one ordinary numeric measurement and one order column, without groups or saved metric formulas.')
        if config.x==config.y or not(engine.numeric(columns[config.x]) or engine.temporal(columns[config.x])):raise HTTPException(422,'ACF requires a separate numeric or typed time order column.')
        if config.x_type=='category' or config.time_unit!='raw':raise HTTPException(422,'ACF preserves the supplied regular order without time buckets or category compression.')
    if config.kind=='bump':
        from ..analytics.categorical import allowed_dtype
        if config.group==config.x or not allowed_dtype(columns.get(config.group,'')):raise HTTPException(422,'Bump requires a scalar entity column distinct from periods.')
        if config.metric is not None:raise HTTPException(422,'Bump supports ordinary numeric columns and their selected aggregation; saved metric formulas are not supported.')
        if not(engine.numeric(columns[config.x]) or engine.temporal(columns[config.x])):raise HTTPException(422,'Bump requires a numeric or typed time period X.')
        if config.x_type=='category':raise HTTPException(422,'Bump preserves numeric/time period spacing; choose a continuous period axis.')
        numeric(config.y,'ranked measure')
        if config.dimensions or config.measures:raise HTTPException(422,'Bump uses one measure and one entity group, without extra dimensions or measures.')
    if config.kind=='bland_altman':
        numeric(config.x,'first measurement A');numeric(config.y,'second measurement B')
        if config.x==config.y:raise HTTPException(422,'Bland–Altman requires two distinct measurement columns.')
        if config.group or config.measures or config.dimensions:raise HTTPException(422,'Bland–Altman uses two matched numeric measurements without series groups.')
        if config.max_points>20000:raise HTTPException(422,'Bland–Altman renders at most 20,000 points; use a bounded display sample.')
    if config.kind=='candlestick':
        if not engine.temporal(columns[config.x]):raise HTTPException(422,'Candlestick X requires typed date/time values.')
        if config.x_type not in {'auto','time'} or config.time_unit!='raw':raise HTTPException(422,'Candlestick uses supplied unique timestamps without implicit time buckets.')
        for name,role in [(config.y,'open'),(config.secondary_y,'close'),(config.lower,'low'),(config.upper,'high')]:numeric(name,role)
        if config.group or config.measures or config.dimensions:raise HTTPException(422,'Candlestick requires one supplied series; filter assets before drawing.')
        if config.max_points>20000:raise HTTPException(422,'Candlestick display windows support at most 20,000 latest valid candles.')
    if config.kind=='mosaic':
        from ..analytics.categorical import allowed_dtype
        exists(config.group,'second category')
        if config.x==config.group:raise HTTPException(422,'Mosaic requires two distinct category columns.')
        if not all(allowed_dtype(columns[name]) for name in (config.x,config.group)):
            raise HTTPException(422,'Mosaic categories must be scalar text, boolean, or numeric codes; temporal, nested and binary columns are unsupported.')
    if config.kind=='dumbbell':
        numeric(config.secondary_y,'endpoint B')
        numeric(config.y,'endpoint A')
        if config.y==config.secondary_y:raise HTTPException(422,'Dumbbell endpoints must use distinct numeric columns.')
        if config.aggregation!='mean':raise HTTPException(422,'Dumbbell supports complete-pair means only.')
        if config.group or config.measures:raise HTTPException(422,'Dumbbell uses category X and two endpoints, without series groups or extra measures.')
    if config.kind=='combo':numeric(config.secondary_y,'secondary measure')
    if config.kind=='interval':
        numeric(config.lower,'lower bound');numeric(config.upper,'upper bound')
    if config.kind=='forest':
        from ..analytics.categorical import allowed_dtype
        if not allowed_dtype(columns[config.x]):raise HTTPException(422,'Forest labels must be scalar categorical values.')
        numeric(config.y,'reported estimate');numeric(config.lower,'supplied lower bound');numeric(config.upper,'supplied upper bound')
        if config.metric is not None or config.group or config.measures or config.dimensions:raise HTTPException(422,'Forest preserves supplied interval rows without aggregation, metric formulas or series grouping.')
    if config.kind=='bullet':numeric(config.target,'target')
    for name in config.measures:numeric(name,'additional measure')
    if config.measures and config.kind not in MULTI:raise HTTPException(422,'Multiple measures are not supported by this chart.')
    if config.measures and config.group:raise HTTPException(422,'Choose either multiple measures or a series group, not both.')
    if config.kind in {'parallel','scatter_matrix','sunburst'}:
        maximum=5 if config.kind=='scatter_matrix' else 4 if config.kind=='sunburst' else 8
        if not 2<=len(config.dimensions)<=maximum:raise HTTPException(422,f'Select 2–{maximum} dimensions.')
    if config.kind in {'heatmap','parallel','scatter_matrix'}:
        for name in config.dimensions:
            if config.kind!='heatmap' and engine.temporal(columns[name]):continue
            numeric(name,'dimension')
    if config.kind=='heatmap' and (len(config.dimensions)<2 if config.dimensions else sum(engine.numeric(dtype) for dtype in columns.values())<2):raise HTTPException(422,'Correlation needs at least two numeric dimensions.')
    if len(set(config.dimensions))!=len(config.dimensions) or len(set(config.measures))!=len(config.measures):raise HTTPException(422,'Selected columns must be distinct.')
    temporal=engine.temporal(columns.get(config.x,''))
    if config.x_type=='time' and not temporal:raise HTTPException(422,'Time axes require a typed date/time column. Convert text during data preparation.')
    if config.x_type=='value' and not engine.numeric(columns.get(config.x,'')):raise HTTPException(422,'A numeric axis requires a numeric X column.')
    if config.kind=='calendar' and not temporal:raise HTTPException(422,'Calendar requires a typed date/time X column.')
    if config.time_unit!='raw' and (config.kind not in TIME_X or not temporal or config.x_type=='category'):
        raise HTTPException(422,'Time buckets require a temporal X axis supported by this chart.')
    if config.time_unit!='raw' and config.kind in POINTS:raise HTTPException(422,'Point charts preserve individual timestamps; use an aggregate chart for time bucketing.')
    if config.kind=='calendar' and config.time_unit not in {'raw','day'}:raise HTTPException(422,'Calendar uses daily buckets.')
    if config.x_type!='auto' and config.kind not in TIME_X and not(config.kind in {'forest','mosaic','dumbbell','network'} and config.x_type=='category') and not(config.kind=='bland_altman' and config.x_type=='value'):raise HTTPException(422,'This chart does not expose a continuous X axis.')


def extended(config,columns):
    return (config.kind in NEW_KINDS or config.time_unit!='raw' or config.x_type!='auto'
            or bool(config.measures) or config.kind=='heatmap' and bool(config.dimensions)
            or config.kind in {'line','area'} and config.series_mode=='group' and bool(config.group)
            or config.kind in TIME_X and engine.temporal(columns.get(config.x,''))
            or config.kind in POINTS and engine.temporal(columns.get(config.y,''))
            or (config.sort_by!='x' or config.sort_desc) and config.kind not in DISTRIBUTIONS|{'heatmap','scatter','bubble'})


def input_roles(kind):
    """Schema-only native roles; eligibility never asserts unseen joint values."""
    roles={}
    if kind not in NO_X:roles['x']={'types':['scalar'],'required':kind not in {'box','violin'}}
    if kind not in {'missingness','network','gantt','mosaic','heatmap','parallel','scatter_matrix'}:
        roles['y']={'types':['numeric','time'] if kind in POINTS else ['numeric'],'required':True,'count_accepts_any':kind not in POINTS|DISTRIBUTIONS|{'forest','interval','bullet','geo','bump','dumbbell','acf','pacf','candlestick','bland_altman'}}
    if kind in POINTS|{'acf','pacf','bump'}:roles['x']['types']=['numeric','time']
    if kind in {'calendar','candlestick','gantt'}:roles['x']['types']=['time']
    if kind in {'geo','bland_altman'}:roles['x']['types']=['numeric']
    if kind in {'forest','network','mosaic'}:roles['x']['types']=['scalar_category']
    if kind=='gantt':roles['y']={'types':['time'],'required':True};roles['resource']={'types':['scalar_category'],'required':False}
    if kind=='network':roles['y']={'types':['numeric'],'required':False}
    if kind in GROUP_REQUIRED or kind in {'line','area','multi_line','qq','ecdf','kde','scatter','bubble'}:
        roles['group']={'types':['scalar_category'] if kind in {'qq','network','mosaic','gantt','bump'} else ['scalar'],'required':kind in GROUP_REQUIRED,'alternative':'measures' if kind in GROUP_REQUIRED&MULTI else None}
    for role in {'forest':['lower','upper'],'candlestick':['secondary_y','lower','upper'],'combo':['secondary_y'],'dumbbell':['secondary_y'],'interval':['lower','upper'],'bullet':['target']}.get(kind,[]):roles[role]={'types':['numeric'],'required':True,'semantic_role_requires_confirmation':True}
    if kind in DIMENSIONS:
        roles['dimensions']={'types':['numeric'] if kind=='heatmap' else ['numeric','time'] if kind in {'parallel','scatter_matrix'} else ['any'] if kind=='missingness' else ['scalar'],'minimum':2,'maximum':{'missingness':20,'heatmap':20,'parallel':8,'scatter_matrix':5,'sunburst':4}[kind],'automatic_numeric_dimensions':kind=='heatmap'}
    if kind in MULTI:roles['measures']={'types':['numeric'],'required':False,'maximum':6,'excludes':'group'}
    if kind in {'bubble','scatter','geo'}:roles['size']={'types':['numeric'],'required':False}
    return {'native':roles,'derived_coordinates':{'qq':['theoretical_quantile'],'acf':['lag','coefficient'],'pacf':['lag','coefficient'],'bland_altman':['pair_mean','difference'],'bump':['rank'],'heatmap':['correlation'],'density2d':['bin_count'],'missingness':['null_pattern','co_missing_rate']}.get(kind,[]),'distinct_roles':[['x','y']] if kind in {'acf','pacf','bland_altman'} else [['y','secondary_y']] if kind=='dumbbell' else [['x','group']] if kind in {'mosaic','bump','sankey'} else [],'availability':'schema and cached coverage only; full filtered joint/value preflight remains authoritative'}


def catalog():
    from typing import get_args
    from ...charts import ChartKind
    return {'charts':[{'kind':kind,'input_roles':input_roles(kind),'time_x':kind in TIME_X,'time_bucket':kind in TIME_X-POINTS-{'candlestick','acf','pacf','gantt'},
                       'numeric_or_time_y':kind in POINTS,'multi_measures':kind in MULTI,
                       'dimensions':kind in DIMENSIONS,'x_required':kind not in NO_X|{'box','violin'},
                       'group_required':kind in GROUP_REQUIRED-MULTI,'group_or_measures':kind in GROUP_REQUIRED&MULTI,
                       'required_extra':{'forest':['lower','upper'],'missingness':['dimensions'],'network':['group'],'gantt':['group'],'bump':['group'],'candlestick':['secondary_y','lower','upper'],'mosaic':['group'],'dumbbell':['secondary_y'],'combo':['secondary_y'],'interval':['lower','upper'],'bullet':['target'],'sankey':['group'],'matrix_heatmap':['group'],'sunburst':['dimensions'],'parallel':['dimensions'],'scatter_matrix':['dimensions']}.get(kind,[]),
                       'forest_contract':{'label':'x','estimate':'y','supplied_lower':'lower','supplied_upper':'upper','reference':'forest_reference=None,0,1; annotation only','full_valid_row_limit':500,'aggregation':False,'bounds':'lower <= upper; point containment is not required','missing_policy':'Exclude missing/nonfinite numeric rows and reversed bounds with explicit source/valid/reason counts','selection':'native label AND estimate AND lower AND upper; all identical tuples, no derived brush','precision':'Original numeric texts plus affine engineering Float64 coordinates; duplicate labels retain separate lanes'} if kind=='forest' else None,
                       **({'presentation_options': {'scatter_line': {'value': 'x_mean', 'scope': 'Per group, mean displayed Y at each X, connected in X order; uses sampled points in sample mode.'}}} if kind=='scatter' else
                          {'presentation_options': {'combo_points': {'value': True, 'scope': 'Display aggregated primary measures as points on the left axis; secondary_y remains a line on the right axis.'}}} if kind=='combo' else
                          {'presentation_options': {'bar_average_line': {'value': True, 'scope': 'Categorical simple bars only: arithmetic mean of displayed finite bar values, equal weight per category; original units; no extra query; coexists with reference_line.'}}} if kind in {'bar','horizontal'} else {}),
                       'point_modes':['sample','full'] if kind in {'scatter','bubble','bland_altman'} else [],
                       'dimension_limit':{'missingness':20,'heatmap':20,'parallel':8,'scatter_matrix':5,'sunburst':4}.get(kind),
                       'missingness_contract':{'numeric_y_required':False,'minimum_dimensions':2,'views':['patterns','co_missing'],'dimensions':{'patterns':[2,8],'co_missing':[2,20]},'pattern_display_limit':30,'full_pattern_limit':256,'pattern_policy':'NULL only; nonfinite counts separately; blanks observed','selection':'none; masks and pair rates are derived aggregates'} if kind=='missingness' else None,
                       'pacf_contract':{'minimum_rows':3,'order':'x','measurement':'y','max_rows':100000,'max_lags':1000,'default_lags':40,'estimator':'Yule–Walker/Durbin with biased autocovariances','reference':'pointwise white-noise approximation','selection':'none; lag is not a source coordinate'} if kind=='pacf' else None,
                       'qq_contract':{'measurement':'y','x_required':False,'optional_group':'group','group_limit':12,'group_missing':'NULL separate; native numeric special group aliases retained','plotting_positions':'Hazen (rank-0.5)/full group N','reference_line':'Full-population type7 Q1/Q3 through standard normal quartiles; N1 line unavailable, constants flat','display_budget':'max_points default5000/cap20000; deterministic rank thinning preserves tails, never source sampling','selection':'native measurement IN plus optional group IN; all native ties, no theoretical-X brush','precision':'native numeric sorting/keys; engineering Float64 display with original text/status','global_cost':'Full source count/order/rank can scan and spill; bounded output is not constant work'} if kind=='qq' else None,
                       'network_contract':{'source':'x','target':'group','optional_weight':'y','aggregation':'count without weight; nonnegative finite weight sum otherwise, normalized in saved requests','numeric_y_required':False,'node_limit':100,'edge_limit':1000,'layout':'canonical typed-node deterministic circle; layout distances are not statistical distances','topology':'cycles, reciprocal edges, self-loops and zero-weight edges retained','selection':'original source AND target membership; nodes informational, no incident OR/brush','identity':'typed native numeric/boolean/string keys; role predicates preserve native labels and signed-zero aliases','invalid_rows':'explicit error; never silently drop relationships'} if kind=='network' else None,
                       'gantt_contract':{'start':'x','end':'y','task':'group','optional_resource':'resource','full_interval_limit':2000,'endpoints':'typed date/timestamps; native end >= start; same-column milestone allowed','viewport':'all bounded intervals retained; no hidden latest or random sampling','selection':'native task/start/end/resource membership; all exact duplicate tuples','overlap_brush':False,'precision':'native nanosecond duration distinguishes milestones from Float64 collapsed positive intervals'} if kind=='gantt' else None,
                       'ordered_series_contract':{'order':'x','measurement':'y','max_window_rows':100000,'scope':['auto','full','latest'],'grid':['auto','elapsed','calendar'],'max_lags':1000,'default_lags':40,'statistic':'Biased centered/scaled FFT autocorrelation; lag0=1 for nonconstant series','constant':'unavailable zero variance','reference_band':'Approximate marginal white-noise +/-1.96/sqrt(N); not simultaneous confidence','selection':'none; lag is not source coordinate','validation_cost':'Exact full-source order scan/distinct may spill; selected native rows bounded'} if kind=='acf' else None,
                       'ranking_contract':{'period':'x','entity':'group','measure':'y','rank_order':['high','low'],'ties':'competition 1,1,3','entity_limit':20,'period_limit':500,'cell_limit':10000,'period_window':'all filtered periods within explicit bounds; no hidden latest/top-k','missing':'gaps, never zero imputation','selection':'native period and entity; time-only brush, never rank','saved_metrics':False} if kind=='bump' else None,
                       'agreement_contract':{'measurement_a':'x','measurement_b':'y','difference':'B-A','statistics':'full finite pairs; sample SD; bias +/- 1.96 SD limits of agreement, not CI','default_max_points':5000,'max_points_limit':20000,'selection':'native A/B point predicates only','derived_brush':False} if kind=='bland_altman' else None,
                       'ohlc_contract':{'time':'x','open':'y','close':'secondary_y','low':'lower','high':'upper','input':'one supplied series with unique time','window':'latest valid candles','default_max_points':5000,'max_points_limit':20000,'time_buckets':False} if kind=='candlestick' else None,
                       'contingency_contract':{'first_category':'x','second_category':'group','numeric_y_required':False,'aggregation':'row_count','pair_policy':'complete','category_limit':20,'area':'count/N','zero_cells':'preserved in data; no area'} if kind=='mosaic' else None,
                       'comparison_contract':{'endpoint_a':'y','endpoint_b':'secondary_y','aggregation':'mean','pair_policy':'complete','category_limit':200,'selection':'X category only'} if kind=='dumbbell' else None,
                       'distribution_contract': {'measurement_field':'y','measurement_type':'numeric','optional_group_field':'group','exact_distinct_limit':5000,'group_limit':12,'overflow':'full-source common-edge histogram CDF estimate','coordinate_type':'float64'} if kind=='ecdf' else None,
                       'coordinates': 'longitude [-180,180], latitude [-90,90]' if kind=='geo' else 'numeric or typed time' if kind in POINTS else None} for kind in get_args(ChartKind)],
            'time_units':['raw','hour','day','week','month','quarter','year'],
            'time_contract':'Typed DATE/TIMESTAMP only. Naive timestamps mean UTC. Buckets use selected IANA timezone, half-open [start,end) filters, and chronological sorting. Missing intervals are not fabricated as zero.',
            'inputs':'ChartConfig JSON schema defines parameters. ECDF uses numeric y and optional group, without X; full-source float64 exact cumulative values or explicit common-bin estimates. Grouped series may use group or measures. Interval bounds are supplied values, not inferred confidence intervals. Correlation dimensions are selectable.',
            'limits':'Bounded render output; aggregation stays on server. Complex charts use DuckDB spill execution. KDE/violin use bounded binned density estimates.'}


def selection_roles(config, columns):
    """Only columns that actually form rendered row predicates can be shared.

    This describes saved chart semantics, never client-supplied column permissions.
    Correlation cells, bubble size and numerical measures are not row selectors.
    """
    kind=config.kind
    if kind=='forest':return [(config.x,'in'),(config.y,'in'),(config.lower,'in'),(config.upper,'in')]
    if kind=='qq':return [(config.y,'in')]+([(config.group,'in')] if config.group else [])
    if kind=='network':return [(config.x,'in'),(config.group,'in')]
    if kind=='gantt':return [(config.x,'in'),(config.y,'in'),(config.group,'in')]+([(config.resource,'in')] if config.resource else [])
    if kind in {'acf','pacf','missingness'}:return []
    if kind=='bump':return [(config.x,'range'),(config.group,'in')]
    if kind=='bland_altman':return [(config.x,'range'),(config.y,'range')]
    if kind=='candlestick':return [(config.x,'range')]
    if kind=='mosaic':return [(config.x,'in'),(config.group,'in')]
    if kind=='heatmap':return []
    if kind in POINTS|{'geo'}:return [(config.x,'range'),(config.y,'range')]
    if kind in {'parallel','scatter_matrix'}:return [(name,'range') for name in config.dimensions]
    if kind=='sunburst':return [(name,'in') for name in config.dimensions]
    if kind=='sankey':return [(config.x,'in'),(config.group,'in')]
    if kind=='ecdf':return [(config.y,'range')]+([(config.group,'in')] if config.group else [])
    if kind=='histogram':return [(config.y,'range')]
    if kind=='kde':return [(config.group,'in')] if config.group else []
    if kind in {'box','violin'} and not config.x:
        return [(config.group,'in')] if config.group and (kind=='violin' or extended(config,columns)) else []
    from .source import Source
    axis=Source(None,'',columns,config).axis
    selections=[(config.x,'range' if axis!='category' else 'in')] if config.x else []
    grouped=kind in {'stacked','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap'} or kind in {'line','area'} and config.series_mode=='group'
    if grouped and config.group and not config.measures:selections.append((config.group,'in'))
    return selections
