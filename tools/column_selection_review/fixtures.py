import csv
import io
import numpy as np
import pandas as pd


def seed(review,client):
    rng=np.random.default_rng(73)
    columns=['normal','skew','constant','empty']+[f'sparse_{i:02}' for i in range(34)]+['best_last','category','other_category','time']
    stream=io.StringIO();writer=csv.writer(stream);writer.writerow(columns)
    for i in range(220):
        writer.writerow([rng.normal(),rng.exponential() if i>=40 else '',1,'',*[rng.normal() if i>=200 else '' for _ in range(34)],rng.normal(),'A' if i%2 else 'B','X' if i%3 else 'Y',f'2026-01-{i//24+1:02}T{i%24:02}:00:00'])
    frame=pd.read_csv(io.StringIO(stream.getvalue()));frame['time']=pd.to_datetime(frame['time'])
    parquet=io.BytesIO();frame.to_parquet(parquet,index=False)
    identifier=review.upload(client,'Column selection review.parquet',parquet.getvalue())
    profile=client.get('/api/datasets/'+identifier).json()
    assert next(column for column in profile['columns'] if column['name']=='time')['dtype'].startswith('TIMESTAMP')
    client.put('/api/dashboards/column-review-report',json={'name':'Selected normality diagnostics','widgets':[]}).raise_for_status()
    return identifier,columns
