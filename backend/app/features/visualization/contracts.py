"""Chart-specific input roles shared by execution and assistant validation."""
from fastapi import HTTPException
from ... import engine

NEW_KINDS = {'grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','violin','kde','interval','pareto','bullet','sankey','sunburst','calendar','parallel','scatter_matrix','geo'}
TIME_X = {'bullet','waterfall','line','area','bar','horizontal','stacked','scatter','bubble','grouped','percent_stacked','stacked_area','multi_line','combo','matrix_heatmap','density2d','interval','calendar','box','violin'}
POINTS = {'scatter','bubble','density2d'}
DISTRIBUTIONS = {'histogram','box','violin','kde'}
MULTI = {'line','area','grouped','percent_stacked','stacked_area','multi_line','combo'}
DIMENSIONS = {'heatmap','sunburst','parallel','scatter_matrix'}
NO_X = {'histogram','kde','heatmap','sunburst','parallel','scatter_matrix'}
GROUP_REQUIRED = {'stacked','grouped','percent_stacked','stacked_area','matrix_heatmap','sankey'}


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
    if config.kind not in {'heatmap','parallel','scatter_matrix'}:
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
    if config.kind=='combo':numeric(config.secondary_y,'secondary measure')
    if config.kind=='interval':
        numeric(config.lower,'lower bound');numeric(config.upper,'upper bound')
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
    if config.kind=='heatmap' and config.dimensions and len(config.dimensions)<2:raise HTTPException(422,'Correlation needs at least two numeric dimensions.')
    if len(set(config.dimensions))!=len(config.dimensions) or len(set(config.measures))!=len(config.measures):raise HTTPException(422,'Selected columns must be distinct.')
    temporal=engine.temporal(columns.get(config.x,''))
    if config.x_type=='time' and not temporal:raise HTTPException(422,'Time axes require a typed date/time column. Convert text during data preparation.')
    if config.x_type=='value' and not engine.numeric(columns.get(config.x,'')):raise HTTPException(422,'A numeric axis requires a numeric X column.')
    if config.kind=='calendar' and not temporal:raise HTTPException(422,'Calendar requires a typed date/time X column.')
    if config.time_unit!='raw' and (config.kind not in TIME_X or not temporal or config.x_type=='category'):
        raise HTTPException(422,'Time buckets require a temporal X axis supported by this chart.')
    if config.time_unit!='raw' and config.kind in POINTS:raise HTTPException(422,'Point charts preserve individual timestamps; use an aggregate chart for time bucketing.')
    if config.kind=='calendar' and config.time_unit not in {'raw','day'}:raise HTTPException(422,'Calendar uses daily buckets.')
    if config.x_type!='auto' and config.kind not in TIME_X:raise HTTPException(422,'This chart does not expose a continuous X axis.')


def extended(config,columns):
    return (config.kind in NEW_KINDS or config.time_unit!='raw' or config.x_type!='auto'
            or bool(config.measures) or config.kind=='heatmap' and bool(config.dimensions)
            or config.kind in {'line','area'} and config.series_mode=='group' and bool(config.group)
            or config.kind in TIME_X and engine.temporal(columns.get(config.x,''))
            or config.kind in POINTS and engine.temporal(columns.get(config.y,''))
            or (config.sort_by!='x' or config.sort_desc) and config.kind not in DISTRIBUTIONS|{'heatmap','scatter','bubble'})


def catalog():
    from typing import get_args
    from ...charts import ChartKind
    return {'charts':[{'kind':kind,'time_x':kind in TIME_X,'time_bucket':kind in TIME_X-POINTS,
                       'numeric_or_time_y':kind in POINTS,'multi_measures':kind in MULTI,
                       'dimensions':kind in DIMENSIONS,'x_required':kind not in NO_X|{'box','violin'},
                       'group_required':kind in GROUP_REQUIRED,
                       'required_extra':{'combo':['secondary_y'],'interval':['lower','upper'],'bullet':['target'],'sankey':['group'],'matrix_heatmap':['group'],'sunburst':['dimensions'],'parallel':['dimensions'],'scatter_matrix':['dimensions']}.get(kind,[]),
                       'point_modes':['sample','full'] if kind in {'scatter','bubble'} else [],
                       'dimension_limit':{'heatmap':20,'parallel':8,'scatter_matrix':5,'sunburst':4}.get(kind),
                       'coordinates': 'longitude [-180,180], latitude [-90,90]' if kind=='geo' else 'numeric or typed time' if kind in POINTS else None} for kind in get_args(ChartKind)],
            'time_units':['raw','hour','day','week','month','quarter','year'],
            'time_contract':'Typed DATE/TIMESTAMP only. Naive timestamps mean UTC. Buckets use selected IANA timezone, half-open [start,end) filters, and chronological sorting. Missing intervals are not fabricated as zero.',
            'inputs':'ChartConfig JSON schema defines parameters. Grouped series may use group or measures. Interval bounds are supplied values, not inferred confidence intervals. Correlation dimensions are selectable.',
            'limits':'Bounded render output; aggregation stays on server. Complex charts use DuckDB spill execution. KDE/violin use bounded binned density estimates.'}


def selection_roles(config, columns):
    """Only columns that actually form rendered row predicates can be shared.

    This describes saved chart semantics, never client-supplied column permissions.
    Correlation cells, bubble size and numerical measures are not row selectors.
    """
    kind=config.kind
    if kind=='heatmap':return []
    if kind in POINTS|{'geo'}:return [(config.x,'range'),(config.y,'range')]
    if kind in {'parallel','scatter_matrix'}:return [(name,'range') for name in config.dimensions]
    if kind=='sunburst':return [(name,'in') for name in config.dimensions]
    if kind=='sankey':return [(config.x,'in'),(config.group,'in')]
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
