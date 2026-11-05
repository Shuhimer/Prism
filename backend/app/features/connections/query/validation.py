"""Read-only SQL AST and administrator table boundary checks."""
import re
import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope
from fastapi import HTTPException
from .spec import QuerySpec, resolve

DIALECTS={'postgres':'postgres','mariadb':'mysql','sqlserver':'tsql','jdbc':None}
# Explicit built-in vocabulary excludes external I/O, UDFs and side-effect functions.
FUNCTIONS=set('COUNT SUM AVG MIN MAX ABS ROUND CEIL CEILING FLOOR SQRT POWER POW MOD COALESCE NULLIF IF IFNULL NVL CAST TRY_CAST EXTRACT DATE DATE_ADD DATE_SUB DATE_DIFF DATEDIFF DATE_TRUNC TIMESTAMP_TRUNC TIMESTAMPDIFF TIME_TO_STR STR_TO_TIME TO_CHAR TO_DATE TO_TIMESTAMP STRFTIME YEAR MONTH DAY HOUR MINUTE SECOND UPPER LOWER TRIM LTRIM RTRIM LENGTH CHAR_LENGTH CONCAT CONCAT_WS SUBSTRING SUBSTR REPLACE SPLIT_PART ROW_NUMBER RANK DENSE_RANK LAG LEAD FIRST_VALUE LAST_VALUE NTH_VALUE NTILE PERCENT_RANK CUME_DIST STDDEV STDDEV_POP STDDEV_SAMP VARIANCE VAR_POP VAR_SAMP MEDIAN PERCENTILE_CONT PERCENTILE_DISC CURRENT_DATE CURRENT_TIMESTAMP AND OR NOT CASE IF GREATEST LEAST SAFE_DIVIDE'.split())

def validate(spec:QuerySpec,entry):
    dialect=DIALECTS.get(entry['kind'],entry['kind'])
    try:
        statements=sqlglot.parse(spec.sql,read=dialect)
        if len(statements)!=1 or not isinstance(statements[0],(exp.Select,exp.Union,exp.Intersect,exp.Except)): raise ValueError()
        tree=statements[0]
        for node in tree.walk():
            if isinstance(node,(exp.DDL,exp.DML,exp.Command,exp.Into,exp.Lock,exp.Parameter)): raise ValueError()
            if isinstance(node,exp.Dot) and node.find(exp.Func): raise ValueError()
            if isinstance(node,exp.Func):
                name=node.name.upper() if isinstance(node,exp.Anonymous) else node.sql_name()
                if name not in FUNCTIONS: raise HTTPException(422,f'SQL function {name} is not available for dataset queries.')
        allowed=set(entry.get('tables',[]));seen=False
        for scope in traverse_scope(tree):
            for _,source in scope.sources.items():
                if not isinstance(source,exp.Table): continue
                if not isinstance(source.this,exp.Identifier) or source.catalog: raise ValueError()
                full=f'{source.db}.{source.name}' if source.db else source.name
                if full not in allowed: raise HTTPException(403,f'SQL table {full} is not allowed. Use its registered schema.table name.')
                seen=True
        if not seen: raise HTTPException(422,'Select from at least one registered table.')
        names={p.name for p in tree.find_all(exp.Placeholder)}
        if any(not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,63}',n) for n in names): raise ValueError()
        if names!=set(spec.parameters): raise HTTPException(422,'SQL placeholders and parameter settings must match exactly: '+', '.join(':'+n for n in sorted(names)))
        resolve(spec)
        return tree,dialect
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422,'Use one read-only SELECT, registered schema.table names and :named parameters.') from exc
