"""Bounded preprocessing state; SQL scans may aggregate/spill over all valid rows."""
from ... import engine as e
from .stable_coordinates import from_bounds
from .streamed_ols import coordinate


def fit_sql(connection,source,features,*,reader=e.rows):
    values=[e.finite(name) for name in features]
    base=f'SELECT {",".join(value+" AS "+e.ident(name) for value,name in zip(values,features))} FROM ({source}) WHERE '+ ' AND '.join(value+' IS NOT NULL' for value in values)
    terms=['count(*) AS n']+[term for i,col in enumerate(features) for term in [f'min({e.ident(col)}) AS lo{i}',f'max({e.ident(col)}) AS hi{i}']]
    bounds=reader(connection,f'SELECT {",".join(terms)} FROM ({base})')[0]
    if not bounds['n']:return {'rows':0,'state':None,'base':base,'constant':[]}
    conditioning=from_bounds([bounds[f'lo{i}'] for i in range(len(features))],[bounds[f'hi{i}'] for i in range(len(features))])
    normalized=f'SELECT {",".join(coordinate(e.ident(col),a,s)+" AS "+e.ident(col) for col,a,s in zip(features,conditioning["anchor"],conditioning["prescale"]))} FROM ({base})'
    terms=[f'avg({e.ident(col)}) AS m{i},stddev_pop({e.ident(col)}) AS s{i}' for i,col in enumerate(features)]
    summary=reader(connection,f'SELECT {",".join(terms)} FROM ({normalized})')[0]
    state={**conditioning,'mean':[summary[f'm{i}'] for i in range(len(features))],'scale':[summary[f's{i}'] or 1. for i in range(len(features))]}
    return {'rows':int(bounds['n']),'state':state,'base':base,'constant':[not summary[f's{i}'] for i in range(len(features))]}


def count_unique(connection,source,features,*,fitted=None,reader=e.rows):
    fitted=fitted or fit_sql(connection,source,features,reader=reader)
    if not fitted['rows']:return 0
    state=fitted['state']
    coordinates=[f'(({coordinate(e.ident(name),a,p)})-({e.literal(m)}))/({e.literal(s)})' for name,a,p,m,s in zip(features,state['anchor'],state['prescale'],state['mean'],state['scale'])]
    return int(reader(connection,f'SELECT count(DISTINCT ({",".join(coordinates)})) AS n FROM ({fitted["base"]})')[0]['n'])
