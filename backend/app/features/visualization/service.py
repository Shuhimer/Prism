"""Extended chart orchestration. Database aggregates precede bounded rendering."""
from fastapi import HTTPException
from ... import engine as e
from .context import context
from ...charts import display_categories
from .source import Source
from .contracts import validate
from . import aggregates, distributions, points


from ..datasets.point_samples import cached

@cached('extended')
def prepare(identifier,config):
    profile,columns,sql=context(identifier,config)
    validate(config,columns)
    with e.session() as conn:
        conn.execute("SET TimeZone='UTC'")
        source=Source(conn,sql,columns,config)
        count=source.rows(f'SELECT count(*) AS n FROM ({sql})')[0]['n'] if config.cross_filters or config.related_filters or config.filter_column and config.filter_value else profile['rows']
        result={'kind':config.kind,'source_rows':count,'total_rows':profile['rows'],'engine':'duckdb','truncated':False,'selections':[], 'data':[], 'note':'Full filtered population · bounded server aggregation · DuckDB spill execution','time_zone':source.zone,'time_unit':source.unit,'x_label':config.x,'y_label':config.y,'extended':True}
        if not count and config.kind!='missingness':
            if config.cross_filters or config.related_filters:return {**result,'empty':True}
            raise HTTPException(422,'No rows match the filters.')
        if config.kind=='forest':
            from . import forest
            result=forest.run(source,result)
        elif config.kind=='missingness':
            from . import missingness
            result=missingness.run(source,result)
        elif config.kind=='pacf':
            from . import pacf
            result=pacf.run(source,result)
        elif config.kind=='heatmap':
            labels=config.dimensions or [key for key,dtype in columns.items() if e.numeric(dtype)][:20]
            if len(labels)<2:raise HTTPException(422,'Select at least two numeric dimensions.')
            terms=[f'corr({e.finite(a)},{e.finite(b)}) AS c{i}_{j}' for i,a in enumerate(labels) for j,b in enumerate(labels) if j>=i]
            values=source.rows(f'SELECT {",".join(terms)} FROM ({sql})')[0]
            result.update(labels=labels,data=[[i,j,values[f'c{min(i,j)}_{max(i,j)}']] for i in range(len(labels)) for j in range(len(labels))],extended=False)
        elif config.kind in {'scatter','bubble','parallel','scatter_matrix','geo'}:result=points.run(source,result)
        elif config.kind=='qq':
            from . import normal_qq
            result=normal_qq.run(source,result,include_selections=config.include_selections)
        elif config.kind=='network':
            from . import network
            result=network.run(source,result)
        elif config.kind=='gantt':
            from . import gantt
            result=gantt.run(source,result)
        elif config.kind=='acf':
            from . import acf
            result=acf.run(source,result)
        elif config.kind=='bump':
            from . import bump
            result=bump.run(source,result)
        elif config.kind=='bland_altman':
            from . import agreement
            result=agreement.run(source,result)
        elif config.kind=='candlestick':
            from . import ohlc
            result=ohlc.run(source,result)
        elif config.kind=='mosaic':
            from . import mosaic
            result=mosaic.run(source,result)
        elif config.kind=='dumbbell':
            from . import dumbbell
            result=dumbbell.run(source,result)
        elif config.kind=='ecdf':
            from . import ecdf
            result=ecdf.run(source,result)
        elif config.kind=='density2d':result=distributions.density2d(source,result)
        elif config.kind in {'kde','violin','box'}:result=distributions.run(source,result)
        else:result=aggregates.run(source,result)
        if not result['data'] and config.kind!='missingness':raise HTTPException(422,'No valid observations for this chart.')
        return display_categories(result)
