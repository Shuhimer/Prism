"""Partial autocorrelation of the shared bounded contiguous regular cohort."""
def run(source,result):
    from ..analytics.regular_series import load_sql
    from ..analytics.partial_autocorrelation import evaluate
    c=source.config
    series=load_sql(source.connection,source.sql,{'columns':source.columns,'rows':result['source_rows']},order=c.x,measure=c.y,scope=c.series_scope,window_rows=c.series_window_rows,max_rows=100000,grid=c.series_grid,time_zone=c.time_zone)
    receipt=evaluate(series.values,max_lag=c.pacf_lags)
    result.update(data=[{'x':row['lag'],'lag':row['lag'],'label':str(row['lag']),'value':row['value'],'status':row['status']} for row in receipt['data']],selections=[],x_axis_type='value',y_axis_type='value',x_label='Lag (observation intervals)',y_label='Partial autocorrelation',pacf={**receipt,'cohort':series.receipt,'source_rows':series.receipt['source_rows'],'selected_rows':len(series.values),'selection_scope':'none','derived_brush':False,'projection_warning':series.receipt.get('projection_warning'),'measurement_basis':'finite Float64 projection; unavailable_constant refers to the projected selected series'})
    result['note']='Selected contiguous regular cohort; exact full-source order validation may scan/spill. Measurements use finite Float64 projection; finer source distinctions may merge, and constant status refers to that projection. PACF uses biased autocovariances and Yule–Walker/Durbin recursion; reference bands are pointwise white-noise approximations, not model-order proof. Lag points never filter source rows.'
    return result
