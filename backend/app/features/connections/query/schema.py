"""Declared result types, with inference only where a driver supplies no type.

SQLite does not expose result types: simple column projections use table metadata.
Expressions and complex SQLite scopes deliberately retain the inference fallback.
"""
import re
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
import pyarrow as pa
from sqlglot import exp


# The driver returns naive datetimes for zoned timestamps and SQLAlchemy reads
# character LOBs as text, so these declarations match the fetched values.
ORACLE_TYPES = {
    **dict.fromkeys(['DB_TYPE_NVARCHAR', 'DB_TYPE_NCHAR', 'DB_TYPE_CLOB', 'DB_TYPE_NCLOB',
                     'DB_TYPE_LONG', 'DB_TYPE_LONG_NVARCHAR'], pa.string()),
    **dict.fromkeys(['DB_TYPE_TIMESTAMP_TZ', 'DB_TYPE_TIMESTAMP_LTZ'], pa.timestamp('us')),
}


def named_type(value, precision=None, scale=None):
    name=str(value).upper().strip()
    decimal=re.match(r'(?:DECIMAL|NUMERIC|NUMBER)\s*\((\d+)\s*,\s*(\d+)\)',name)
    if decimal: precision,scale=map(int,decimal.groups())
    if decimal or name in {'DECIMAL','NUMERIC','NUMBER','DB_TYPE_NUMBER'}:
        if precision and 0<int(precision)<=76 and scale is not None and int(scale)>=0:
            return (pa.decimal128 if int(precision)<=38 else pa.decimal256)(int(precision),int(scale))
        return None
    if name in {'BOOLEAN','BOOL','DB_TYPE_BOOLEAN'}: return pa.bool_()
    if name in {'TINYINT','SMALLINT','INTEGER','INT','BIGINT','HUGEINT','UTINYINT','USMALLINT','UINTEGER','UBIGINT'}:
        return pa.uint64() if name.startswith('U') else pa.int64() if name!='HUGEINT' else pa.decimal128(38,0)
    if name in {'REAL','FLOAT','DOUBLE','DOUBLE PRECISION','DB_TYPE_BINARY_FLOAT','DB_TYPE_BINARY_DOUBLE'}: return pa.float64()
    if name=='DATE': return pa.date32()
    if name.startswith('TIMESTAMP') or name in {'DATETIME','DB_TYPE_TIMESTAMP','DB_TYPE_DATE'}:
        return pa.timestamp('us',tz='UTC' if 'TIME ZONE' in name or name.endswith('TZ') else None)
    if re.match(r'^(?:VARCHAR|CHAR|TEXT|STRING|UUID|NVARCHAR|NCHAR|DB_TYPE_VARCHAR|DB_TYPE_CHAR)(?:\b|\()',name): return pa.string()
    return None


def sqlite_types(conn,tree,names):
    from sqlalchemy import inspect
    # Resolving aliases through CTEs/subqueries requires expression type analysis.
    if not isinstance(tree,exp.Select) or tree.args.get('with_') or any(tree.find_all(exp.Subquery)): return {}
    tables=list(tree.find_all(exp.Table));columns={}
    for table in tables:
        columns[table.alias_or_name]=inspect(conn).get_columns(table.name,schema=table.db or None)
    def safe_type(value):
        dtype=named_type(value)
        # SQLite raw text queries return temporal strings and NUMERIC floats.
        # Declaring dates/decimals here would invent conversions or precision.
        return dtype if dtype is not None and (pa.types.is_integer(dtype) or pa.types.is_floating(dtype) or pa.types.is_string(dtype)) else None
    selected=[]
    for projection in tree.expressions:
        value=projection.this if isinstance(projection,exp.Alias) else projection
        if isinstance(value,exp.Star) or isinstance(value,exp.Column) and value.is_star:
            sources=[value.table] if isinstance(value,exp.Column) and value.table else list(columns)
            for source in sources:
                selected.extend(safe_type(c['type']) for c in columns.get(source,[]))
        elif isinstance(value,exp.Column):
            matches=[c for alias,items in columns.items() if not value.table or alias==value.table for c in items if c['name']==value.name]
            selected.append(safe_type(matches[0]['type']) if len(matches)==1 else None)
        else: selected.append(None)
    return dict(zip(names,selected)) if len(selected)==len(names) else {}


def result_types(conn,result,kind,tree):
    names=list(result.keys())
    if kind=='sqlite': return sqlite_types(conn,tree,names)
    description=getattr(result.cursor,'description',None) or []
    types={}
    pg={16:pa.bool_(),20:pa.int64(),21:pa.int16(),23:pa.int32(),700:pa.float32(),701:pa.float64(),1082:pa.date32(),1114:pa.timestamp('us'),1184:pa.timestamp('us',tz='UTC'),25:pa.string(),1042:pa.string(),1043:pa.string(),2950:pa.string()}
    python_types={str:pa.string(),int:pa.int64(),float:pa.float64(),bool:pa.bool_(),date:pa.date32(),datetime:pa.timestamp('us')}
    for name,col in zip(names,description):
        code=col[1];precision=col[4];scale=col[5]
        if kind == 'oracle':
            # python-oracledb exposes DbType objects whose repr wraps the type name.
            type_name = getattr(code, 'name', code)
            typ = ORACLE_TYPES.get(type_name) or named_type(type_name, precision, scale)
        elif kind=='postgres': typ=named_type('NUMERIC',precision,scale) if code==1700 else pg.get(code)
        elif kind in {'mysql','mariadb'}:
            typ=named_type('DECIMAL',precision,scale) if code in {0,246} else {4:pa.float32(),5:pa.float64(),10:pa.date32(),7:pa.timestamp('us'),12:pa.timestamp('us'),15:pa.string(),253:pa.string(),254:pa.string()}.get(code)
        else: typ=python_types.get(code) if isinstance(code,type) else named_type(code,precision,scale)
        if code is Decimal: typ=named_type('DECIMAL',precision,scale)
        types[name]=typ
    return types


def array(values,dtype):
    if dtype is not None and pa.types.is_string(dtype):
        values=[str(v) if isinstance(v,UUID) else v for v in values]
    return pa.array(values,type=dtype)
