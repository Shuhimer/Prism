"""Bounded native-order series collection; no fitting, interpolation or row sampling."""
from dataclasses import dataclass
from decimal import Decimal
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import numbers
import numpy as np
from fastapi import HTTPException
from ... import engine as e

MAX_ROWS = 100000


@dataclass
class SeriesData:
    values: np.ndarray
    native_order: list
    receipt: dict


def _fail(message):
    raise HTTPException(422, message)


def settings(scope='auto',window_rows=MAX_ROWS,max_rows=MAX_ROWS,grid='auto',time_zone='UTC'):
    if scope not in {'auto','full','latest'}: _fail('Regular series scope must be auto, full or latest; random sampling is unsupported.')
    if isinstance(window_rows,bool) or not isinstance(window_rows,numbers.Integral) or not 2 <= window_rows <= min(max_rows,MAX_ROWS):
        _fail(f'Regular series window_rows must be between 2 and {min(max_rows,MAX_ROWS)}.')
    if grid not in {'auto','elapsed','calendar'}: _fail('Regular series grid must be auto, elapsed or calendar.')
    try: ZoneInfo(time_zone)
    except (ZoneInfoNotFoundError,ValueError,TypeError): _fail('Choose a valid IANA series time zone.')


def _dtype(profile,name):
    entry=profile.get(name,'')
    return str(entry.get('dtype','')) if isinstance(entry,dict) else str(entry)


def _calendar(order,time_zone):
    import pandas as pd
    stamps=[]
    for value in order:
        stamp=pd.Timestamp(value)
        if stamp.tzinfo is None: stamp=stamp.tz_localize('UTC').tz_convert(time_zone)
        else: stamp=stamp.tz_convert(time_zone)
        stamps.append(stamp)
    # Calendar arithmetic retains the local wall clock across DST and month lengths.
    local=[stamp.tz_localize(None) for stamp in stamps]
    clocks={(s.hour,s.minute,s.second,s.microsecond,s.nanosecond) for s in local}
    if len(clocks)>1:return None
    candidates=[('day',pd.DateOffset(days=1)),('week',pd.DateOffset(weeks=1)),
                ('month',pd.DateOffset(months=1)),('month_end',pd.offsets.MonthEnd(1)),
                ('quarter',pd.DateOffset(months=3)),('year',pd.DateOffset(years=1))]
    for label,offset in candidates:
        if all(a+offset==b for a,b in zip(local,local[1:])): return label
    return None


def _validate_grid(order,grid,time_zone):
    import pandas as pd
    temporal=isinstance(order[0],(date,datetime,pd.Timestamp,np.datetime64))
    if temporal:
        try:
            stamps=[pd.Timestamp(v) for v in order]
            stamps=[s.tz_localize('UTC') if s.tzinfo is None else s for s in stamps]
            keys=[s.value for s in stamps]
            cadence=_calendar(order,time_zone) if grid!='elapsed' else None
        except (ValueError,TypeError,OverflowError) as exc:
            _fail(f'Invalid temporal regular-series coordinate: {exc}')
        if cadence: return 'calendar',cadence
        if grid=='calendar': _fail('Selected series does not follow a supported calendar cadence; prepare a regular grid first.')
        differences=[b-a for a,b in zip(keys,keys[1:])]
        if differences and differences[0]>0 and all(d==differences[0] for d in differences): return 'elapsed',f'{differences[0]} nanoseconds'
    else:
        if grid=='calendar': _fail('Calendar grid requires a date or timestamp order column.')
        try:
            keys=[Decimal.from_float(float(v)) if isinstance(v,(float,np.floating)) else Decimal(v.item() if isinstance(v,np.integer) else v) for v in order]
            # Decimal subtraction must retain native 128-bit integers and tiny float steps.
            from decimal import localcontext
            with localcontext() as context:
                context.prec=1200
                differences=[b-a for a,b in zip(keys,keys[1:])]
                regular=differences and differences[0]>0 and all(d==differences[0] for d in differences)
            if regular:return 'elapsed',str(differences[0])
            if all(isinstance(v,(float,np.floating)) for v in order):
                array=np.asarray(order,dtype=np.float32 if all(isinstance(v,np.float32) for v in order) else np.float64)
                delta=np.diff(array)
                step=float(np.median(delta))
                # Floating arithmetic jitter only: cap tolerance well below a missing step.
                tolerance=min(abs(step)*.01,max(abs(step)*1e-9,8*np.max(np.abs(np.spacing(array)))))
                if step>0 and np.all(np.abs(delta-step)<=tolerance):
                    return 'elapsed',f'{step} (Float64 grid tolerance {tolerance})'
        except (ValueError,TypeError,ArithmeticError): pass
    _fail('Selected series has an irregular grid or gap; filter a contiguous regular window or prepare a regular grid. Rows are never dropped or interpolated.')


def _finish(order,values,source_rows,*,scope,window_rows,max_rows,grid,time_zone,dtype=''):
    import pandas as pd
    order=[pd.Timestamp(v) if isinstance(v,np.datetime64) else v for v in order]
    if len(order)<2: _fail('Regular series requires at least two ordered observations.')
    applied,cadence=_validate_grid(order,grid,time_zone)
    try: array=np.asarray(values,dtype=np.float64)
    except (ValueError,TypeError,OverflowError): _fail('Selected series measurements must have a finite Float64 projection.')
    if not np.isfinite(array).all(): _fail('Selected series contains missing or nonfinite measurements; choose a complete contiguous window. Rows are never dropped.')
    receipt={'source_rows':int(source_rows),'selected_rows':len(order),'older_rows':int(source_rows)-len(order),
             'scope_requested':scope,'scope_applied':'latest' if scope=='latest' or source_rows>len(order) else 'full',
             'window_rows':int(window_rows),'max_rows':int(max_rows),'window_start':str(order[0]),'window_end':str(order[-1]),
             'grid_requested':grid,'grid_applied':applied,'cadence':cadence,'time_zone':time_zone,
             'coordinate_type':'float64','source_measurement_dtype':dtype,
             'projection_warning':'Measurements use finite Float64 projection; finer source distinctions may merge.',
             'order_validation_scope':'full_source','measurement_validation_scope':'selected_window',
             'validation_cost':'Exact global order count/distinct scan; engine aggregation may spill. Bounded returned rows do not imply constant validation cost.',
             'interpolated_rows':0,'sampled':False}
    return SeriesData(array,list(order),receipt)


def load_sql(connection,source,profile,*,order,measure,scope='auto',window_rows=MAX_ROWS,max_rows=MAX_ROWS,grid='auto',time_zone='UTC'):
    settings(scope,window_rows,max_rows,grid,time_zone)
    profile=profile.get('columns',profile)
    if isinstance(profile,list):profile={c['name']:c for c in profile}
    if order==measure or order not in profile or measure not in profile: _fail('Choose distinct existing order and measurement columns.')
    dtype=_dtype(profile,order)
    # DATE has no timezone or instant; retain the established chart UTC calendar contract.
    if dtype.upper()=='DATE':time_zone='UTC'
    if not (e.numeric(dtype) or e.temporal(dtype)): _fail('Regular series order must be numeric, date or timestamp.')
    if not e.numeric(_dtype(profile,measure)): _fail('Regular series measurement must be numeric.')
    o=e.ident(order)
    invalid=f'{o} IS NULL'+(f' OR NOT isfinite({o})' if e.numeric(dtype) else '')
    n,missing,distinct=connection.execute(f'SELECT count(*),count(*) FILTER(WHERE {invalid}),count(DISTINCT {o}) FROM ({source}) AS series_source').fetchone()
    if missing or distinct!=n: _fail('Regular series order must be unique and nonmissing across the full source; filter invalid or duplicate coordinates first.')
    if scope=='full' and n>window_rows: _fail(f'Full regular series exceeds the {window_rows} row window; select auto/latest or filter the source.')
    # Native fetchall preserves UHUGEINT/Decimal; VARCHAR timestamps preserve sub-microsecond order.
    expression=f'CAST({o} AS VARCHAR)' if e.temporal(dtype) else o
    rows=connection.execute(f'SELECT {expression},{e.finite(measure)} FROM ({source}) AS series_source ORDER BY {o} DESC LIMIT {int(window_rows)}').fetchall()
    rows.reverse()
    if dtype.upper() in {'FLOAT','FLOAT32','REAL'}:rows=[(np.float32(v),y) for v,y in rows]
    if e.temporal(dtype):
        import pandas as pd
        rows=[(pd.Timestamp(v),y) for v,y in rows]
    return _finish([r[0] for r in rows],[r[1] for r in rows],n,scope=scope,window_rows=window_rows,max_rows=max_rows,grid=grid,time_zone=time_zone,dtype=_dtype(profile,measure))


def load_frame(frame,*,order,measure,scope='auto',window_rows=MAX_ROWS,max_rows=MAX_ROWS,grid='auto',time_zone='UTC'):
    settings(scope,window_rows,max_rows,grid,time_zone)
    if order==measure or order not in frame or measure not in frame: _fail('Choose distinct existing order and measurement columns.')
    import pandas as pd
    series=frame[order]
    if series.isna().any() or series.duplicated().any(): _fail('Regular series order must be unique and nonmissing across the full source.')
    native=series.tolist()
    if native and all(isinstance(v,date) and not isinstance(v,datetime) for v in native):time_zone='UTC'
    if native and isinstance(native[0],(str,bytes,bool,np.bool_)): _fail('Regular series order must be numeric, date or timestamp.')
    for value in native:
        if isinstance(value,Decimal) and not value.is_finite(): _fail('Regular series order must be finite.')
        if isinstance(value,(float,np.floating)) and not np.isfinite(value): _fail('Regular series order must be finite.')
    if scope=='full' and len(frame)>window_rows: _fail(f'Full regular series exceeds the {window_rows} row window; select auto/latest or filter the source.')
    selected=frame.sort_values(order).tail(window_rows)
    return _finish(list(selected[order].to_numpy()),selected[measure].tolist(),len(frame),scope=scope,window_rows=window_rows,max_rows=max_rows,grid=grid,time_zone=time_zone,dtype=str(frame[measure].dtype))
