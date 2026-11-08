"""Deterministic interval/partition fixtures for C08 real-browser checks."""
import io
import math
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq


def intervals():
    base=np.datetime64('2024-01-01T00:00:00','ns').astype('int64')
    starts=[];ends=[];tasks=[];resources=[];durations=[]
    for i in range(18):
        start=int(base)+i*3_600_000_000_000
        duration=0 if i==2 else 1 if i==3 else (i%4+1)*900_000_000_000
        starts.append(start);ends.append(start+duration);tasks.append(f'Task {i%9+1}')
        resources.append('Team A' if i%2==0 else 'Team B');durations.append(duration/1e9)
    for values in [starts,ends,tasks,resources,durations]:values.append(values[0])
    output=io.BytesIO()
    table=pa.table({'start':pa.array(starts,type=pa.timestamp('ns')),
                    'end':pa.array(ends,type=pa.timestamp('ns')),'task':tasks,
                    'resource':resources,'duration':durations})
    pq.write_table(table,output)
    return output.getvalue()


def clusters():
    random=np.random.default_rng(42)
    lines=['x,y,z']
    for index in range(600):
        center=[(-4,-3),(0,4),(4,-2)][index%3]
        x,y=random.normal(center,.3)
        lines.append(f'{x:.9f},{y:.9f},{math.sin(index*.3):.9f}')
    return ('\n'.join(lines)+'\n').encode()
