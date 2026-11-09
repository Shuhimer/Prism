"""Strict saved diagnostic selection and explicit artifact/aggregate projections."""
from typing import Literal, get_args
import math
import json
from decimal import Decimal, InvalidOperation
from fastapi import HTTPException
from .evaluation import public_evaluation

DiagnosticKey = Literal['reliability', 'precision_recall', 'roc', 'residual_vs_fitted', 'residual_distribution', 'residual_qq']
DIAGNOSTIC_KEYS = frozenset(get_args(DiagnosticKey))
CLASSIFIERS=frozenset({'logistic_classification','random_forest_classification','gradient_boosting_classification'})
REGRESSORS=frozenset({'regression','regression_compare','ridge','lasso','elasticnet','huber','quantile_regression',
    'random_forest_regression','gradient_boosting_regression','svr','pls_regression'})


def method_keys(method):
    return frozenset({'reliability','precision_recall','roc'}) if method in CLASSIFIERS else (
        frozenset({'residual_vs_fitted','residual_distribution','residual_qq'}) if method in REGRESSORS else frozenset())


def widget_diagnostic_key(widget):
    if any(key in widget for key in ('diagnostic_key','plot_variant','plotVariant')):
        raise HTTPException(422,'Saved widgets use diagnosticKey; alternate diagnostic selector fields are unsupported.')
    return widget.get('diagnosticKey')
RECEIPT_FIELDS = frozenset({'evaluation_rows', 'valid_rows', 'excluded_rows', 'displayed_rows', 'displayed_points',
    'source_filtering', 'point_selection', 'same_evaluation', 'evaluation_id', 'positive_class', 'negative_class',
    'class_count', 'positive_rows', 'negative_rows', 'prevalence', 'probability_column', 'reference', 'bins',
    'bin_rule', 'sparse_bins', 'empty_bins', 'full_curve_points', 'display_thinned', 'threshold_rule',
    'average_precision_rule', 'baseline', 'residual_definition', 'display_policy', 'fitted_coordinate_scale',
    'residual_coordinate_scale', 'numeric_policy', 'plotting_positions', 'reference_line', 'statistics_scope',
    'coordinate_limited_rows','positive_class_source'})
TABLE_COLUMNS = {
    'Reliability bins': {'bin', 'lower', 'upper', 'upper_inclusive', 'count', 'mean_probability', 'observed_fraction', 'status'},
    'Precision-recall curve': {'recall', 'precision'},
    'ROC curve': {'false_positive_rate', 'true_positive_rate'},
    'Residual summary': {'statistic', 'value', 'value_text', 'value_status'},
    'Prediction-bin residual summary': {'bin', 'lower_text', 'upper_text', 'count', 'mean_residual', 'mean_residual_text',
        'mean_residual_status', 'mae', 'mae_text', 'mae_status', 'rmse', 'rmse_text', 'rmse_status'},
    'Residual histogram': {'bin', 'lower_text', 'upper_text', 'count', 'fraction', 'upper_inclusive'},
    'Residual quantiles': {'probability', 'rank', 'theoretical_quantile', 'residual', 'residual_text', 'residual_status', 'value', 'value_text', 'value_status'},
}
PLOT_FIELDS = frozenset({'kind', 'x_label', 'y_label', 'x_axis_type', 'y_axis_type', 'x_axis_scale', 'y_axis_scale',
    'step', 'coordinate_space', 'fitted_coordinate_scale', 'residual_coordinate_scale', 'x_coordinate_scale', 'y_coordinate_scale',
    'value_min', 'value_max', 'value_format'})
POINT_FIELDS = frozenset({'x', 'y', 'value', 'label', 'group', 'size', 'count', 'rank', 'observed', 'observed_text',
    'observed_status', 'fitted_text', 'fitted_status', 'residual_text', 'residual_status', 'coordinate_status',
    'lower_text', 'upper_text', 'mean_probability', 'observed_fraction', 'precision', 'recall', 'group_n', 'group_key',
    'actual', 'actual_text', 'actual_status', 'predicted', 'predicted_text', 'predicted_status', 'residual', 'tie_count',
    'residual_coordinate_status', 'fitted_coordinate_status'})


def scalar(value):
    return value is None or isinstance(value, (str, bool, int)) or isinstance(value, float) and math.isfinite(value)


def safe_metrics(values):
    return [{key: item for key, item in value.items() if key in {'label', 'value', 'status', 'text', 'value_text', 'value_status'} and scalar(item)}
            for value in values[:30] if isinstance(value, dict)] if isinstance(values, list) else []


def available_diagnostics(source):
    values = source.get('diagnostics') if isinstance(source.get('diagnostics'), dict) else {}
    return [{'key': key, 'status': value.get('status') if value.get('status') in {'available', 'unavailable'} else 'unavailable',
             'reason': str(value['reason'])[:500] if value.get('reason') else None,
             'has_plot': bool(value.get('plot')), 'tables': [table.get('title', '') for table in value.get('tables', [])[:10]]}
            for key, value in values.items() if key in method_keys(source.get('method')) and isinstance(value, dict)]


def select_diagnostic(source, key, *, view='summary', table_index=0):
    """Call only after authorizing the run and selecting its actual child."""
    if key is None:return source
    if not isinstance(key, str) or key not in DIAGNOSTIC_KEYS:raise HTTPException(422, 'Unknown saved diagnostic key.')
    if key not in method_keys(source.get('method')):raise HTTPException(422,'This diagnostic is unsupported for the saved analysis method.')
    diagnostics = source.get('diagnostics')
    component = diagnostics.get(key) if isinstance(diagnostics,dict) else None
    if not isinstance(component, dict):raise HTTPException(422, 'This saved run has no such diagnostic; diagnostics are not reconstructed by refitting.')
    if component.get('status') != 'available':raise HTTPException(422, str(component.get('reason') or 'This saved diagnostic is unavailable.')[:500])
    if view not in {'summary', 'plot', 'table'}:raise HTTPException(422, 'Select summary, plot or table.')
    if view == 'plot' and not isinstance(component.get('plot'), dict):raise HTTPException(422, 'This saved diagnostic has no plot.')
    if view == 'table' and (type(table_index) is not int or not 0 <= table_index < len(component.get('tables', []))):
        raise HTTPException(422, 'Select a table from this saved diagnostic.')
    return component


def safe_table(table, *, limit=200):
    allowed = TABLE_COLUMNS.get(table.get('title'))
    if allowed is None:return None
    columns = [name for name in table.get('columns', []) if name in allowed][:20]
    def display(key, value):
        if key.endswith('_text') and isinstance(value, str) and len(value) > 150:
            try:return format(Decimal(value), '.30g')
            except InvalidOperation:return value[:150]
        return value
    return {'title': table['title'], 'columns': columns,
            'rows': [{key: display(key,row.get(key)) for key in columns if scalar(row.get(key))} for row in table.get('rows', [])[:limit]]}


def safe_plot(value):
    if not isinstance(value, dict):return None
    result = {key: item for key, item in value.items() if key in PLOT_FIELDS and scalar(item)}
    result['data'] = [{key: item for key, item in row.items() if key in POINT_FIELDS and scalar(item)}
                      for row in value.get('data', [])[:5000] if isinstance(row, dict)]
    if isinstance(value.get('reference_segments'), list):
        result['reference_segments'] = [{key: item for key, item in row.items() if key in {'x0', 'x1', 'y0', 'y1', 'label', 'group'} and scalar(item)}
                                        for row in value['reference_segments'][:12] if isinstance(row, dict)]
    if isinstance(value.get('qq'),dict):
        qq=value['qq']
        result['qq']={key:item for key,item in qq.items() if key in {
            'source_rows','valid_rows','excluded_rows','displayed_rows','max_points','thinned','group_limit',
            'y_coordinate_scale','plotting_positions','reference_line','display_policy','coordinate_type',
            'projection_warning','coordinate_limited_rows','derived_brush','derived_residual','point_selection','normal_reference'} and scalar(item)}
        result['qq']['reference_segments']=[{key:item for key,item in row.items() if key in {
            'x0','x1','y0','y1','group','group_key','label','q1','q3','slope','intercept',
            'q1_text','q3_text','slope_text','intercept_text','q1_status','q3_status','slope_status','intercept_status'} and scalar(item)}
            for row in qq.get('reference_segments',[])[:12] if isinstance(row,dict)]
        result['qq']['groups']=[{key:item for key,item in row.items() if key in {
            'group','group_key','label','source_rows','valid_rows','excluded_rows','displayed_rows','status'} and scalar(item)}
            for row in qq.get('groups',[])[:12] if isinstance(row,dict)]
    result['selections']=[]
    return result


def diagnostic_projection(source, key, *, view='summary', table_index=0, for_agent=False):
    component = select_diagnostic(source, key, view=view, table_index=table_index)
    if key is None:raise ValueError('A diagnostic key is required for this projection.')
    receipt = component.get('receipt') if isinstance(component.get('receipt'), dict) else {}
    result = {'method': source.get('method'), 'diagnostic_key': key, 'status': 'available', 'reason': None,
              'metrics': safe_metrics(component.get('metrics')), 'tables': [], 'plot': None,
              'diagnostic_receipt': {name: item for name, item in receipt.items() if name in RECEIPT_FIELDS and scalar(item)},
              'evaluation': public_evaluation(component.get('evaluation')),
              'notes': [str(note)[:1500] for note in component.get('notes', [])[:10]]}
    if for_agent:
        result.pop('plot')
        result['tables'] = [projected for table in component.get('tables', [])[:3] if (projected := safe_table(table)) is not None]
        result['table_summary'] = {'source_tables': len(component.get('tables', [])), 'returned_tables': len(result['tables']),
                                   'row_limit': 200, 'individual_predictions_included': False,
                                   'numeric_text_policy':'Long numeric text is displayed to 30 significant decimal digits; original-unit statuses remain unchanged.'}
        if source.get('method') in CLASSIFIERS:
            from .approved_evidence import bound_diagnostic_class_labels
            result=bound_diagnostic_class_labels(result,source)
        while len(json.dumps(result,ensure_ascii=False)) > 58000:
            table = max(result['tables'], key=lambda value:len(json.dumps(value,ensure_ascii=False)),default=None)
            if table is None or len(table['rows']) <= 2:break
            rows = table['rows']; n = max(2,len(rows)//2)
            table['rows'] = [rows[i*(len(rows)-1)//(n-1)] for i in range(n)]
        result['table_summary']['tables'] = [
            {'title':table['title'],'source_rows':len(original.get('rows',[])), 'returned_rows':len(table['rows']),
             'omitted_rows':max(0,len(original.get('rows',[]))-len(table['rows']))}
            for table in result['tables'] for original in component.get('tables',[]) if original.get('title')==table['title']][:3]
    elif view == 'plot':result['plot'] = safe_plot(component.get('plot'))
    elif view == 'table':
        table = safe_table(component['tables'][table_index], limit=2000)
        if table is None:raise HTTPException(422, 'This diagnostic table has no approved artifact projection.')
        result['tables'] = [table]
    return result
