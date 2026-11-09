"""Method-specific existing aggregate evidence, never assignment/prediction tables."""
from decimal import Decimal, InvalidOperation
import json
from .diagnostic_contract import scalar

CLASSIFIERS = frozenset({'logistic_classification', 'random_forest_classification', 'gradient_boosting_classification'})
REGRESSORS = frozenset({'ridge', 'lasso', 'elasticnet', 'huber', 'quantile_regression', 'random_forest_regression',
                        'gradient_boosting_regression', 'svr', 'pls_regression'})
MEAN_FIELDS = frozenset({'test_status', 'interval_status', 'confidence_level', 'coverage', 'estimand', 'direction',
    'n_first', 'n_second', 'null_mean', 'assumptions','first_group','second_group','first_feature','second_feature','feature'}) | frozenset(
    key + suffix for key in ('estimate', 'standard_error', 'df', 'statistic', 'p_value', 'ci_lower', 'ci_upper')
    for suffix in ('', '_status', '_text'))
HOTELLING_FIELDS = frozenset({'n', 'p', 'rank', 'condition_number', 'condition_status', 'test_status', 'null_source',
    'coordinate_type', 'assumptions', 'numeric_policy'}) | frozenset(
    key + suffix for key in ('statistic', 'f_statistic', 'df1', 'df2', 'p_value') for suffix in ('', '_status', '_text'))
HOTELLING_ROW_FIELDS = frozenset({'feature', 'reference_mean', 'reference_mean_text', 'mean', 'mean_status', 'mean_text',
                                 'difference', 'difference_status', 'difference_text'})


def _text(key, value):
    if key.endswith('_text') and isinstance(value, str) and len(value) > 150:
        try:return format(Decimal(value), '.30g')
        except InvalidOperation:return value[:150]
    return value


def mean_receipt(value):
    if not isinstance(value, dict):return None
    result = {key: _text(key, item) for key, item in value.items() if key in MEAN_FIELDS and scalar(item)}
    if any(isinstance(item, str) and len(item) > 150 for key, item in value.items() if key.endswith('_text')):
        result['display_text_policy'] = 'Long numeric text is shown to 30 significant decimal digits; numeric status is unchanged.'
    return result


def hotelling_receipt(value, *, include_features=False):
    if not isinstance(value, dict):return None
    result = {key: _text(key, item) for key, item in value.items() if key in HOTELLING_FIELDS and scalar(item)}
    if include_features and isinstance(value.get('features'), list):
        result['features'] = [{key: _text(key, item) for key, item in row.items() if key in HOTELLING_ROW_FIELDS and scalar(item)}
                              for row in value['features'][:30] if isinstance(row, dict)]
    return result


def existing_tables(source):
    method = source.get('method')
    tables, accounting = [], []
    for index, table in enumerate(source.get('tables', [])):
        title = table.get('title')
        allowed = None
        if method in CLASSIFIERS and title == 'Confusion matrix (actual rows, predicted columns)':
            labels = [label for label in (source.get('plot') or {}).get('labels', [])[:20] if isinstance(label, str)]
            actual_column=(table.get('columns') or ['actual'])[0]
            allowed = {actual_column, *labels}
        elif method == 'pca' and title == '성분 가중치':allowed = {'feature', *(f'PC{i}' for i in range(1, 11))}
        elif method in REGRESSORS and title == '표준화 변수 공간의 계수':allowed = {'feature', 'coefficient'}
        elif method in REGRESSORS and title == '불순도 기반 중요도 (편향 가능)':allowed = {'feature', 'importance'}
        if allowed is None:continue
        columns = [name for name in table.get('columns', []) if name in allowed][:21]
        rows = table.get('rows', [])
        projected={'title': title, 'columns': columns,
                   'rows': [{key: row.get(key) for key in columns if scalar(row.get(key))} for row in rows[:40]]}
        if method in CLASSIFIERS and (len(json.dumps(projected,ensure_ascii=False))>12000 or 'actual' in labels):
            matrix=confusion_receipt(source)
            if matrix is not None:
                projected={'title':'Confusion matrix (class indices; labels in confusion_matrix.classes)',
                    'columns':['actual_class_index',*(f'predicted_{i}' for i in range(len(matrix['classes'])))],
                    'rows':[{'actual_class_index':i,**{f'predicted_{j}':count for j,count in enumerate(row)}}
                            for i,row in enumerate(matrix['counts'])]}
        tables.append(projected)
        accounting.append({'source_index': index, 'source_rows': len(rows), 'returned_rows': min(40, len(rows)),
                           'omitted_rows': max(0, len(rows)-40), 'column_limit': 21, 'row_limit': 40})
    return tables, {'source_tables': len(source.get('tables', [])), 'returned_tables': len(tables),
                    'omitted_tables': len(source.get('tables', []))-len(tables), 'tables': accounting}


def confusion_receipt(source):
    if source.get('method') not in CLASSIFIERS:return None
    classes=[label for label in (source.get('plot') or {}).get('labels',[])[:20] if isinstance(label,str)]
    table=next((table for table in source.get('tables',[]) if table.get('title')=='Confusion matrix (actual rows, predicted columns)'),None)
    if not classes or table is None:return None
    actual_column=(table.get('columns') or ['actual'])[0]
    observed={row.get(actual_column):row for row in table.get('rows',[]) if isinstance(row.get(actual_column),str)}
    counts=[[value if type(value) is int and value>=0 else None
             for label in classes for value in [observed.get(actual,{}).get(label)]] for actual in classes]
    # The recorded heatmap also supports old snapshots whose class 'actual'
    # overwrote the old table's row-label key. Its cells are already aggregates.
    for cell in (source.get('plot') or {}).get('data',[])[:400]:
        if isinstance(cell,list) and len(cell)==3:
            column,row,count=cell
            if type(column) is int and type(row) is int and type(count) is int and 0<=row<len(classes) and 0<=column<len(classes) and count>=0:
                counts[row][column]=count
    return {'classes':classes,'counts':counts,'row_axis':'actual','column_axis':'predicted',
            'evaluated_rows':sum(value for row in counts for value in row if value is not None),
            'missing_cells':sum(value is None for row in counts for value in row)}


def inference_columns(entries):
    result = []
    for index, entry in enumerate(entries[:30]):
        child = entry.get('result') or {}
        item = {'column_index': index, 'column': entry.get('column'), 'status': entry.get('status'),
                'error': str(entry['error'])[:500] if entry.get('error') else None}
        receipt = mean_receipt(child.get('mean_inference'))
        if receipt is not None:item['mean_inference'] = receipt
        result.append(item)
    return result


def mean_tables(source, receipt):
    tables = [{'title': 'Mean inference', 'columns': list(receipt), 'rows': [receipt]}]
    for table in source.get('tables', []):
        if table.get('title') != '집단별 요약':continue
        columns = [name for name in table.get('columns', []) if name in {'group','count','mean','std'}]
        tables.append({'title':table['title'],'columns':columns,
                       'rows':[{key:row.get(key) for key in columns if scalar(row.get(key))} for row in table.get('rows',[])[:20]]})
    return tables


def inference_table(table):
    title=table.get('title','')
    if title.endswith('Mean inference'):allowed=MEAN_FIELDS
    elif title in {'Hotelling named reference','Hotelling reference and differences'}:allowed=HOTELLING_ROW_FIELDS
    elif title=='집단별 요약':allowed={'group','count','mean','std'}
    elif title=='사용 변수 요약':allowed={'feature','count','mean','std','min','25%','50%','75%','max'}
    elif title=='Per-column results':allowed=MEAN_FIELDS | {'column','status','used_rows','dropped_rows','selected_rows',
        'selection_method','Mean effect','Standard error','df','t','p-value','p-value (Holm)','CI lower','CI upper','error'}
    elif title.startswith('Mean difference:'):allowed={'first_group','second_group','difference','ci_lower','ci_upper','degrees_of_freedom'}
    else:return None
    columns=[key for key in table.get('columns',[]) if key in allowed]
    return {'title':title,'columns':columns,'rows':[
        {key:_text(key,row.get(key)) for key in columns if scalar(row.get(key))} for row in table.get('rows',[])[:30]]}
