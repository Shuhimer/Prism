"""Excel roundtrips preserve source values or reject unsupported sheet bounds."""
from datetime import datetime,timezone,timedelta
from decimal import Decimal
from io import BytesIO
import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from app import imports,storage
from ..support.database_files import client


@pytest.fixture(params=['polars','duckdb'])
def engine_name(request,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',request.param)
    return request.param


def dataset(tmp_path,columns):
    path=tmp_path/'original.parquet';pq.write_table(pa.table(columns),path)
    return imports.ingest(path.name,path,True)['id']


def workbook(client,identifier):
    response=client.get(f'/api/datasets/{identifier}/export?format=xlsx')
    assert response.status_code==200,response.text
    return openpyxl.load_workbook(BytesIO(response.content),data_only=False).active


def test_precision_and_formula_strings_roundtrip(client,tmp_path,engine_name):
    identifier=dataset(tmp_path,{
        'large_id':pa.array([9007199254740993,-9007199254740993],type=pa.int64()),
        'precise':pa.array([Decimal('0.10000000000000000001'),Decimal('123456789012345678.90')],type=pa.decimal128(38,20)),
        'normal':[12,23],'flag':[True,False],'formula':['=1+1','@SUM(A1:A2)']})
    sheet=workbook(client,identifier)
    assert sheet['A2'].value=='9007199254740993' and sheet['A3'].value=='-9007199254740993'
    assert sheet['A2'].data_type=='s'
    assert sheet['B2'].value=='0.10000000000000000001'
    assert Decimal(sheet['B3'].value)==Decimal('123456789012345678.90')
    assert sheet['C2'].value==12 and sheet['C2'].data_type=='n'
    assert sheet['D2'].value is True
    assert sheet['E2'].value=='=1+1' and sheet['E2'].data_type=='s'
    assert sheet['E3'].value=='@SUM(A1:A2)' and sheet['E3'].data_type=='s'
    assert not list((storage.catalog_path().parent/'exports').iterdir())


def test_zoned_timestamp_is_iso_text_and_naive_timestamp_remains_excel_datetime(client,tmp_path,engine_name):
    aware=datetime(2026,11,8,13,52,4,tzinfo=timezone(timedelta(hours=9)))
    naive=datetime(2026,11,8,13,52,4)
    identifier=dataset(tmp_path,{'zoned':pa.array([aware],type=pa.timestamp('us',tz='Asia/Seoul')),'naive':[naive]})
    sheet=workbook(client,identifier)
    assert isinstance(sheet['A2'].value,str) and datetime.fromisoformat(sheet['A2'].value)==aware
    assert sheet['A2'].data_type=='s' and sheet['B2'].value==naive


@pytest.mark.parametrize('length',[32767,32768])
def test_text_length_never_silently_truncates(client,tmp_path,engine_name,length):
    original='x'*length;identifier=dataset(tmp_path,{'text':[original]})
    response=client.get(f'/api/datasets/{identifier}/export?format=xlsx')
    if length==32767:
        assert response.status_code==200,response.text
        assert openpyxl.load_workbook(BytesIO(response.content)).active['A2'].value==original
    else:
        assert response.status_code==422,response.text
        assert '32,767' in response.json()['detail']
    assert not list((storage.catalog_path().parent/'exports').iterdir())


def test_sheet_width_rejected_before_export_reads_rows(client,tmp_path,engine_name,monkeypatch):
    identifier=dataset(tmp_path,{'value':[1]});original=storage.get
    def wide(key):
        profile=original(key)
        if key==identifier:profile={**profile,'columns':[{'name':f'c{i}','dtype':'BIGINT'} for i in range(16385)]}
        return profile
    monkeypatch.setattr(storage,'get',wide)
    response=client.get(f'/api/datasets/{identifier}/export?format=xlsx')
    assert response.status_code==422,response.text
    assert '16,384' in response.json()['detail']
    # The wide source itself is metadata-only; no 16k-column ingestion is claimed.
    assert not (storage.catalog_path().parent/'exports').exists()


def test_unsupported_xml_text_is_actionable_and_cleans_writer_files(client,tmp_path,engine_name,monkeypatch):
    from pathlib import Path
    import openpyxl.worksheet._writer as writer
    created=[];original=writer.create_temporary_file
    def tracked(*args,**kwargs):
        path=original(*args,**kwargs);created.append(Path(path));return path
    monkeypatch.setattr(writer,'create_temporary_file',tracked)
    identifier=dataset(tmp_path,{'text':['prefix\x00suffix']})
    response=client.get(f'/api/datasets/{identifier}/export?format=xlsx')
    assert response.status_code==422 and 'control characters' in response.json()['detail']
    assert 'prefix' not in response.json()['detail']
    assert created and all(not path.exists() for path in created)
    assert not list((storage.catalog_path().parent/'exports').iterdir())


def test_long_header_is_rejected_without_truncation(tmp_path):
    from fastapi import HTTPException
    from app.features.exports.xlsx import write
    with pytest.raises(HTTPException) as error:write(tmp_path/'unused.xlsx',['h'*32768],iter([[1]]))
    assert error.value.status_code==422 and '32,767' in error.value.detail


def test_excel_shape_limits_include_header_and_accept_exact_column_bound():
    from fastapi import HTTPException
    from app.features.exports.xlsx import validate,MAX_COLUMNS,MAX_DATA_ROWS
    validate({'rows':MAX_DATA_ROWS,'columns':[{}]*MAX_COLUMNS})
    with pytest.raises(HTTPException) as error:validate({'rows':MAX_DATA_ROWS+1,'columns':[{}]})
    assert error.value.status_code==422 and '1,048,576' in error.value.detail


def test_sub_millisecond_naive_timestamp_preserves_source_precision(client,tmp_path,engine_name):
    original=datetime(2026,11,8,13,52,4,123456)
    identifier=dataset(tmp_path,{'precise_time':[original]})
    cell=workbook(client,identifier)['A2']
    assert isinstance(cell.value,str) and datetime.fromisoformat(cell.value)==original
    assert cell.data_type=='s'
