"""Binary probability diagnostics on an existing untouched evaluation cohort."""
import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, precision_recall_curve, roc_auc_score, roc_curve

KEYS = ('reliability', 'precision_recall', 'roc')


def build(actual, probabilities, classes, evaluation=None, *, max_points=200, positive_class=None):
    from .evaluation import public_evaluation
    evaluation = public_evaluation(evaluation) or {}
    actual = np.asarray(actual)
    probabilities = np.asarray(probabilities, dtype=float)
    labels = list(classes)
    n = len(actual)
    from .classifier_orientation import orientation
    selected=orientation(labels,positive_class)
    base = {'evaluation_rows': n, 'source_filtering': False, 'point_selection': 'none',
            'same_evaluation': True, 'evaluation_id': evaluation.get('evaluation_id'),
            **selected,
            'class_count': len(labels), 'reference': 'Existing untouched holdout; no refit, calibration fitting or threshold selection.'}
    def unavailable(reason):
        return {key: {'status': 'unavailable', 'reason': reason, 'plot': None, 'tables': [], 'metrics': [],
                      'receipt': dict(base), 'evaluation': evaluation, 'notes': [reason]} for key in KEYS}
    if len(labels) != 2:return unavailable('Binary probability diagnostics require exactly two recorded classes; no automatic one-vs-rest averaging is applied.')
    if probabilities.shape != (n, 2) or not np.isfinite(probabilities).all() or np.any((probabilities < 0) | (probabilities > 1)) or not np.allclose(probabilities.sum(axis=1), 1, rtol=0, atol=1e-7):
        return unavailable('Evaluation probabilities are unavailable or invalid; the completed model result is retained.')
    if n == 0 or not np.isin(actual, labels).all():return unavailable('Evaluation class labels do not match the recorded fitted class order.')
    index=selected['probability_column']
    y = (actual == labels[index]).astype(int)
    if len(np.unique(y)) != 2:return unavailable('Both recorded classes must occur in the evaluation cohort; discrimination and calibration diagnostics are unavailable.')
    scores = probabilities[:, index]
    prevalence = float(y.mean())
    base.update(positive_rows=int(y.sum()), negative_rows=int(n-y.sum()), prevalence=prevalence,
                negative_class=selected['negative_class'], probability_column=index)
    notes = ['These are descriptive diagnostics of the existing evaluation cohort, not guarantees of calibration or future performance.',
             'Derived probability/curve coordinates create no original-source filters. No individual prediction or probability vectors are stored in these diagnostics.']
    result = {}
    def component(key, plot, rows, columns, metrics, extra):
        result[key] = {'status': 'available', 'reason': None, 'plot': plot,
            'tables': [{'title': {'reliability': 'Reliability bins', 'precision_recall': 'Precision-recall curve', 'roc': 'ROC curve'}[key], 'columns': columns, 'rows': rows}],
            'metrics': metrics, 'receipt': {**base, **extra}, 'evaluation': evaluation, 'notes': list(notes)}
    bins = np.minimum((scores * 10).astype(int), 9)
    rows = []
    for index in range(10):
        chosen = bins == index
        count = int(chosen.sum())
        rows.append({'bin': index, 'lower': index/10, 'upper': (index+1)/10,
                     'upper_inclusive': index == 9, 'count': count,
                     'mean_probability': float(scores[chosen].mean()) if count else None,
                     'observed_fraction': float(y[chosen].mean()) if count else None,
                     'status': 'empty' if count == 0 else 'sparse' if count < 10 else 'available'})
    data = [{'x': row['mean_probability'] if row['count'] else (row['lower']+row['upper'])/2,
             'value': row['observed_fraction'], 'group': 'Observed positive fraction', 'count': row['count'],
             'label': f"[{row['lower']:g}, {row['upper']:g}{']' if row['upper_inclusive'] else ')'}"} for row in rows]
    data.extend([{'x': 0., 'value': 0., 'group': 'Reference equality'}, {'x': 1., 'value': 1., 'group': 'Reference equality'}])
    component('reliability', {'kind': 'line', 'x_axis_type': 'value', 'x_label': 'Mean predicted positive probability',
        'y_label': 'Observed positive fraction', 'data': data}, rows, list(rows[0]),
        [{'label': 'Brier score', 'value': float(brier_score_loss(y, scores))}],
        {'bins': 10, 'bin_rule': '[lower, upper), final bin includes 1; empty bins are gaps.', 'displayed_points': 10,
         'sparse_bins': sum(row['status'] == 'sparse' for row in rows), 'empty_bins': sum(row['count'] == 0 for row in rows)})
    precision, recall, _ = precision_recall_curve(y, scores)
    fpr, tpr, _ = roc_curve(y, scores, drop_intermediate=False)
    maximum = max(2, min(2000, int(max_points)))
    for key, xs, ys, xname, yname, metric in (
        ('precision_recall', recall, precision, 'Recall', 'Precision', {'label': 'Average precision', 'value': float(average_precision_score(y, scores))}),
        ('roc', fpr, tpr, 'False positive rate', 'True positive rate', {'label': 'ROC AUC', 'value': float(roc_auc_score(y, scores))}),
    ):
        indices = np.unique(np.linspace(0, len(xs)-1, min(len(xs), maximum), dtype=int))
        curve_rows = [{xname.lower().replace(' ', '_'): float(xs[i]), yname.lower().replace(' ', '_'): float(ys[i])} for i in indices]
        component(key, {'kind': 'line', 'x_axis_type': 'value', 'x_label': xname, 'y_label': yname,
                       'data': [{'x': float(xs[i]), 'value': float(ys[i]), 'group': yname} for i in indices]},
                  curve_rows, list(curve_rows[0]), [metric],
                  {'full_curve_points': len(xs), 'displayed_points': len(indices), 'display_thinned': len(indices) < len(xs),
                   'threshold_rule': 'Positive score >= threshold; tied scores change together; thresholds and per-row scores are not serialized.',
                   'average_precision_rule': 'Recall-increment weighted precision; not trapezoidal PR area.' if key == 'precision_recall' else None,
                   'baseline': prevalence if key == 'precision_recall' else .5})
    return result
