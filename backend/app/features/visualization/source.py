"""Typed SQL expressions and bounded results for spill-capable visual aggregates."""
from ... import engine as e
from ...charts import range_condition, value_condition

UNITS={'hour':'1 hour','day':'1 day','week':'1 week','month':'1 month','quarter':'3 months','year':'1 year'}


class Source:
    def __init__(self,connection,sql,columns,config):
        self.connection,self.sql,self.columns,self.config=connection,sql,columns,config
        self.zone='UTC' if columns.get(config.x)=='DATE' else config.time_zone
        from .contracts import TIME_X
        self.temporal=config.kind in TIME_X and e.temporal(columns.get(config.x,'')) and config.x_type!='category'
        self.axis='time' if self.temporal else 'value' if config.x_type=='value' or config.x_type=='auto' and e.numeric(columns.get(config.x,'')) and config.kind in {'bump','line','area','multi_line','stacked_area','combo','scatter','bubble','density2d','interval'} else 'category'
        self.unit='day' if config.kind=='calendar' else config.time_unit
    def rows(self,query):return e.rows(self.connection,query)
    def measure(self,column,aggregation=None):
        aggregation=aggregation or self.config.aggregation
        value=e.finite(column) if e.numeric(self.columns[column]) else e.ident(column)
        from ..metrics.expressions import sql as metric_sql
        return metric_sql(column,f'{ {"mean":"avg"}.get(aggregation,aggregation)}({value})')
    def coordinate(self,column):return e.coordinate(column,self.columns[column])
    def x(self):
        if self.axis=='category':return e.category(self.config.x)
        if not self.temporal or self.unit=='raw':return self.coordinate(self.config.x)
        return f'epoch({self.bucket()})*1000.0'
    def bucket(self):
        return f'time_bucket(INTERVAL {e.literal(UNITS[self.unit])},CAST({e.ident(self.config.x)} AS TIMESTAMPTZ),{e.literal(self.zone)})'
    def x_end(self):
        if not self.temporal or self.unit=='raw':return self.x()
        start=self.bucket()
        if self.unit=='hour':end=f'({start}+INTERVAL \'1 hour\')'
        else:end=f'timezone({e.literal(self.zone)},timezone({e.literal(self.zone)},{start})+INTERVAL {e.literal(UNITS[self.unit])})'
        return f'epoch({end})*1000.0'
    def format_value(self,column,value):
        if value is None:return '(missing)'
        if e.temporal(self.columns.get(column,'')):
            from datetime import datetime
            from zoneinfo import ZoneInfo
            zone='UTC' if self.columns[column]=='DATE' else self.config.time_zone
            return datetime.fromtimestamp(value/1000,ZoneInfo(zone)).isoformat()
        return str(value)
    def label(self,row):
        if self.axis=='category':return str(row['x'])
        start=self.format_value(self.config.x,row['x'])
        return f"[{start}, {self.format_value(self.config.x,row['x_end'])})" if row.get('x_end',row['x'])>row['x'] else start
    def choice(self,row):
        if self.axis=='category':return value_condition(self.config.x,row['x'])
        return range_condition(self.config.x,row['x'],row.get('x_end',row['x']),not(self.temporal and self.unit!='raw'))
    def bounded(self,query,limit=500):
        from fastapi import HTTPException
        rows=self.rows(f'SELECT * FROM ({query}) LIMIT {limit+1}')
        if len(rows)>limit:raise HTTPException(422,f'This chart supports at most {limit} aggregated groups. Filter data or increase the time bucket.')
        return rows
