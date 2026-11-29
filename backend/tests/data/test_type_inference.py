import polars as pl
import pytest
from app import imports,storage
from app.features.datasets.inference import normalize_file


def test_full_column_inference_ignores_blanks_and_preserves_identifiers(tmp_path):
    path=tmp_path/'input.parquet'
    pl.DataFrame({'number':[None,'','  ','12','3.5'],'integer':['','1',None,'2','3'],'text':['a','',None,' b ','2'],
        'id':['001','002',None,'',' '],'day':['2026-01-01',None,'','  ','2026-02-02']}).write_parquet(path)
    normalize_file(path);frame=pl.read_parquet(path)
    assert frame.schema['number']==pl.Float64 and frame['number'].to_list()==[None,None,None,12,3.5]
    assert frame.schema['integer']==pl.Int64
    assert frame['id'].to_list()==['001','002',None,None,None]
    assert frame['text'].to_list()==['a',None,None,' b ','2']
    assert frame.schema['day']==pl.Date


def test_late_values_are_not_lost_to_csv_inference_sample(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    path=tmp_path/'late.csv';path.write_text('value,other\n'+''.join(' ,1\n' for _ in range(21000))+'3.25,2\n')
    result=imports.ingest('late.csv',path)
    assert result['columns'][0]['numeric']
    assert result['columns'][0]['missing']==21000


@pytest.mark.parametrize('format',['csv','json','ndjson','xlsx','parquet'])
def test_upload_formats_ignore_null_and_blank_cells(tmp_path,monkeypatch,format):
    import pandas as pd
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    frame=pd.DataFrame({'value':[None,'','  ','NULL','3.5','7.25'],'key':['a','b','c','d','e','f']})
    path=tmp_path/f'input.{format}'
    if format=='csv':frame.to_csv(path,index=False)
    elif format=='json':frame.to_json(path,orient='records')
    elif format=='ndjson':frame.to_json(path,orient='records',lines=True)
    elif format=='xlsx':frame.to_excel(path,index=False)
    else:frame.to_parquet(path,index=False)
    result=imports.ingest(path.name,path,True)
    col=next(c for c in result['columns'] if c['name']=='value')
    if format=='parquet':
        assert not col['numeric'] and col['missing']==1
    else:
        assert col['numeric'] and col['missing']==4


def test_double_metadata_flag_is_reconciled_before_analysis(tmp_path,monkeypatch):
    import json
    import pandas as pd
    from app.analysis import AnalysisConfig
    from app.sql_analysis import run
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    result=storage.save('double',pd.DataFrame({'x':[1.,2.,3.,4.,5.]}))
    with storage.connect() as connection:
        row=connection.execute('SELECT profile_json FROM datasets WHERE id=?',(result['id'],)).fetchone()
        profile=json.loads(row[0]);profile['columns'][0]['numeric']=False
        connection.execute('UPDATE datasets SET profile_json=? WHERE id=?',(json.dumps(profile),result['id']))
    assert storage.get(result['id'])['columns'][0]['numeric']
    assert run(result['id'],AnalysisConfig(method='onesample_t',features=['x']))['used_rows']==5


@pytest.mark.parametrize('value,dtype',[
    ('2026-01-01T12:34:56',pl.Datetime('us')),
    ('2026-01-01 12:34:56',pl.Datetime('us')),
    ('2026-01-01T12:34:56+09:00',pl.Datetime('us','UTC')),
])
def test_datetime_inference_preserves_time_and_zone(tmp_path,value,dtype):
    path=tmp_path/'time.parquet';pl.DataFrame({'time':[None,' ',value]}).write_parquet(path)
    normalize_file(path);result=pl.read_parquet(path)
    assert result.schema['time']==dtype
    assert result['time'].null_count()==2

@pytest.mark.parametrize('values,dtype,expected',[
    (['20261015','20240229'],pl.Date,['2026-10-15','2024-02-29']),
    (['20261015135204','20240229000000'],pl.Datetime('us'),['2026-10-15 13:52:04','2024-02-29 00:00:00']),
])
def test_compact_calendar_values_take_priority_over_numbers(tmp_path,values,dtype,expected):
    path=tmp_path/'compact.parquet'
    pl.DataFrame({'time':[None,'',' NULL ','  '+values[0]+'  ',values[1]]}).write_parquet(path)
    normalize_file(path);result=pl.read_parquet(path)
    assert result.schema['time']==dtype
    assert result['time'].null_count()==3
    assert [str(v) for v in result['time'].drop_nulls()]==expected

@pytest.mark.parametrize('values,dtype',[
    (['20260229','20261015'],pl.Int64),
    (['20261015135260','20261015135204'],pl.Int64),
    (['20261015240000','20261015135204'],pl.Int64),
    (['20261015','12'],pl.Int64),
    (['20261015','20261015135204'],pl.Int64),
    (['01234567','00123456'],pl.String),
    (['20261015','not a date'],pl.String),
])
def test_compact_dates_require_every_value_to_be_valid(tmp_path,values,dtype):
    path=tmp_path/'mixed.parquet';pl.DataFrame({'value':values}).write_parquet(path)
    normalize_file(path)
    assert pl.read_parquet(path).schema['value']==dtype


@pytest.mark.parametrize('remove',[True,False])
def test_typed_parquet_preserves_numeric_identifiers_and_literal_null(tmp_path,monkeypatch,remove):
    monkeypatch.setenv('DATA_VIZ_IMPORT_ROOT',str(tmp_path))
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    path=tmp_path/'typed.parquet'
    pl.DataFrame({'id':['123','456'],'text':['NULL','null']}).write_parquet(path)
    result=imports.ingest('typed',path,remove)
    assert all(not col['numeric'] and col['missing']==0 for col in result['columns'])

@pytest.mark.parametrize('values',[
    ['9223372036854775808','9223372036854775809'],
    ['-9223372036854775809','-9223372036854775810'],
    ['9007199254740992','9007199254740993','1.5'],
    ['-9007199254740992','-9007199254740993','-1.5'],
    ['1'+'0'*45,'2'+'0'*45],
])
def test_unsafe_float_inference_preserves_source_tokens(tmp_path,values):
    path=tmp_path/'exact.parquet'
    pl.DataFrame({'id':values+[None,' ']}).write_parquet(path)
    normalize_file(path)
    result=pl.read_parquet(path)
    assert result.schema['id']==pl.String
    assert result['id'].to_list()==values+[None,None]
    assert result['id'].n_unique()==len(values)+1


def test_csv_persists_distinct_overflow_keys(tmp_path,monkeypatch):
    from app import polars_engine
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    path=tmp_path/'keys.csv';path.write_text('key,measure\n9223372036854775808,1.5\n9223372036854775809,2.5\n')
    dataset=imports.ingest('keys.csv',path)
    frame=polars_engine.collect(polars_engine.source(dataset['id']))
    assert frame['key'].to_list()==['9223372036854775808','9223372036854775809']
    assert frame['measure'].dtype==pl.Float64


def test_wide_inference_gates_temporal_parsers_and_checks_every_value(monkeypatch):
    from app.features.datasets.inference import infer_plan
    from app import polars_engine as pe
    calls=[];original=pe.collect
    def collect(frame,*args,**kwargs):
        calls.append(frame.explain())
        return original(frame,*args,**kwargs)
    monkeypatch.setattr(pe,'collect',collect)
    values={f'number_{index}':['1',None,' ','2.5'] for index in range(96)}
    values['late_text']=['1',None,' ','unexpected']
    result=pe.collect(infer_plan(pl.DataFrame(values).lazy()))
    assert all(result.schema[f'number_{i}']==pl.Float64 for i in range(96))
    assert result.schema['late_text']==pl.String
    # Numeric/text-only columns do not build expensive date parsing expressions.
    assert all('str.strptime' not in plan for plan in calls)


@pytest.mark.parametrize('bounded',[True,False])
def test_wide_csv_batch_paths_keep_full_column_inference(tmp_path,monkeypatch,bounded):
    import csv
    from app import polars_engine as pe
    from app.features.datasets import inference

    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    monkeypatch.setattr(inference,'WIDE_CSV_MIN_COLUMNS',64)
    monkeypatch.setattr(inference,'WIDE_OUTPUT_BATCH_CELLS',70)
    if not bounded:
        monkeypatch.setattr(inference,'BOUNDED_CSV_MAX_CELLS',1)
    columns=[f'number_{i}' for i in range(64)]+['identifier','day','time','precise','late_text','empty']
    path=tmp_path/'wide.csv'
    with path.open('w',newline='') as output:
        writer=csv.writer(output)
        writer.writerow(columns)
        writer.writerows([
            [1]*64+['0007','20240229','2026-01-01T12:00:00+09:00','9223372036854775809','100',''],
            [2]*64+[' NULL ',' ',None,None,None,'null'],
            [3]*64+['0009','20261015','2026-10-15T12:00:00+09:00','1.5',' unexpected ',' '],
        ])
    dataset=imports.ingest(path.name,path,remove=True)
    frame=pe.collect(pe.source(dataset['id']))
    assert frame.columns==columns and frame.height==3
    assert frame['number_63'].dtype==pl.Int64
    assert frame['identifier'].to_list()==['0007',None,'0009']
    assert frame['day'].dtype==pl.Date and frame['day'].null_count()==1
    assert frame['time'].dtype==pl.Datetime('us','UTC') and frame['time'].null_count()==1
    assert frame['precise'].to_list()==['9223372036854775809',None,'1.5']
    assert frame['late_text'].to_list()==['100',None,' unexpected ']
    assert frame['empty'].dtype==pl.Null and frame['empty'].null_count()==3
    assert not path.exists() and not list((tmp_path/'files').glob('*.partial*'))


def test_wide_csv_failure_removes_partial_output(tmp_path,monkeypatch):
    from fastapi import HTTPException
    from app.features.datasets import inference

    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')
    monkeypatch.setattr(inference,'WIDE_CSV_MIN_COLUMNS',2)
    path=tmp_path/'wide.csv'
    path.write_text('a,b\n1,2\n')

    def fail_after_writing(_source,target):
        target.write_bytes(b'partial')
        raise ValueError('injected write failure')

    monkeypatch.setattr(inference,'_normalize_bounded_csv',fail_after_writing)
    with pytest.raises(HTTPException) as error:
        imports.ingest(path.name,path)
    assert error.value.status_code==422
    assert path.exists() and not list((tmp_path/'files').iterdir())
