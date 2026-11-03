"""Bounded two-predictor grids; all other inputs remain fixed."""
import numpy as np
from fastapi import HTTPException


def evaluate(state, spec, values, predict):
    features = state['features']
    if spec.x == spec.y or spec.x not in features or spec.y not in features:
        raise HTTPException(422, 'Choose two distinct recorded predictors.')
    for lo, hi in [(spec.x_lower, spec.x_upper), (spec.y_lower, spec.y_upper)]:
        if lo >= hi or not np.isfinite(hi - lo):
            raise HTTPException(422, 'Surface ranges must be finite and increasing.')
    classes = state.get('classes', [])
    if classes and spec.class_label not in classes:
        raise HTTPException(422, 'Select a recorded class for the probability surface.')
    if not classes and spec.class_label is not None:
        raise HTTPException(422, 'Class probability is available only for classification.')
    ix, iy = features.index(spec.x), features.index(spec.y)
    xs = np.linspace(spec.x_lower, spec.x_upper, spec.points).tolist()
    ys = np.linspace(spec.y_lower, spec.y_upper, spec.points).tolist()
    cells = []
    for y in ys:
        for x in xs:
            inputs = values.copy()
            inputs[ix], inputs[iy] = x, y
            output = predict(inputs)
            value = output['probabilities'][spec.class_label] if classes else output['prediction']
            outside = any(not state['minimum'][i] <= v <= state['maximum'][i] for i, v in enumerate(inputs))
            cells.append({'x': x, 'y': y, 'value': value, 'extrapolated': outside})
    return {'x_label': spec.x, 'y_label': spec.y,
            'value_label': f'P({spec.class_label})' if classes else state['target'],
            'class_label': spec.class_label, 'display': spec.display,
            'rotation': spec.rotation, 'elevation': spec.elevation,
            'xs': xs, 'ys': ys, 'cells': cells,
            'minimum': 0.0 if classes else min(c['value'] for c in cells),
            'maximum': 1.0 if classes else max(c['value'] for c in cells)}
