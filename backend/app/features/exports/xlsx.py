"""Bounded Excel streaming with explicit, lossless scalar conversion."""
from datetime import datetime,time
from decimal import Decimal
from fastapi import HTTPException

MAX_COLUMNS=16384
MAX_DATA_ROWS=1048575
MAX_TEXT=32767
COLUMN_ERROR='Excel supports at most 16,384 columns. Choose CSV or Parquet.'
ROW_ERROR='Excel 한 시트는 헤더를 포함해 1,048,576행까지입니다. Parquet 또는 CSV로 내보내 주세요.'
TEXT_ERROR='Excel cells support at most 32,767 characters. Choose CSV or Parquet.'
CHARACTER_ERROR='Excel cannot represent control characters in cell text. Choose CSV or Parquet.'


def validate(profile):
    if profile['rows']>MAX_DATA_ROWS:raise HTTPException(422,ROW_ERROR)
    if len(profile['columns'])>MAX_COLUMNS:raise HTTPException(422,COLUMN_ERROR)


def cell_value(value):
    # Excel numbers preserve only 15 decimal digits. Decimal text also retains scale.
    if isinstance(value,Decimal) or isinstance(value,int) and len(str(abs(value)))>15:
        value=str(value)
    elif isinstance(value,(datetime,time)) and (value.microsecond%1000 or value.tzinfo is not None and value.utcoffset() is not None):
        # Native Excel datetimes round to milliseconds on readback.
        value=value.isoformat()
    if isinstance(value,str) and len(value)>MAX_TEXT:raise HTTPException(422,TEXT_ERROR)
    return value


def write(path,columns,records):
    import openpyxl
    from openpyxl.utils.exceptions import IllegalCharacterError
    if len(columns)>MAX_COLUMNS:raise HTTPException(422,COLUMN_ERROR)
    workbook=openpyxl.Workbook(write_only=True);sheet=workbook.create_sheet('Data')
    def cells(values):
        result=[]
        for raw in values:
            value=cell_value(raw)
            try:cell=openpyxl.cell.WriteOnlyCell(sheet,value=value)
            except IllegalCharacterError as exc:raise HTTPException(422,CHARACTER_ERROR) from exc
            if isinstance(value,str):cell.data_type='s'  # Never execute formula-like text.
            result.append(cell)
        return result
    try:
        sheet.append(cells(columns))
        for count,row in enumerate(records,1):
            if count>MAX_DATA_ROWS:raise HTTPException(422,ROW_ERROR)
            sheet.append(cells(row))
        workbook.save(path)
    except BaseException:
        # Finish the streaming XML generator and remove openpyxl's temporary sheet.
        # The caller removes the incomplete destination on every failure.
        try:
            if not sheet.closed:sheet.close()
            if sheet._writer:sheet._writer.cleanup()
        except Exception:pass
        raise
    finally:workbook.close()
