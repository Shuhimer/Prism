"""Deterministic independent fixtures; no user datasets or production ports."""
import io
import math
from datetime import datetime,timedelta,timezone


def missingness():
    import pyarrow as pa
    import pyarrow.parquet as pq
    table=pa.table({'alpha':pa.array([None,None,'','A','A','B',None,''],type=pa.string()),
        'beta':pa.array([None,1,float('nan'),None,2,2,3,float('inf')],type=pa.float64(),from_pandas=False),
        'gamma':pa.array([None,'C','C','',None,'C',None,'C'],type=pa.string()),
        'all_missing':pa.nulls(8,type=pa.string())})
    buffer=io.BytesIO();pq.write_table(table,buffer);return buffer.getvalue()


def series():
    start=datetime(2024,1,1,tzinfo=timezone.utc)
    value=0.;rows=['time,value']
    for i in range(96):
        value=.65*value+math.sin(i*1.73)+.2*math.cos(i*.37)
        rows.append(f'{(start+timedelta(hours=i)).isoformat()},{value:.16g}')
    return ('\n'.join(rows)+'\n').encode()


def measurements():
    rows=['first,second,group,x,z']
    for i in range(40):
        first=2+math.sin(i*.7)+i*.02;second=first-.4+math.cos(i*.3)*.15
        if i in (3,17):second_text=''
        else:second_text=f'{second:.16g}'
        rows.append(f'{first:.16g},{second_text},{"A" if i<20 else "B"},{math.cos(i*.4)+i*.01:.16g},{math.sin(i*.8)-i*.02:.16g}')
    return ('\n'.join(rows)+'\n').encode()


def supervised(count=400):
    rows=['x,z,response,class']
    for i in range(count):
        x=math.sin(i*.37)+i/count;z=math.cos(i*.21)
        response=3+1.7*x-.8*z+.3*math.sin(i*1.13)
        label='positive' if x+.5*z+.4*math.sin(i*.9)>.5 else 'negative'
        rows.append(f'{x:.16g},{z:.16g},{response:.16g},{label}')
    return ('\n'.join(rows)+'\n').encode()
