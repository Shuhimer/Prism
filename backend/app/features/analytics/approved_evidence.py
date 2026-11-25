"""Method-specific existing aggregate evidence, never assignment/prediction tables."""
from decimal import Decimal, InvalidOperation
import json
from .diagnostic_contract import scalar

CLASSIFIERS = frozenset({'logistic_classification', 'random_forest_classification', 'gradient_boosting_classification'})
REGRESSORS = frozenset({'ridge', 'lasso', 'elasticnet', 'huber', 'quantile_regression', 'random_forest_regression',
                        'gradient_boosting_regression', 'svr', 'pls_regression'})
ARTIFACT_TABLES={
    'vif': {'Variance inflation factors (VIF)': {'predictor', 'vif', 'vif_status'}},
    'regression_compare': {'Shared holdout comparison': {'model', 'RMSE', 'MAE', 'R2', 'train_n', 'test_n'}},
    'kaplan_meier':{'Kaplan–Meier (up to 1,000 time points)':{'time','at_risk','events','censored','survival','greenwood_se'}},
    'cox_ph':{'Cox PH coefficients (standardized predictors)':{'feature','coefficient','hazard_ratio'}},
    'association_rules':{'Association rules (top 1,000 by lift)':{'antecedent','consequent','support','confidence','lift'}},
    'autoregression':{'Recursive forecast':{'step','order','prediction'}},
}
from .additional.catalog import METHODS as ADDITIONAL,CLASSIFIERS as ADDITIONAL_CLASSIFIERS
from .additional.evidence import TABLES as ADDITIONAL_TABLES
CLASSIFIERS |= ADDITIONAL_CLASSIFIERS
REGRESSORS |= frozenset(method for method,spec in ADDITIONAL.items() if spec['family']=='regression')
ARTIFACT_TABLES.update(ADDITIONAL_TABLES)
from .fundamental_tests.evidence import TABLES as FUNDAMENTAL_TABLES
ARTIFACT_TABLES.update(FUNDAMENTAL_TABLES)
SURVIVAL_FIELDS=frozenset({'source_rows','used_rows','excluded_rows','events','censored','full_time_points','displayed_curve_points',
    'omitted_curve_points','risk_table_rows','omitted_risk_time_points','censor_time_points','displayed_censor_time_points',
    'omitted_censor_time_points','displayed_censored_rows','omitted_censored_rows','display_thinned','time_coordinate_scale',
    'curve_rule','tie_rule','confidence_band','estimation_scope','event_definition','extrapolation','display_policy',
    'curve_population_points','baseline_included'})
DISTRIBUTION_FIELDS=frozenset({'feature','source_rows','eligible_rows','selected_rows','excluded_invalid_rows','unselected_eligible_rows',
    'displayed_points','display_mode','approximate','constant_or_singleton','cohort_scope','coordinate_type','projection_warning',
    'convention','source_sampling','selection_scope'})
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
        elif method in ARTIFACT_TABLES:allowed=ARTIFACT_TABLES[method].get(title)
        if allowed is None:continue
        columns = [name for name in table.get('columns', []) if name in allowed][:21]
        rows = table.get('rows', [])
        limit=100 if method=='autoregression' else 40
        projected={'title': title, 'columns': columns,
                   'rows': [{key: row.get(key) for key in columns if scalar(row.get(key))} for row in rows[:limit]]}
        if method in CLASSIFIERS and (len(json.dumps(projected,ensure_ascii=False))>12000 or 'actual' in labels):
            matrix=confusion_receipt(source)
            if matrix is not None:
                projected=indexed_confusion_table(matrix)
        tables.append(projected)
        accounting.append({'source_index': index, 'source_rows': len(rows), 'returned_rows': min(limit, len(rows)),
                           'omitted_rows': max(0, len(rows)-limit), 'column_limit': 21, 'row_limit': limit})
    return tables, {'source_tables': len(source.get('tables', [])), 'returned_tables': len(tables),
                    'omitted_tables': len(source.get('tables', []))-len(tables), 'tables': accounting}


def method_receipts(source):
    result={}
    if source.get('method') in {'ecdf','qq'} and isinstance(source.get('distribution_diagnostic'),dict):
        result['distribution_diagnostic']={key:value for key,value in source['distribution_diagnostic'].items() if key in DISTRIBUTION_FIELDS and scalar(value)}
    if source.get('method') in CLASSIFIERS and isinstance(source.get('classification'),dict):
        result['classification']={key:value for key,value in source['classification'].items() if key in {
            'class_count','positive_class','negative_class','probability_column','positive_class_source'} and scalar(value)}
    if source.get('method')=='kaplan_meier':
        if isinstance(source.get('survival'),dict):
            result['survival']={key:value for key,value in source['survival'].items() if key in SURVIVAL_FIELDS and scalar(value)}
        result['survival_terminal']=survival_terminal(source)
    if source.get('method')=='autoregression':
        h=(source.get('parameters') or {}).get('hyperparameters') or {}
        forecast=next((table for table in source.get('tables',[]) if table.get('title')=='Recursive forecast'),{})
        result['forecast']={'kind':'recursive_future','recorded_future_rows':len(forecast.get('rows',[])),
            **{key:h[key] for key in ('lags','horizon') if type(h.get(key)) is int},
            'evaluation_basis':'Chronological one-step holdout; this is not recursive-horizon validation.',
            'prediction_intervals':'not_computed','historical_prediction_rows_included':False}
    if source.get('method')=='association_rules':
        matched=next((metric.get('value') for metric in source.get('metrics',[]) if metric.get('label')=='Matching rules'),None)
        rule_table=next((table for table in source.get('tables',[]) if table.get('title')=='Association rules (top 1,000 by lift)'),{})
        result['rules']={'matching_rules':matched if scalar(matched) else None,'stored_rule_rows':len(rule_table.get('rows',[])),
                         'interpretation':'Support/confidence/lift are associations, not causal effects or calibrated probabilities.'}
    return result


def survival_terminal(source):
    """Read a verified retained endpoint; never reconstruct historical subjects."""
    import math
    receipt=source.get('survival') or {}
    table=next((table for table in source.get('tables',[]) if table.get('title')=='Kaplan–Meier (up to 1,000 time points)'),{})
    rows=table.get('rows') or []
    verified=(receipt.get('baseline_included') is True and
              'endpoint-preserving' in str(receipt.get('display_policy','')) and
              receipt.get('risk_table_rows')==len(rows))
    if not verified or not rows:
        return {'status':'unavailable','reason':'This stored artifact does not verify retention of the last observed follow-up time. No refit or source fetch was performed.'}
    row=rows[-1]
    if not all(isinstance(row.get(key),(int,float)) and not isinstance(row.get(key),bool) and math.isfinite(row[key])
               for key in ('time','survival','at_risk','events','censored')):
        return {'status':'unavailable','reason':'The stored terminal risk entry is unavailable or nonfinite.'}
    return {'status':'available','last_time':row['time'],'last_time_text':str(row['time']),
            'last_survival':row['survival'],'last_survival_text':str(row['survival']),
            'at_risk':row['at_risk'],'events':row['events'],'censored':row['censored'],
            'scope':'Last observed follow-up in the same stored selected-cohort estimate; no extrapolation.',
            'source':'Last retained aggregate risk-table entry; not an additional table row.',
            'risk_table_thinned':receipt.get('omitted_risk_time_points',0)>0,
            'full_time_points':receipt.get('full_time_points'),'stored_risk_time_points':len(rows)}


def distribution_scope_table(receipt):
    return {'title':'Descriptive distribution scope','columns':list(receipt),'rows':[receipt]}


def public_method_table(source,index):
    table=source['tables'][index]
    allowed=ARTIFACT_TABLES.get(source.get('method'),{}).get(table.get('title'))
    if allowed is None:return None
    limit=100 if source['method']=='autoregression' else 1000
    columns=[key for key in table.get('columns',[]) if key in allowed]
    return {'title':table['title'],'columns':columns,
            'rows':[{key:row.get(key) for key in columns if scalar(row.get(key))} for row in table.get('rows',[])[:limit]]}


def public_method_plot(source):
    plot=source.get('plot')
    if not isinstance(plot,dict):return None
    if source.get('method') not in {'kaplan_meier','autoregression'}:return plot
    result={key:value for key,value in plot.items() if key in {'kind','step','x_axis_type','y_axis_type','x_axis_scale',
        'x_label','y_label','value_min','value_max','time_coordinate_scale'} and scalar(value)}
    allowed={'x','value','label','group','time','time_text','at_risk','events','censored'} if source['method']=='kaplan_meier' else {'x','label','value'}
    result['data']=[{key:value for key,value in row.items() if key in allowed and scalar(value)}
                    for row in plot.get('data',[])[:5000] if isinstance(row,dict)]
    if source['method']=='kaplan_meier':
        result['censor_marks']=[{key:value for key,value in row.items() if key in {'x','y','time','time_text','count','at_risk','events'} and scalar(value)}
                                for row in plot.get('censor_marks',[])[:1000] if isinstance(row,dict)]
    return result


def public_confusion_plot(source):
    """Only the intentionally selected classifier count heatmap, no model state."""
    from fastapi import HTTPException
    plot=source.get('plot')
    if not isinstance(plot,dict):return None
    labels=plot.get('labels');cells=plot.get('data')
    if (plot.get('kind')!='heatmap' or not isinstance(labels,list) or not 1<=len(labels)<=20
        or not all(isinstance(label,str) for label in labels) or not isinstance(cells,list) or len(cells)>400):
        raise HTTPException(422,'This stored classifier plot is not an approved bounded count heatmap.')
    if not all(isinstance(cell,list) and len(cell)==3 and all(type(value) is int for value in cell)
        and 0<=cell[0]<len(labels) and 0<=cell[1]<len(labels) and cell[2]>=0 for cell in cells):
        raise HTTPException(422,'Stored classifier heatmap cells must be valid aggregate class counts.')
    result={key:value for key,value in plot.items() if key in {
        'kind','value_min','value_max','value_format','x_label','y_label'} and scalar(value)}
    result.update(labels=list(labels),data=[list(cell) for cell in cells])
    return result


def bound_method_tables(result):
    if result.get('method') not in ARTIFACT_TABLES:return result
    while len(json.dumps(result,ensure_ascii=False))>58000:
        table=max(result.get('tables',[]),key=lambda table:len(json.dumps(table,ensure_ascii=False)),default=None)
        if table is None or len(table['rows'])<=1:break
        table['rows']=table['rows'][:max(1,len(table['rows'])//2)]
    for table,receipt in zip(result.get('tables',[]),result.get('table_summary',{}).get('tables',[])):
        receipt.update(returned_rows=len(table['rows']),omitted_rows=max(0,receipt['source_rows']-len(table['rows'])))
    if result.get('method')=='association_rules' and type(result.get('rules',{}).get('matching_rules')) is int:
        shown=sum(len(table['rows']) for table in result.get('tables',[]))
        result['rules'].update(returned_rule_rows=shown,omitted_matching_rules=max(0,result['rules']['matching_rules']-shown))
    return result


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


def indexed_confusion_table(matrix):
    return {'title':'Confusion matrix (class indices; labels in class_labels or confusion_matrix.classes)',
        'columns':['actual_class_index',*(f'predicted_{i}' for i in range(len(matrix['counts'])))],
        'rows':[{'actual_class_index':i,**{f'predicted_{j}':count for j,count in enumerate(row)}}
                for i,row in enumerate(matrix['counts'])]}


def unavailable_class_label(index,label):
    return {'class_index':index,'status':'unavailable_label_budget','character_count':len(label),
        'reason':'The exact label cannot fit this bounded Agent response; no truncated label is supplied.',
        'recovery':'View the exact label in the same authorized stored classification artifact through the application or analysis-run API. No refit is needed.'}


def bound_diagnostic_class_labels(result,source):
    """Keep role identity and diagnostic metrics when label text exhausts the wire."""
    labels=(source.get('plot') or {}).get('labels',[])[:20]
    receipt=result.get('diagnostic_receipt') or {}
    roles=[key for key in ('positive_class','negative_class') if isinstance(receipt.get(key),str) and receipt[key] in labels]
    while len(json.dumps(result,ensure_ascii=False))>58000 and roles:
        role=max(roles,key=lambda key:len(receipt[key]));roles.remove(role)
        label=receipt.pop(role);index=labels.index(label)
        receipt[f'{role}_index']=index
        receipt[f'{role}_label_status']='unavailable_label_budget'
        receipt[f'{role}_character_count']=len(label)
        result.setdefault('unavailable_class_labels',[]).append(unavailable_class_label(index,label))
    return result


def bound_preflight_class_labels(value):
    """Agent-only discovery projection; public/UI preflight keeps exact labels."""
    if not isinstance(value.get('class_levels'),list) or len(json.dumps(value,ensure_ascii=False))<=58000:return value
    levels=[dict(row) for row in value['class_levels']]
    result={**value,'class_levels':levels}
    while len(json.dumps(result,ensure_ascii=False))>58000:
        candidates=[(index,row['label']) for index,row in enumerate(levels) if isinstance(row.get('label'),str)]
        if not candidates:break
        index,label=max(candidates,key=lambda item:len(item[1]))
        unavailable=unavailable_class_label(index,label)
        unavailable['recovery']='View the exact class label in the same authorized dataset through the application or dataset API. Validation did not fit a model.'
        levels[index]={**{key:item for key,item in levels[index].items() if key!='label'},**unavailable}
        for role in ('positive_class','negative_class'):
            if result.get(role)==label:
                result.pop(role)
                result[f'{role}_index']=index
                result[f'{role}_label_status']='unavailable_label_budget'
                result[f'{role}_character_count']=len(label)
    for index,row in enumerate(levels):row['class_index']=index
    unavailable=sum('label' not in row for row in levels)
    result['class_label_summary']={'mode':'preflight_indexed','class_count':value.get('class_count',len(levels)),
        'returned_classes':len(levels),'returned_exact_labels':len(levels)-unavailable,'unavailable_labels':unavailable,
        'labels_truncated':False,'scope':'Same validated eligible cohort and class order; unavailable text does not change class counts or event orientation.'}
    return result


def class_label_page(result,source,*,offset=0,limit=20):
    """Page exact fitted class labels; keep the complete aggregate count matrix."""
    from fastapi import HTTPException
    matrix=confusion_receipt(source)
    if matrix is None:
        if offset or limit!=20:raise HTTPException(422,'This saved result has no approved class-label dictionary.')
        return result
    labels=matrix['classes'];total=len(labels)
    if offset>total:raise HTTPException(422,'Class offset exceeds this authorized saved class dictionary.')
    summary={'class_count':total,'offset':offset,'requested_limit':limit,'returned_classes':total,
        'returned_exact_labels':total,'unavailable_labels':0,
        'omitted_classes':0,'omitted_before':0,'omitted_after':0,'next_offset':None,
        'mode':'complete','labels_truncated':False,'scope':'Exact stored fitted-class order; no refit or source fetch.'}
    result['class_label_summary']=summary
    if offset==0 and limit==20 and len(json.dumps(result,ensure_ascii=False))<=58000:return result
    result['confusion_matrix']={key:value for key,value in matrix.items() if key!='classes'}
    result['confusion_matrix'].update(class_count=total,row_axis='actual_class_index',column_axis='predicted_class_index',
        label_mapping='class_labels contains the requested exact indexed label page; counts retain all global class indices.')
    result['tables']=[table for table in result.get('tables',[]) if not table.get('title','').startswith('Confusion matrix')]
    result['tables'].append(indexed_confusion_table(matrix))
    classification=result.get('classification')
    if isinstance(classification,dict):
        for key in ('positive_class','negative_class'):
            label=classification.pop(key,None)
            if label in labels:classification[f'{key}_index']=labels.index(label)
    return indexed_class_label_page(result,labels,offset=offset,limit=limit)


def indexed_class_label_page(result,labels,*,offset=0,limit=20):
    """Shared exact/unavailable dictionary pages for approved classifier artifacts."""
    from fastapi import HTTPException
    total=len(labels)
    if offset>total:raise HTTPException(422,'Class offset exceeds this authorized saved class dictionary.')
    summary={'class_count':total,'offset':offset,'requested_limit':limit,'returned_classes':0,
        'returned_exact_labels':0,'unavailable_labels':0,'omitted_classes':total,'omitted_before':offset,
        'omitted_after':total-offset,'next_offset':None,'mode':'indexed_page','labels_truncated':False,
        'scope':'Exact stored fitted-class order; no refit or source fetch.'}
    result['class_label_summary']=summary
    page=[{'class_index':index,'label':labels[index]} for index in range(offset,min(total,offset+limit))]
    result['class_labels']=page
    while len(json.dumps(result,ensure_ascii=False))>58000 and len(page)>1:
        del page[max(1,len(page)//2):]
    if page and len(json.dumps(result,ensure_ascii=False))>58000:
        page[0]=unavailable_class_label(page[0]['class_index'],page[0]['label'])
    count=len(page)
    summary.update(mode='indexed_page',returned_classes=count,omitted_classes=total-count,
        returned_exact_labels=sum('label' in row for row in page),unavailable_labels=sum('label' not in row for row in page),
        omitted_before=offset,omitted_after=total-offset-count,
        next_offset=offset+count if count and offset+count<total else None)
    return result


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
